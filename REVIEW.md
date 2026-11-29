# Code Review & Feature Roadmap — `redis_built`

## 1. Umumiy baho va yaxshi tomonlari

Loyiha Redis'ning ishlash prinsipini (TCP server + RESP-o'xshash protokol + in-memory key-value store) o'rganish uchun juda yaxshi asosga ega:
- **Modullarga ajratish:** `main.py` (server), `protocol_handler.py` (protokol) va `client.py` (mijoz) alohida fayllarga ajratilgan.
- **Concurrency:** `gevent.StreamServer` va `gevent.pool.Pool` orqali bir vaqtning o'zida bir nechta mijozga xizmat ko'rsatish to'g'ri tanlangan.
- **Dependency boshqaruvi:** `pyproject.toml` + `uv.lock` ishlatilgani zamonaviy va to'g'ri yondashuv.

---

## 2. Kritik bug'lar (dastur ishga tushishi uchun tuzatish shart)

### 2.1. Circular Import (`main.py` ↔ `protocol_handler.py`)
- **Qayerda:** `main.py:16` (`from protocol_handler import ProtocolHandler`) va `protocol_handler.py:1` (`from main import *`).
- **Muammo:** `python main.py` ishga tushirilganda `ImportError: cannot import name 'ProtocolHandler'` xatosi bilan yiqiladi.
- **Yechim:** `CommandError`, `Disconnect`, `Error` klasslarini `protocol_handler.py` (yoki alohida `exceptions.py`) ichida e'lon qilib, `main.py` va `client.py` ga faqat kerakli nomlarni aniq import qilish.

### 2.2. Python 3'da `bytes` / `str` mos kelmasligi (`protocol_handler.py`)
- **Qayerda:** `protocol_handler.py:6-12`, `25-50`, `63-80`.
- **Muammo:**
  - `conn.makefile('rwb')` binary (`bytes`) qaytaradi, lekin `self.handlers` kalitlari `str` (`'+'`, `'$'`, `'*'` va h.k.). Shu sabab har qanday so'rov `KeyError` → `CommandError('bad request')` beradi.
  - `socket_file.readline().rstrip('\r\n')` Python 3'da `TypeError` beradi (`b'\r\n'` bo'lishi kerak).
  - `BytesIO().write(...)` faqat `bytes` qabul qiladi, `str` (`'$%s\r\n...'`) yozilganda `TypeError` beradi.
- **Yechim:** `self.handlers` kalitlarini `b'+'`, `b'-'`, `b':'`, `b'$'`, `b'*'`, `b'%'` qilish, `rstrip(b'\r\n')` ishlatish, o'qilgan satrlarni `.decode('utf-8')` qilish va `_write()` ichida `b'...'` formatida yozish.

### 2.3. `Error` namedtuple va `NameError`
- **Qayerda:** `main.py:23`, `main.py:64`, `protocol_handler.py:29`, `protocol_handler.py:68`.
- **Muammo:**
  - `Error = namedtuple('Error', ['code', 'message'])` 2 ta argument kutadi, lekin `Error(exc.args[0])` va `Error(socket_file.readline()...)` 1 ta argument bilan chaqirilgan (`TypeError`).
  - `protocol_handler.py:68` da `error.message` yozilgan, aslida o'zgaruvchi nomi `data` (`data.message` bo'lishi kerak, aks holda `NameError`).
- **Yechim:** `Error = namedtuple('Error', ('message',))` qilish va `data.message` ishlatish.

### 2.4. `mset()` ichida `len(zip(...))` xatosi
- **Qayerda:** `main.py:110-114`.
- **Muammo:** Python 3'da `zip(...)` iterator qaytaradi, unda `len()` yo'q (`TypeError: object of type 'zip' has no len()`).
- **Yechim:** `data = list(zip(items[::2], items[1::2]))` qilish hamda `len(items) % 2 != 0` holatini tekshirib `CommandError` qaytarish.

---

## 3. Kod sifati va arxitektura bo'yicha tavsiyalar

1. **Wildcard importlardan voz kechish:** `client.py:2` (`from main import *`) va `protocol_handler.py:1` da barcha narsani `*` bilan import qilish o'rniga aniq importlardan foydalaning.
2. **Noto'g'ri argument sonini ushlash:** `main.py:87` da `self._commands[command](*data[1:])` chaqirilganda (masalan, `GET` argumentsiz kelsa) `TypeError` ushlanmaydi va mijoz ulanishi uzilib qoladi. `TypeError` ni ushlab `CommandError` qaytarish kerak.
3. **Resurslarni to'g'ri yopish:**
   - `main.py:50` da `socket_file` ni `try ... finally: socket_file.close()` ichida yopish.
   - `Client` klassiga `close()`, `__enter__()` va `__exit__()` qo'shish (`with Client() as c:` ishlashi uchun).
4. **Protokol xatolarini ushlash:** `connection_handler` ichida `handle_request()` ham `CommandError` tashlashi mumkin — uni ham ushlab mijozga `Error` javob qaytarish kerak.
5. **`.gitignore` tozaligi:** `__pycache__/`, `*.pyc` va `.idea/` ni `.gitignore` ga qo'shish (`.idea/` repoda track qilingan, uni olib tashlash tavsiya etiladi).
6. **Keraksiz importlarni olib tashlash:** `main.py` da ishlatilmagan `BytesIO`, `socket_error`, `socket` importlari mavjud.

---

## 4. Strong Junior uchun qo'shimcha feature'lar (Roadmap)

Quyidagi vazifalar bosqichma-bosqich bajarish uchun mo'ljallangan — har biri mustaqil PR sifatida qo'shilishi mumkin.

### Bosqich 1 — Asosiy Redis buyruqlari (Easy)
- [ ] **`PING [message]`** — argumentsiz `'PONG'`, argument bilan o'sha matnni qaytarish.
- [ ] **`EXISTS <key>`** — kalit mavjud bo'lsa `1`, aks holda `0`.
- [ ] **`DEL <key>`** — `DELETE` uchun standart Redis alias.
- [ ] **`DBSIZE`** — bazadagi aktiv kalitlar sonini qaytarish.
- [ ] **`KEYS [pattern]`** — `fnmatch` yordamida glob qidiruv (masalan, `KEYS user:*`, default `*`).
- [ ] **`INCR <key>` / `DECR <key>`** — qiymatni 1 ga oshirish/kamaytirish; kalit yo'q bo'lsa `0` dan boshlash; qiymat integer bo'lmasa `CommandError` qaytarish.

### Bosqich 2 — Key Expiration / TTL (Medium)
- [ ] **`EXPIRE <key> <seconds>`** — kalitga yashash muddati belgilash (`time.monotonic()` dan foydalaning, `time.time()` emas).
- [ ] **`TTL <key>`** — qolgan soniyalar sonini qaytarish (`-2` agar kalit yo'q bo'lsa, `-1` agar muddatsiz bo'lsa).
- [ ] **`PERSIST <key>`** — kalitdan TTL ni olib tashlash.
- [ ] **Lazy expiration:** `GET`, `EXISTS`, `KEYS`, `DBSIZE`, `INCR` kabi buyruqlar oldidan muddati tugagan kalitlarni avtomatik o'chirish.
- [ ] `SET` / `MSET` chaqirilganda mavjud kalitning eski TTL'ini tozalash (haqiqiy Redis xatti-harakati).

### Bosqich 3 — Developer Experience va Testlar (Medium)
- [ ] **Interactive CLI (`cli.py`):** `argparse` (`--host`, `--port`) va `shlex.split` yordamida terminaldan `SET greeting "hello world"`, `GET greeting`, `TTL greeting` kabi buyruqlarni yuborish.
- [ ] **Unit & Integration testlar (`test_redis.py`):** `unittest` yoki `pytest` bilan har bir buyruq, TTL tugashi, xato holatlari va ko'p mijozli ulanishlarni tekshirish (`port=0` bilan test server ochish).
- [ ] **`README.md`:** Loyihani ishga tushirish, qo'llab-quvvatlanadigan buyruqlar jadvali va misollar.

### Bosqich 4 — Kuchliroq (Stretch) feature'lar
- [ ] **Persistence (Snapshot / AOF):** `SAVE` buyrug'i bilan `_kv` va TTL'larni JSON/faylga saqlash va server qayta ishga tushganda yuklash.
- [ ] **List yoki Hash turlari:** `LPUSH`, `RPUSH`, `LPOP`, `LRANGE` yoki `HSET`, `HGET`, `HGETALL`.
- [ ] **Pub/Sub:** `SUBSCRIBE`, `UNSUBSCRIBE`, `PUBLISH` (gevent queue'lari bilan juda chiroyli yoziladi).
- [ ] **Active expiration (background greenlet):** Har N soniyada tasodifiy kalitlarni tekshirib, muddati o'tganlarini xotiradan tozalab turuvchi fon vazifasi.

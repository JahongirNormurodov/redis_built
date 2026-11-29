# redis_built

A lightweight Redis-like in-memory key-value server written in Python using `gevent` and a RESP-inspired protocol.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (or `pip` with `gevent`)

## Quick Start

Start the server (listens on `127.0.0.1:31337` by default):

```bash
uv run python main.py
```

Connect using the interactive CLI:

```bash
uv run python cli.py
```

Or use the Python client directly:

```python
from client import Client

with Client() as client:
    client.set('name', 'redis_built')
    print(client.get('name'))       # 'redis_built'
    client.expire('name', 10)
    print(client.ttl('name'))       # 10
```

## Supported Commands

| Command | Description |
| --- | --- |
| `PING [message]` | Returns `PONG` or echoes `message` |
| `SET key value` | Stores a key-value pair (clears any existing TTL) |
| `GET key` | Retrieves the value for `key` (`None` if missing/expired) |
| `DELETE key` / `DEL key` | Deletes a key (`1` if deleted, `0` otherwise) |
| `EXISTS key` | Returns `1` if key exists, `0` otherwise |
| `KEYS [pattern]` | Lists keys matching glob `pattern` (default `*`) |
| `INCR key` / `DECR key` | Increments or decrements an integer value by 1 |
| `EXPIRE key seconds` | Sets a TTL on `key` in seconds |
| `TTL key` | Remaining seconds (`-1` if no TTL, `-2` if key does not exist) |
| `PERSIST key` | Removes the TTL from `key` |
| `MSET k1 v1 [k2 v2 ...]` | Sets multiple key-value pairs |
| `MGET k1 [k2 ...]` | Gets multiple values |
| `DBSIZE` | Returns the number of live keys |
| `FLUSH` | Clears all keys and returns how many were removed |

## Running Tests

```bash
uv run python -m unittest discover -v
```

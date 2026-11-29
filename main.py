import fnmatch
import logging
import math
import time

from gevent.pool import Pool  # Ulanishlar sonini cheklaydi
from gevent.server import StreamServer  # TCP server va har bir ulanish uchun handler yaratadi

from protocol_handler import CommandError, Disconnect, Error, ProtocolHandler

logger = logging.getLogger(__name__)


class Server(object):
    def __init__(self, host='127.0.0.1', port=31337, max_clients=64):
        self._pool = Pool(max_clients)
        self._server = StreamServer(
            (host, port),
            self.connection_handler,
            spawn=self._pool,
        )

        self._protocol = ProtocolHandler()
        self._kv = {}
        self._expiry = {}
        self._commands = self.get_commands()

    def get_commands(self):
        return {
            'PING': self.ping,
            'GET': self.get,
            'SET': self.set,
            'DELETE': self.delete,
            'DEL': self.delete,
            'EXISTS': self.exists,
            'KEYS': self.keys,
            'INCR': self.incr,
            'DECR': self.decr,
            'EXPIRE': self.expire,
            'TTL': self.ttl,
            'PERSIST': self.persist,
            'DBSIZE': self.dbsize,
            'FLUSH': self.flush,
            'MGET': self.mget,
            'MSET': self.mset,
        }

    def _purge_if_expired(self, key):
        deadline = self._expiry.get(key)
        if deadline is not None and time.monotonic() >= deadline:
            self._kv.pop(key, None)
            self._expiry.pop(key, None)

    def _purge_all_expired(self):
        now = time.monotonic()
        expired_keys = [k for k, deadline in self._expiry.items() if now >= deadline]
        for key in expired_keys:
            self._kv.pop(key, None)
            self._expiry.pop(key, None)

    def connection_handler(self, conn, address):
        logger.info('Connection received: %s:%s', *address)
        socket_file = conn.makefile('rwb')

        try:
            while True:
                try:
                    data = self._protocol.handle_request(socket_file)
                except Disconnect:
                    logger.info('Client went away: %s:%s', *address)
                    break
                except CommandError as exc:
                    logger.warning('Protocol error from %s:%s: %s', address[0], address[1], exc)
                    self._protocol.write_response(socket_file, Error(str(exc)))
                    continue

                try:
                    resp = self.get_response(data)
                except CommandError as exc:
                    logger.debug('Command error: %s', exc)
                    resp = Error(str(exc))

                self._protocol.write_response(socket_file, resp)
        finally:
            socket_file.close()

    def run(self):
        logger.info('Server listening on %s:%s', self._server.server_host, self._server.server_port)
        self._server.serve_forever()

    def start(self):
        self._server.start()

    def stop(self):
        self._server.stop()

    def get_response(self, data):
        if not isinstance(data, list):
            try:
                data = data.split()
            except AttributeError:
                raise CommandError('Request must be list or simple string.')

        if not data:
            raise CommandError('Missing command')

        command = str(data[0]).upper()
        if command not in self._commands:
            raise CommandError('Unrecognized command: %s' % command)

        logger.debug('Received %s', command)
        try:
            return self._commands[command](*data[1:])
        except TypeError as exc:
            raise CommandError('Invalid arguments for %s: %s' % (command, exc))

    def ping(self, message=None):
        return 'PONG' if message is None else message

    def get(self, key):
        self._purge_if_expired(key)
        return self._kv.get(key)

    def set(self, key, value):
        self._kv[key] = value
        self._expiry.pop(key, None)
        return 1

    def delete(self, key):
        self._purge_if_expired(key)
        if key in self._kv:
            del self._kv[key]
            self._expiry.pop(key, None)
            return 1
        return 0

    def exists(self, key):
        self._purge_if_expired(key)
        return 1 if key in self._kv else 0

    def keys(self, pattern='*'):
        self._purge_all_expired()
        return [key for key in self._kv if fnmatch.fnmatch(key, pattern)]

    def _change_counter(self, key, delta):
        self._purge_if_expired(key)
        current = self._kv.get(key, '0')
        try:
            new_value = int(current) + delta
        except (ValueError, TypeError):
            raise CommandError('Value is not an integer or out of range')
        self._kv[key] = str(new_value)
        return new_value

    def incr(self, key):
        return self._change_counter(key, 1)

    def decr(self, key):
        return self._change_counter(key, -1)

    def expire(self, key, seconds):
        self._purge_if_expired(key)
        if key not in self._kv:
            return 0
        try:
            ttl_seconds = int(seconds)
        except (ValueError, TypeError):
            raise CommandError('EXPIRE timeout must be an integer')

        if ttl_seconds <= 0:
            self._kv.pop(key, None)
            self._expiry.pop(key, None)
            return 1

        self._expiry[key] = time.monotonic() + ttl_seconds
        return 1

    def ttl(self, key):
        self._purge_if_expired(key)
        if key not in self._kv:
            return -2
        deadline = self._expiry.get(key)
        if deadline is None:
            return -1
        return max(0, math.ceil(deadline - time.monotonic()))

    def persist(self, key):
        self._purge_if_expired(key)
        if key in self._expiry:
            del self._expiry[key]
            return 1
        return 0

    def dbsize(self):
        self._purge_all_expired()
        return len(self._kv)

    def flush(self):
        self._purge_all_expired()
        kvlen = len(self._kv)
        self._kv.clear()
        self._expiry.clear()
        return kvlen

    def mget(self, *keys):
        result = []
        for key in keys:
            self._purge_if_expired(key)
            result.append(self._kv.get(key))
        return result

    def mset(self, *items):
        if len(items) % 2 != 0:
            raise CommandError('MSET requires an even number of arguments')
        data = list(zip(items[::2], items[1::2]))
        for key, value in data:
            self._kv[key] = value
            self._expiry.pop(key, None)
        return len(data)


if __name__ == '__main__':
    from gevent import monkey
    monkey.patch_all()

    logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
    Server().run()

import socket

from protocol_handler import CommandError, Error, ProtocolHandler


class Client(object):
    def __init__(self, host='127.0.0.1', port=31337):
        self._protocol = ProtocolHandler()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.connect((host, port))
        self._fh = self._socket.makefile('rwb')

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        if self._fh:
            self._fh.close()
            self._fh = None
        if self._socket:
            self._socket.close()
            self._socket = None

    def execute(self, *args):
        self._protocol.write_response(self._fh, args)
        resp = self._protocol.handle_request(self._fh)
        if isinstance(resp, Error):
            raise CommandError(resp.message)
        return resp

    def ping(self, message=None):
        if message is None:
            return self.execute('PING')
        return self.execute('PING', message)

    def get(self, key):
        return self.execute('GET', key)

    def set(self, key, value):
        return self.execute('SET', key, value)

    def delete(self, key):
        return self.execute('DELETE', key)

    def exists(self, key):
        return self.execute('EXISTS', key)

    def keys(self, pattern='*'):
        return self.execute('KEYS', pattern)

    def incr(self, key):
        return self.execute('INCR', key)

    def decr(self, key):
        return self.execute('DECR', key)

    def expire(self, key, seconds):
        return self.execute('EXPIRE', key, str(seconds))

    def ttl(self, key):
        return self.execute('TTL', key)

    def persist(self, key):
        return self.execute('PERSIST', key)

    def dbsize(self):
        return self.execute('DBSIZE')

    def flush(self):
        return self.execute('FLUSH')

    def mget(self, *keys):
        return self.execute('MGET', *keys)

    def mset(self, *items):
        return self.execute('MSET', *items)

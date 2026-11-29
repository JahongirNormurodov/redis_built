from gevent import monkey
monkey.patch_all()

import time
import unittest

from client import Client
from main import Server
from protocol_handler import CommandError


class RedisServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server(host='127.0.0.1', port=0)
        cls.server.start()
        cls.port = cls.server._server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def setUp(self):
        self.client = Client(host='127.0.0.1', port=self.port)
        self.client.flush()

    def tearDown(self):
        self.client.close()

    def test_ping(self):
        self.assertEqual(self.client.ping(), 'PONG')
        self.assertEqual(self.client.ping('hello'), 'hello')

    def test_basic_crud_and_exists(self):
        self.assertIsNone(self.client.get('missing'))
        self.assertEqual(self.client.exists('missing'), 0)

        self.assertEqual(self.client.set('k1', 'v1'), 1)
        self.assertEqual(self.client.get('k1'), 'v1')
        self.assertEqual(self.client.exists('k1'), 1)
        self.assertEqual(self.client.dbsize(), 1)

        self.assertEqual(self.client.delete('k1'), 1)
        self.assertEqual(self.client.delete('k1'), 0)
        self.assertEqual(self.client.exists('k1'), 0)
        self.assertEqual(self.client.dbsize(), 0)

    def test_del_alias(self):
        self.client.set('temp', '123')
        self.assertEqual(self.client.execute('DEL', 'temp'), 1)
        self.assertIsNone(self.client.get('temp'))

    def test_mset_and_mget(self):
        self.assertEqual(self.client.mset('a', '1', 'b', '2', 'c', '3'), 3)
        self.assertEqual(self.client.mget('a', 'c', 'missing'), ['1', '3', None])

        with self.assertRaises(CommandError):
            self.client.mset('a', '1', 'dangling')

    def test_keys_pattern(self):
        self.client.mset('user:1', 'ali', 'user:2', 'vali', 'post:1', 'hello')
        self.assertEqual(sorted(self.client.keys('*')), ['post:1', 'user:1', 'user:2'])
        self.assertEqual(sorted(self.client.keys('user:*')), ['user:1', 'user:2'])
        self.assertEqual(self.client.keys('none:*'), [])

    def test_incr_and_decr(self):
        self.assertEqual(self.client.incr('counter'), 1)
        self.assertEqual(self.client.incr('counter'), 2)
        self.assertEqual(self.client.decr('counter'), 1)
        self.assertEqual(self.client.get('counter'), '1')

        self.client.set('not_int', 'abc')
        with self.assertRaises(CommandError):
            self.client.incr('not_int')

    def test_expire_ttl_and_persist(self):
        self.assertEqual(self.client.ttl('missing'), -2)
        self.assertEqual(self.client.expire('missing', 10), 0)

        self.client.set('session', 'token')
        self.assertEqual(self.client.ttl('session'), -1)
        self.assertEqual(self.client.persist('session'), 0)

        self.assertEqual(self.client.expire('session', 5), 1)
        ttl_val = self.client.ttl('session')
        self.assertGreaterEqual(ttl_val, 4)
        self.assertLessEqual(ttl_val, 5)

        self.assertEqual(self.client.persist('session'), 1)
        self.assertEqual(self.client.ttl('session'), -1)

        # SET overwrites and clears TTL
        self.client.expire('session', 5)
        self.client.set('session', 'new_token')
        self.assertEqual(self.client.ttl('session'), -1)

        # Immediate expiration with <= 0
        self.assertEqual(self.client.expire('session', 0), 1)
        self.assertIsNone(self.client.get('session'))

    def test_key_expires_after_timeout(self):
        self.client.set('ephemeral', 'bye')
        self.assertEqual(self.client.expire('ephemeral', 1), 1)
        time.sleep(1.1)
        self.assertIsNone(self.client.get('ephemeral'))
        self.assertEqual(self.client.exists('ephemeral'), 0)
        self.assertEqual(self.client.ttl('ephemeral'), -2)

    def test_error_handling_keeps_connection_alive(self):
        with self.assertRaises(CommandError):
            self.client.execute('UNKNOWN_CMD')

        with self.assertRaises(CommandError):
            self.client.execute('GET')

        # Connection should still work normally after errors
        self.assertEqual(self.client.ping(), 'PONG')

    def test_context_manager(self):
        with Client(host='127.0.0.1', port=self.port) as c:
            self.assertEqual(c.ping(), 'PONG')


if __name__ == '__main__':
    unittest.main()

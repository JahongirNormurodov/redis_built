
from gevent import  socket
from gevent.pool import Pool  ### ulanishlar sonini checklaydi

### bu ikkalasi bir vaqtning ozida parralel sihlash uchun
## greenleet  green thread ishlashi uchun Os dan olohida dastur ichida ishlaydi

from gevent.server import StreamServer ## tcp serverni ulaydi  handler yaratadi har bir ulanishga


from collections import  namedtuple
from io import BytesIO
from socket import error as socket_error


class CommandError(Exception):
    pass

class Disconnect(Exception):
    pass

Error = namedtuple('Error', ['code', 'message'])

class ProtocolHandler(object):

    def handle_request(self,socket_file):
        ## parse qilamiz resonse ni
        pass


    def write_response(self,socket_file,data):
        pass

### write serverver conn i think

class Server:
    def __init__(self,host = "127.0.0.1",port = 31337 , max_clients = 67):
        self._pool = Pool(max_clients)
        self._server = StreamServer((host,port),
                                     self.connection_handler,
                                     spawn = self._pool)
        self._protocol = ProtocolHandler()
        self._kv ={}


    def connection_handler(self,conn ,file):

        socket_file = conn.makefile("rwb")


        ### process the client request untill disconnect
        while True:
            ## inside server cli commands end disconnect
            try:
                data = self._protocol.handle_request(socket_file)
            except Disconnect:
                break

        try:
            resp = self.get_response(data)
        except CommandError as exc:
            resp = Error(exc.args[0])

        self._protocol.write_response(socket_file, resp)

    def get_response(self, data):
        # Here we'll actually unpack the data sent by the client, execute the
        # command they specified, and pass back the return value.
        pass

    def run(self):
        self._server.serve_forever()

    ### still we need to write protocols















import argparse
import shlex
import sys

from client import Client
from protocol_handler import CommandError, Disconnect


def format_response(resp):
    if resp is None:
        return '(nil)'
    if isinstance(resp, list):
        if not resp:
            return '(empty list)'
        return '\n'.join(f'{i}) {format_response(item)}' for i, item in enumerate(resp, start=1))
    return repr(resp) if isinstance(resp, str) else str(resp)


def main():
    parser = argparse.ArgumentParser(description='Interactive CLI for redis_built')
    parser.add_argument('--host', default='127.0.0.1', help='Server host (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=31337, help='Server port (default: 31337)')
    args = parser.parse_args()

    try:
        client = Client(host=args.host, port=args.port)
    except OSError as exc:
        print(f'Could not connect to {args.host}:{args.port}: {exc}', file=sys.stderr)
        sys.exit(1)

    with client:
        print(f'Connected to {args.host}:{args.port}. Type "exit" or "quit" to leave.')
        while True:
            try:
                line = input(f'{args.host}:{args.port}> ').strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not line:
                continue
            if line.lower() in ('exit', 'quit'):
                break

            try:
                parts = shlex.split(line)
            except ValueError as exc:
                print(f'(error) {exc}')
                continue

            try:
                resp = client.execute(*parts)
                print(format_response(resp))
            except CommandError as exc:
                print(f'(error) {exc}')
            except (Disconnect, OSError) as exc:
                print(f'Connection lost: {exc}', file=sys.stderr)
                break


if __name__ == '__main__':
    main()

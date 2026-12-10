"""Run the receipt fixture through Tripwire and serve its trace viewer."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from receipt_workflow import parse_run


ASSETS = Path(__file__).with_name('demo')


class Handler(BaseHTTPRequestHandler):
    def send_content(self, status, content_type, data):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def json(self, status, value):
        self.send_content(status, 'application/json', json.dumps(value).encode())

    def do_GET(self):
        assets = {
            '/': ('index.html', 'text/html; charset=utf-8'),
            '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
            '/style.css': ('style.css', 'text/css; charset=utf-8'),
        }
        asset = assets.get(self.path)
        if asset is None:
            self.send_error(404)
            return
        name, content_type = asset
        self.send_content(200, content_type, (ASSETS / name).read_bytes())

    def do_POST(self):
        if self.path != '/api/run':
            self.send_error(404)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError('Expected a request body up to 4 KB')
            body = json.loads(self.rfile.read(size))
            self.json(200, parse_run(body))
        except ValueError as error:
            self.json(400, {'error': str(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    options = parser.parse_args()
    with ThreadingHTTPServer((options.host, options.port), Handler) as server:
        print(f'Tripwire listening on {options.host}:{options.port}', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    main()

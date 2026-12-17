import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.moneyprinter import MoneyPrinter, fetch_result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.headers.get('x-api-key') != 'test-key':
            self.send_error(401)
            return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append((self.path, body))
        self.respond(dict(task_id='test-job'))

    def respond(self, data):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(status=200, data=data)).encode())

    def do_GET(self):
        if self.path == '/api/v1/tasks/failure':
            self.respond(dict(state=-1))
        elif self.path == '/api/v1/tasks/pending':
            self.respond(dict(state=4, progress=50))
        elif self.path.startswith('/api/v1/tasks/'):
            self.respond(dict(state=1, videos=['/tasks/test/final.mp4']))
        elif self.path == '/tasks/redirect':
            self.send_response(302)
            self.send_header('Location','http://example.com/steal-key')
            self.end_headers()
        elif self.path == '/tasks/test/final.mp4':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'mock-media')
        else:
            self.send_error(404)


class MoneyPrinterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.server.requests = []
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.client = MoneyPrinter(f'http://127.0.0.1:{cls.server.server_port}', 'test-key')

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_submit_header_contract_and_download(self):
        result = self.client.submit(dict(video_script='Lời bình tiếng Việt'), 'audio')
        self.assertEqual(result['task_id'], 'test-job')
        self.assertEqual(self.server.requests[-1][0], '/api/v1/audio')
        with tempfile.TemporaryDirectory() as temp:
            files = fetch_result(self.client, 'test-job', temp)
            self.assertEqual(Path(files['video_1']).read_bytes(), b'mock-media')

    def test_failure_pending_and_http_errors(self):
        with self.assertRaises(RuntimeError):
            self.client.wait('failure')
        with self.assertRaises(TimeoutError):
            self.client.wait('pending', timeout=0.03, interval=0.01)
        with self.assertRaises(RuntimeError):
            self.client.call('missing')

    def test_external_origins_and_redirects_rejected(self):
        with self.assertRaises(ValueError):
            self.client.resolve('https://example.com/secret')
        with self.assertRaises(RuntimeError):
            self.client.open('/tasks/redirect')


if __name__ == '__main__':
    unittest.main()

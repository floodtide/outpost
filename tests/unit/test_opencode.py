import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.inference import InferenceError
from src.opencode import require_served_model


class HealthHandler(BaseHTTPRequestHandler):
    health_status = 200
    health_body = {"status": "ok"}
    models_body = {"data": [{"id": "muse"}]}

    def log_message(self, format, *args):
        return

    def do_GET(self):
        if self.path == "/health":
            body = json.dumps(self.health_body).encode("utf-8")
            self.send_response(self.health_status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/v1/models":
            body = json.dumps(self.models_body).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


class OpenCodeServerCheckTests(unittest.TestCase):
    def start_server(self, handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address
        return "http://%s:%s" % (host, port)

    def test_missing_server_explains_serve(self):
        with self.assertRaises(InferenceError) as raised:
            require_served_model("muse", api_base="http://127.0.0.1:1")
        message = str(raised.exception)
        self.assertIn("muse model is not being served", message)
        self.assertIn("python3 outpost.py serve muse", message)

    def test_ready_matching_model(self):
        api_base = self.start_server(HealthHandler)
        require_served_model("muse", api_base=api_base)

    def test_wrong_served_model(self):
        class QwenHandler(HealthHandler):
            models_body = {"data": [{"id": "qwen"}]}

        api_base = self.start_server(QwenHandler)
        with self.assertRaises(InferenceError) as raised:
            require_served_model("muse", api_base=api_base)
        self.assertIn("serving qwen", str(raised.exception))
        self.assertIn("python3 outpost.py serve muse", str(raised.exception))

    def test_loading_server(self):
        class LoadingHandler(HealthHandler):
            health_status = 503
            health_body = {"status": "loading"}

        api_base = self.start_server(LoadingHandler)
        with self.assertRaises(InferenceError) as raised:
            require_served_model("muse", api_base=api_base)
        self.assertIn("still loading", str(raised.exception))

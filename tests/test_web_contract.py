from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlencode
import unittest

from app import Handler, SAMPLE, TITLE


class WebContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.worker = Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join()
        cls.server.server_close()

    def request(self, method, route, body=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request(method, route, body, headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read().decode()
        finally:
            connection.close()

    def submit(self, source, **headers):
        return self.request("POST", "/run", urlencode({"source": source}),
                            {"Content-Type": "application/x-www-form-urlencoded", **headers})

    def test_example_round_trip(self):
        self.assertIn(TITLE, self.request("GET", "/")[2])
        status, headers, body = self.submit(SAMPLE)
        self.assertEqual(status, 200)
        self.assertIn("Full JSON report", body)
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")

    def test_rendering_escapes_user_markup(self):
        value = "<script>example</script>"
        status, _, body = self.submit(value)
        self.assertIn(status, (200, 400))
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn(value, body)

    def test_rejects_foreign_hosts_and_origins(self):
        self.assertEqual(self.request("GET", "/", headers={"Host": "example.test"})[0], 403)
        self.assertEqual(self.submit(SAMPLE, Origin="https://example.test")[0], 403)

    def test_rejects_unsupported_routes_methods_and_lengths(self):
        self.assertEqual(self.request("GET", "/unknown")[0], 404)
        self.assertEqual(self.request("POST", "/run", "{}")[0], 415)
        self.assertEqual(self.submit("")[0], 400)
        self.assertEqual(self.request("POST", "/run", "", {
            "Content-Type": "application/x-www-form-urlencoded",
            "Content-Length": "2500001",
        })[0], 400)

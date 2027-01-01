import http.server
import json
import socketserver
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[1]


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(REPO), **kw)

    def log_message(self, fmt, *args):
        pass


class ProgressStorageShapeTests(unittest.TestCase):
    def _run_case(self, stored_value):
        with socketserver.TCPServer(("127.0.0.1", 0), Handler) as httpd:
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            try:
                url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html?seed=17071986"
                with sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    context = browser.new_context()
                    page = context.new_page()
                    page.goto(url, wait_until="load")
                    page.wait_for_timeout(300)
                    page.evaluate("(v) => localStorage.setItem('riddler-progress', v)", stored_value)
                    errs = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.reload(wait_until="load")
                    page.wait_for_timeout(800)
                    state = page.evaluate(
                        """() => {
                            try {
                                return {
                                    ok: true,
                                    storageIsObject: !!storage && typeof storage === 'object' && !Array.isArray(storage),
                                    solved: isSolved(17071986, 'medium', 'math')
                                };
                            } catch (e) {
                                return {ok: false, err: String(e)};
                            }
                        }"""
                    )
                    context.close()
                    browser.close()
                return errs, state
            finally:
                httpd.shutdown()

    def test_invalid_json_types_fall_back_without_page_error(self):
        for stored in ["null", "[]", '"hello"', "42", "true"]:
            with self.subTest(stored=stored):
                errs, state = self._run_case(stored)
                self.assertEqual(errs, [])
                self.assertTrue(state["ok"])
                self.assertTrue(state["storageIsObject"])
                self.assertFalse(state["solved"])


if __name__ == "__main__":
    unittest.main()

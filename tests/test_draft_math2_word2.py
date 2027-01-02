import http.server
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


class DraftMath2Word2Tests(unittest.TestCase):
    def test_math2_and_word2_inputs_trigger_draft_save(self):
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
                    page.wait_for_timeout(1000)

                    page.fill("#mathInput2", "222")
                    page.fill("#wordInput2", "BBB")
                    page.wait_for_timeout(200)

                    draft = page.evaluate(
                        """() => {
                            const k = draftKey();
                            return JSON.parse(localStorage.getItem(k) || 'null');
                        }"""
                    )

                    page.reload(wait_until="load")
                    page.wait_for_timeout(1000)
                    vals = page.evaluate(
                        """() => ({
                            math2: document.getElementById('mathInput2').value,
                            word2: document.getElementById('wordInput2').value,
                        })"""
                    )

                    context.close()
                    browser.close()

                self.assertIsInstance(draft, dict)
                self.assertEqual(draft.get("math2"), "222")
                self.assertEqual(draft.get("word2"), "BBB")
                self.assertEqual(vals["math2"], "222")
                self.assertEqual(vals["word2"], "BBB")
            finally:
                httpd.shutdown()


if __name__ == "__main__":
    unittest.main()

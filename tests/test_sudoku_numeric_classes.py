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


class SudokuNumericClassTests(unittest.TestCase):
    def test_numeric_clears_stale_ok_bad_and_prevents_false_solved(self):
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

                    state = page.evaluate(
                        """() => {
                            const inputs = Array.from(document.querySelectorAll('.sdk-cell:not([disabled])'));
                            const inp = inputs[0];
                            const sol = inp.dataset.solution;
                            const wrong = sol === '1' ? '2' : '1';
                            function st() { return {val: inp.value, ok: inp.classList.contains('ok'), bad: inp.classList.contains('bad')}; }
                            inp.value = sol; inp.dispatchEvent(new Event('input', {bubbles:true}));
                            const afterCorrect = st();
                            inp.value = wrong; inp.dispatchEvent(new Event('input', {bubbles:true}));
                            const afterWrong = st();
                            inp.value = sol; inp.dispatchEvent(new Event('input', {bubbles:true}));
                            const afterCorrectAgain = st();

                            // false-positive completion guard: stale ok must not count a wrong cell
                            inp.value = sol; inp.dispatchEvent(new Event('input', {bubbles:true}));
                            inp.value = wrong; inp.dispatchEvent(new Event('input', {bubbles:true}));
                            const staleWrong = st();
                            for (let i = 1; i < inputs.length; i++) {
                                inputs[i].value = inputs[i].dataset.solution;
                                inputs[i].dispatchEvent(new Event('input', {bubbles:true}));
                            }
                            const solvedWithWrongCell = !document.getElementById('solved-sudoku').classList.contains('hidden');
                            const okCount = inputs.filter(i => i.classList.contains('ok')).length;
                            return {afterCorrect, afterWrong, afterCorrectAgain, staleWrong, solvedWithWrongCell, okCount, total: inputs.length};
                        }"""
                    )

                    context.close()
                    browser.close()

                self.assertEqual(state["afterCorrect"], {"val": state["afterCorrect"]["val"], "ok": True, "bad": False})
                self.assertTrue(state["afterWrong"]["bad"])
                self.assertFalse(state["afterWrong"]["ok"])
                self.assertTrue(state["afterCorrectAgain"]["ok"])
                self.assertFalse(state["afterCorrectAgain"]["bad"])
                self.assertTrue(state["staleWrong"]["bad"])
                self.assertFalse(state["staleWrong"]["ok"])
                self.assertFalse(state["solvedWithWrongCell"])
                self.assertEqual(state["okCount"], state["total"] - 1)
            finally:
                httpd.shutdown()


if __name__ == "__main__":
    unittest.main()

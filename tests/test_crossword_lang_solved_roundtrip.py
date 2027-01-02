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


class CrosswordLangSolvedRoundtripTests(unittest.TestCase):
    def test_lang_switch_preserves_per_lang_crossword_solved_state(self):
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

                    solved_before = page.evaluate(
                        """() => {
                            const inputs = Array.from(document.querySelectorAll('.cw-letter'));
                            inputs.forEach(inp => { inp.value = inp.dataset.solution; inp.dispatchEvent(new Event('input',{bubbles:true})); });
                            return {
                                total: inputs.length,
                                isSolved: isSolved(curSeed, curDiff, 'crossword'),
                                pillHidden: document.getElementById('solved-crossword').classList.contains('hidden')
                            };
                        }"""
                    )

                    # Remove draft only; solved storage remains. This isolates the roundtrip bug.
                    page.evaluate("""() => { localStorage.removeItem(draftKey()); }""")

                    page.evaluate("""() => { rlApplyLang('EN'); }""")
                    page.wait_for_timeout(300)
                    en_state = page.evaluate(
                        """() => ({
                            lang: cwLang,
                            isSolved: isSolved(curSeed, curDiff, 'crossword'),
                            pillHidden: document.getElementById('solved-crossword').classList.contains('hidden')
                        })"""
                    )

                    page.evaluate("""() => { rlApplyLang('DE'); }""")
                    page.wait_for_timeout(300)
                    de_after = page.evaluate(
                        """() => ({
                            lang: cwLang,
                            isSolved: isSolved(curSeed, curDiff, 'crossword'),
                            pillHidden: document.getElementById('solved-crossword').classList.contains('hidden')
                        })"""
                    )

                    # Solve EN explicitly, then verify DE state is not shown as EN solved.
                    page.evaluate("""() => { rlApplyLang('EN'); }""")
                    page.wait_for_timeout(300)
                    page.evaluate(
                        """() => {
                            const inputs = Array.from(document.querySelectorAll('.cw-letter'));
                            inputs.forEach(inp => { inp.value = inp.dataset.solution; inp.dispatchEvent(new Event('input',{bubbles:true})); });
                        }"""
                    )
                    page.wait_for_timeout(200)
                    en_solved = page.evaluate(
                        """() => ({ lang: cwLang, isSolved: isSolved(curSeed, curDiff, 'crossword') })"""
                    )
                    page.evaluate("""() => { rlApplyLang('DE'); }""")
                    page.wait_for_timeout(300)
                    de_still = page.evaluate(
                        """() => ({ lang: cwLang, isSolved: isSolved(curSeed, curDiff, 'crossword') })"""
                    )

                    context.close()
                    browser.close()

                self.assertGreater(solved_before["total"], 0)
                self.assertTrue(solved_before["isSolved"])
                self.assertFalse(solved_before["pillHidden"])

                # Negative: switching to EN must not show DE's crossword as solved.
                self.assertEqual(en_state["lang"], "EN")
                self.assertFalse(en_state["isSolved"])
                self.assertTrue(en_state["pillHidden"])

                # Positive: switching back to DE must preserve DE solved state.
                self.assertEqual(de_after["lang"], "DE")
                self.assertTrue(de_after["isSolved"])
                self.assertFalse(de_after["pillHidden"])

                # Per-lang independence: EN solved does not erase DE, and DE not falsely EN.
                self.assertEqual(en_solved["lang"], "EN")
                self.assertTrue(en_solved["isSolved"])
                self.assertEqual(de_still["lang"], "DE")
                self.assertTrue(de_still["isSolved"])
            finally:
                httpd.shutdown()


if __name__ == "__main__":
    unittest.main()

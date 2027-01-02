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


class DraftMathWordRestoreValidatesTests(unittest.TestCase):
    def test_restore_revalidates_math_and_word_answers_without_check_click(self):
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

                    solutions = page.evaluate(
                        """() => ({
                            math: String(mathSolution),
                            math2: String(mathSolution2),
                            word: wordSolution,
                            word2: wordSolution2,
                            word3: wordSolution3,
                        })"""
                    )

                    # Type correct answers but do NOT click check / press Enter.
                    page.fill("#mathInput", solutions["math"])
                    page.fill("#mathInput2", solutions["math2"])
                    page.fill("#wordInput", solutions["word"])
                    page.fill("#wordInput2", solutions["word2"])
                    page.fill("#wordInput3", solutions["word3"])
                    page.wait_for_timeout(200)

                    before = page.evaluate(
                        """() => ({
                            mathSolved: isSolved(curSeed, curDiff, 'math'),
                            math2Solved: isSolved(curSeed, curDiff, 'math2'),
                            wordSolved: isSolved(curSeed, curDiff, 'word'),
                            word2Solved: isSolved(curSeed, curDiff, 'word2'),
                            word3Solved: isSolved(curSeed, curDiff, 'word3'),
                        })"""
                    )

                    page.reload(wait_until="load")
                    page.wait_for_timeout(1000)

                    after = page.evaluate(
                        """() => ({
                            mathVal: document.getElementById('mathInput').value,
                            math2Val: document.getElementById('mathInput2').value,
                            wordVal: document.getElementById('wordInput').value,
                            word2Val: document.getElementById('wordInput2').value,
                            word3Val: document.getElementById('wordInput3').value,
                            mathSolved: isSolved(curSeed, curDiff, 'math'),
                            math2Solved: isSolved(curSeed, curDiff, 'math2'),
                            wordSolved: isSolved(curSeed, curDiff, 'word'),
                            word2Solved: isSolved(curSeed, curDiff, 'word2'),
                            word3Solved: isSolved(curSeed, curDiff, 'word3'),
                            mathResultOk: document.getElementById('mathResult').classList.contains('ok'),
                            wordResultOk: document.getElementById('wordResult').classList.contains('ok'),
                            mathPillHidden: document.getElementById('solved-math').classList.contains('hidden'),
                            wordPillHidden: document.getElementById('solved-word').classList.contains('hidden'),
                        })"""
                    )

                    context.close()
                    browser.close()

                # Before reload, values were typed but not checked.
                self.assertFalse(before["mathSolved"])
                self.assertFalse(before["wordSolved"])

                # Positive: restored correct answers are recognized as solved.
                self.assertEqual(after["mathVal"], solutions["math"])
                self.assertEqual(after["math2Val"], solutions["math2"])
                self.assertEqual(after["wordVal"], solutions["word"])
                self.assertEqual(after["word2Val"], solutions["word2"])
                self.assertEqual(after["word3Val"], solutions["word3"])
                self.assertTrue(after["mathSolved"])
                self.assertTrue(after["math2Solved"])
                self.assertTrue(after["wordSolved"])
                self.assertTrue(after["word2Solved"])
                self.assertTrue(after["word3Solved"])
                self.assertTrue(after["mathResultOk"])
                self.assertTrue(after["wordResultOk"])
                self.assertFalse(after["mathPillHidden"])
                self.assertFalse(after["wordPillHidden"])
            finally:
                httpd.shutdown()

    def test_restore_does_not_mark_wrong_math_answer_as_solved(self):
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

                    page.fill("#mathInput", "99999")
                    page.fill("#wordInput", "FALSCH")
                    page.wait_for_timeout(200)

                    page.reload(wait_until="load")
                    page.wait_for_timeout(1000)

                    after = page.evaluate(
                        """() => ({
                            mathVal: document.getElementById('mathInput').value,
                            wordVal: document.getElementById('wordInput').value,
                            mathSolved: isSolved(curSeed, curDiff, 'math'),
                            wordSolved: isSolved(curSeed, curDiff, 'word'),
                            mathResultOk: document.getElementById('mathResult').classList.contains('ok'),
                            wordResultOk: document.getElementById('wordResult').classList.contains('ok'),
                            mathPillHidden: document.getElementById('solved-math').classList.contains('hidden'),
                            wordPillHidden: document.getElementById('solved-word').classList.contains('hidden'),
                        })"""
                    )

                    context.close()
                    browser.close()

                # Negative: wrong restored values must not be marked solved.
                self.assertEqual(after["mathVal"], "99999")
                self.assertEqual(after["wordVal"], "FALSCH")
                self.assertFalse(after["mathSolved"])
                self.assertFalse(after["wordSolved"])
                self.assertFalse(after["mathResultOk"])
                self.assertFalse(after["wordResultOk"])
                self.assertTrue(after["mathPillHidden"])
                self.assertTrue(after["wordPillHidden"])
            finally:
                httpd.shutdown()


if __name__ == "__main__":
    unittest.main()

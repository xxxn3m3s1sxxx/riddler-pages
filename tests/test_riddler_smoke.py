import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "riddler_smoke.py"


def run_smoke(*args):
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out


class BaselineValidationTests(unittest.TestCase):
    def test_missing_baseline_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "nope.json"
            rc, out = run_smoke("index.html", "--baseline", str(missing))
        self.assertEqual(rc, 1)
        self.assertIn("baseline not found", out)
        self.assertNotIn("Traceback", out)

    def test_broken_json_baseline_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text("{broken", encoding="utf-8")
            rc, out = run_smoke("index.html", "--baseline", str(bad))
        self.assertEqual(rc, 1)
        self.assertIn("baseline is not valid JSON", out)
        self.assertNotIn("Traceback", out)

    def test_non_object_baseline_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text("[1, 2]", encoding="utf-8")
            rc, out = run_smoke("index.html", "--baseline", str(bad))
        self.assertEqual(rc, 1)
        self.assertIn("baseline must be a JSON object", out)
        self.assertNotIn("Traceback", out)

    def test_non_integer_seed_in_baseline_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps({"seed": 1.5, "fingerprint": {}}), encoding="utf-8")
            rc, out = run_smoke("index.html", "--baseline", str(bad))
        self.assertEqual(rc, 1)
        self.assertIn("baseline seed must be an integer", out)
        self.assertNotIn("Traceback", out)

    def test_bool_seed_in_baseline_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps({"seed": True, "fingerprint": {}}), encoding="utf-8")
            rc, out = run_smoke("index.html", "--baseline", str(bad))
        self.assertEqual(rc, 1)
        self.assertIn("baseline seed must be an integer", out)
        self.assertNotIn("Traceback", out)

    def test_seed_zero_from_baseline_is_accepted(self):
        sys.path.insert(0, str(REPO / "tools"))
        try:
            import riddler_smoke as rs
            args = type("A", (), {})()
            args.seed = None
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "b.json"
                p.write_text(json.dumps({"seed": 0, "fingerprint": {"x": 1}}), encoding="utf-8")
                args.baseline = str(p)
                self.assertEqual(rs.resolve_seed(args), 0)
        finally:
            if str(REPO / "tools") in sys.path:
                sys.path.remove(str(REPO / "tools"))

    def test_negative_seed_from_baseline_is_accepted(self):
        sys.path.insert(0, str(REPO / "tools"))
        try:
            import riddler_smoke as rs
            args = type("A", (), {})()
            args.seed = None
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "b.json"
                p.write_text(json.dumps({"seed": -5, "fingerprint": {"x": 1}}), encoding="utf-8")
                args.baseline = str(p)
                self.assertEqual(rs.resolve_seed(args), -5)
        finally:
            if str(REPO / "tools") in sys.path:
                sys.path.remove(str(REPO / "tools"))

    def test_explicit_seed_wins_over_baseline(self):
        sys.path.insert(0, str(REPO / "tools"))
        try:
            import riddler_smoke as rs
            args = type("A", (), {})()
            args.seed = 7
            args.baseline = "does-not-matter.json"
            self.assertEqual(rs.resolve_seed(args), 7)
        finally:
            if str(REPO / "tools") in sys.path:
                sys.path.remove(str(REPO / "tools"))



    def test_non_utf8_baseline_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_bytes(b"\xff\xfe\x00\x80broken")
            rc, out = run_smoke("index.html", "--baseline", str(bad))
        self.assertEqual(rc, 1)
        self.assertIn("baseline is not valid UTF-8", out)
        self.assertNotIn("Traceback", out)

    def test_non_dict_fingerprint_is_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps({"seed": 1, "fingerprint": 5}), encoding="utf-8")
            rc, out = run_smoke("index.html", "--baseline", str(bad))
        self.assertEqual(rc, 1)
        self.assertIn("baseline fingerprint must be a JSON object", out)
        self.assertNotIn("Traceback", out)


    def test_malformed_url_seed_falls_back_not_prefix_truncated(self):
        from playwright.sync_api import sync_playwright
        import datetime
        today = datetime.date.today()
        today_seed = today.year * 10000 + (today.month) * 100 + today.day
        index = REPO / "index.html"
        bad = ["1.5", "1abc", "1e2", "99999999999999999999"]
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context()
            for s in bad:
                page = context.new_page()
                page.goto(index.resolve().as_uri() + f"?seed={s}", wait_until="load")
                page.wait_for_timeout(400)
                got = page.evaluate("() => ({input: document.getElementById('seedInput').value, cur: (typeof curSeed!=='undefined'?curSeed:null)})")
                page.close()
                self.assertEqual(got["cur"], today_seed, s)
                self.assertEqual(got["input"], str(today_seed), s)
            browser.close()

    def test_manual_invalid_seed_normalizes_and_negative_roundtrips(self):
        from playwright.sync_api import sync_playwright
        import datetime
        today = datetime.date.today()
        today_seed = today.year * 10000 + (today.month) * 100 + today.day
        index = REPO / "index.html"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            page.goto(index.resolve().as_uri(), wait_until="load")
            page.wait_for_timeout(300)
            # invalid manual seeds fall back to today and normalize input
            for raw, expected in [("1.5", today_seed), ("1e2", today_seed), ("00", 0), ("000123", 123), ("-0", 0)]:
                page.evaluate("(v) => { const el=document.getElementById('seedInput'); el.value=v; }", raw)
                page.click("#genBtn")
                page.wait_for_timeout(200)
                got = page.evaluate("() => ({input: document.getElementById('seedInput').value, cur: (typeof curSeed!=='undefined'?curSeed:null)})")
                self.assertEqual(got["cur"], expected, raw)
                self.assertEqual(got["input"], str(expected), raw)
            # negative seed is accepted canonically and round-trips via URL
            page.evaluate("() => { const el=document.getElementById('seedInput'); el.value='-5'; }")
            page.click("#genBtn")
            page.wait_for_timeout(200)
            got = page.evaluate("() => ({input: document.getElementById('seedInput').value, cur: (typeof curSeed!=='undefined'?curSeed:null)})")
            self.assertEqual(got["cur"], -5)
            self.assertEqual(got["input"], "-5")
            page2 = context.new_page()
            page2.goto(index.resolve().as_uri() + "?seed=-5", wait_until="load")
            page2.wait_for_timeout(400)
            got2 = page2.evaluate("() => ({input: document.getElementById('seedInput').value, cur: (typeof curSeed!=='undefined'?curSeed:null)})")
            page2.close()
            self.assertEqual(got2["cur"], -5)
            self.assertEqual(got2["input"], "-5")
            browser.close()


    def test_sw_navigation_network_first_serves_updated_index_without_sw_change(self):
        import http.server
        import socketserver
        import threading
        import shutil
        import tempfile
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as td:
            serve = Path(td) / "site"
            shutil.copytree(REPO, serve)
            class Handler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *a, **kw):
                    super().__init__(*a, directory=str(serve), **kw)
                def log_message(self, fmt, *args):
                    pass

            with socketserver.TCPServer(("127.0.0.1", 0), Handler) as httpd:
                port = httpd.server_address[1]
                t = threading.Thread(target=httpd.serve_forever, daemon=True)
                t.start()
                try:
                    url = f"http://127.0.0.1:{port}/index.html"
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch()
                        context = browser.new_context()
                        page = context.new_page()
                        page.goto(url, wait_until="load")
                        page.wait_for_timeout(1500)
                        # second load ensures SW controls this context
                        page.goto(url, wait_until="load")
                        page.wait_for_timeout(1000)
                        before = page.evaluate("""() => ({
                            sw: !!navigator.serviceWorker?.controller,
                            marker: document.getElementById('seedInput')?.getAttribute('data-deployed'),
                            title: document.title
                        })""")
                        self.assertTrue(before["sw"])
                        self.assertIsNone(before["marker"])

                        # simulate deploy: change index.html, keep sw.js unchanged
                        idx = serve / "index.html"
                        html = idx.read_text(encoding="utf-8")
                        idx.write_text(
                            html.replace("<title>Riddler", "<title>RiddlerV2", 1)
                                .replace('id="seedInput"', 'id="seedInput" data-deployed="2"', 1),
                            encoding="utf-8",
                        )

                        page.goto(url, wait_until="load")
                        page.wait_for_timeout(1000)
                        after = page.evaluate("""() => ({
                            sw: !!navigator.serviceWorker?.controller,
                            marker: document.getElementById('seedInput')?.getAttribute('data-deployed'),
                            title: document.title
                        })""")
                        self.assertTrue(after["sw"])
                        self.assertEqual(after["marker"], "2")
                        self.assertIn("RiddlerV2", after["title"])
                        context.close()
                        browser.close()
                finally:
                    httpd.shutdown()


    def test_sw_non_navigation_fetch_failure_does_not_return_html(self):
        import http.server
        import socketserver
        import threading
        import shutil
        import tempfile
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as td:
            serve = Path(td) / "site"
            shutil.copytree(REPO, serve)
            class Handler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *a, **kw):
                    super().__init__(*a, directory=str(serve), **kw)
                def log_message(self, fmt, *args):
                    pass

            with socketserver.TCPServer(("127.0.0.1", 0), Handler) as httpd:
                port = httpd.server_address[1]
                t = threading.Thread(target=httpd.serve_forever, daemon=True)
                t.start()
                try:
                    url = f"http://127.0.0.1:{port}/index.html"
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch()
                        context = browser.new_context()
                        page = context.new_page()
                        page.goto(url, wait_until="load")
                        page.wait_for_timeout(1500)
                        page.goto(url, wait_until="load")
                        page.wait_for_timeout(1000)
                        before = page.evaluate("""async () => !!navigator.serviceWorker?.controller""")
                        self.assertTrue(before)

                        context.set_offline(True)
                        result = page.evaluate("""async () => {
                            try {
                                const res = await fetch('/missing-data.json');
                                const txt = await res.text();
                                return {ok: res.ok, status: res.status, isHtml: txt.toLowerCase().includes('<!doctype html')};
                            } catch (e) {
                                return {error: String(e)};
                            }
                        }""")
                        self.assertIn("error", result)
                        context.close()
                        browser.close()
                finally:
                    httpd.shutdown()


    def test_generate_and_diff_switch_restore_saved_draft(self):
        from playwright.sync_api import sync_playwright

        index = REPO / "index.html"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            page.goto(index.resolve().as_uri() + "?seed=17071986", wait_until="load")
            page.wait_for_timeout(400)

            page.fill("#mathInput", "42")
            page.wait_for_timeout(100)
            # same-seed generate keeps visible draft
            page.click("#genBtn")
            page.wait_for_timeout(400)
            got = page.evaluate("""() => document.getElementById('mathInput').value""")
            self.assertEqual(got, "42")

            # diff switch restores draft per difficulty
            page.fill("#mathInput", "77")
            page.wait_for_timeout(100)
            page.click("#diffSeg button[data-d='hard']")
            page.wait_for_timeout(400)
            hard_val = page.evaluate("""() => document.getElementById('mathInput').value""")
            self.assertEqual(hard_val, "")

            page.click("#diffSeg button[data-d='medium']")
            page.wait_for_timeout(400)
            medium_val = page.evaluate("""() => ({v: document.getElementById('mathInput').value, d: currentDiff})""")
            self.assertEqual(medium_val["d"], "medium")
            self.assertEqual(medium_val["v"], "77")

            context.close()
            browser.close()


    def test_cw_lang_toggle_restores_draft_for_same_language(self):
        from playwright.sync_api import sync_playwright

        index = REPO / "index.html"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            page.goto(index.resolve().as_uri() + "?seed=17071986", wait_until="load")
            page.wait_for_timeout(800)

            first = page.evaluate("""() => {
                const i = document.querySelector('.cw-letter:not(.block)');
                return {r: i.dataset.r, c: i.dataset.c, sol: i.dataset.solution};
            }""")
            sel = f".cw-letter[data-r='{first['r']}'][data-c='{first['c']}']"
            page.click(sel)
            page.keyboard.press('X')
            page.wait_for_timeout(100)
            typed = page.evaluate("""(s) => document.querySelector(s).value""", sel)
            self.assertEqual(typed, "X")

            # switch to EN and back to DE via crossword lang toggle
            page.click("#p-crossword .cw-lang[data-lang='EN']")
            page.wait_for_timeout(800)
            en_has_x = page.evaluate("""() => Array.from(document.querySelectorAll('.cw-letter:not(.block)')).some(i=>i.value==='X')""")
            self.assertFalse(en_has_x)
            page.click("#p-crossword .cw-lang[data-lang='DE']")
            page.wait_for_timeout(800)

            after = page.evaluate("""(s) => {
                const i = document.querySelector(s);
                return {v: i ? i.value : null, sol: i ? i.dataset.solution : null};
            }""", sel)
            self.assertEqual(after["sol"], first["sol"])
            self.assertEqual(after["v"], "X")

            context.close()
            browser.close()


    def test_cw_lang_toggle_then_global_toggle_keeps_language_state_consistent(self):
        from playwright.sync_api import sync_playwright

        index = REPO / "index.html"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            page.goto(index.resolve().as_uri() + "?seed=17071986", wait_until="load")
            page.wait_for_timeout(800)

            # crossword-local EN toggle, then global DE must recover full state
            page.click("#p-crossword .cw-lang[data-lang='EN']")
            page.wait_for_timeout(500)
            page.click("#langSeg button[data-lang='DE']")
            page.wait_for_timeout(500)

            state = page.evaluate("""() => ({
                rlLang: rlLang,
                cwLang: cwLang,
                globalActive: Array.from(document.querySelectorAll('#langSeg button.active')).map(b=>b.dataset.lang),
                cwActive: Array.from(document.querySelectorAll('#p-crossword .cw-lang.active')).map(b=>b.dataset.lang),
                docLang: document.documentElement.lang
            })""")
            self.assertEqual(state["rlLang"], "DE")
            self.assertEqual(state["cwLang"], "DE")
            self.assertEqual(state["globalActive"], ["DE"])
            self.assertEqual(state["cwActive"], ["DE"])
            self.assertEqual(state["docLang"], "de")

            context.close()
            browser.close()

if __name__ == "__main__":
    unittest.main()

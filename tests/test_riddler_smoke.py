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


    def test_sw_cache_version_bumped_for_index_shell(self):
        sw = (REPO / "sw.js").read_text(encoding="utf-8")
        self.assertNotIn("var CACHE = 'riddler-v2';", sw)
        self.assertIn("var CACHE = 'riddler-v3';", sw)

if __name__ == "__main__":
    unittest.main()

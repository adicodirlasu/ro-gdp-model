"""Automated verification tests for the generated RO-GDP/INS static GitHub Pages site."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT_DIR / "site"


class TestWebsiteGeneration(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        required = [
            SITE_DIR / ".nojekyll",
            SITE_DIR / "index.html",
            SITE_DIR / "assets" / "style.css",
            SITE_DIR / "assets" / "app.js",
            SITE_DIR / "assets" / "charts_data.js",
            SITE_DIR / "assets" / "plotly.min.js",
            SITE_DIR / "downloads" / "Research_Paper_PIB_Romania.pdf",
            SITE_DIR / "downloads" / "Prezentare_Model_PIB_Romania.pptx",
            SITE_DIR / "downloads" / "latest_forecast_table.csv",
            SITE_DIR / "downloads" / "phase5_metrics_table.csv",
            SITE_DIR / "downloads" / "buletin_lunar_prognoza_pib.md",
            SITE_DIR / "downloads" / "dashboard_pib_romania.html",
            SITE_DIR / "images" / "fig1_architecture.svg",
            SITE_DIR / "images" / "fig2_phase5_rmse.png",
        ]
        for path in required:
            self.assertTrue(path.exists(), f"Missing required site artifact: {path}")
            if path.name != ".nojekyll":
                self.assertGreater(path.stat().st_size, 0, f"Empty site artifact: {path}")

    def test_security_csp_and_no_xss_sinks(self) -> None:
        html = (SITE_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('http-equiv="Content-Security-Policy"', html)
        self.assertIn("default-src 'self'", html)
        self.assertNotIn("file:///", html)
        self.assertNotIn("cdn.plot.ly", html)

        app_js = (SITE_DIR / "assets" / "app.js").read_text(encoding="utf-8")
        forbidden = [
            "innerHTML",
            "outerHTML",
            "document.write",
            "insertAdjacentHTML",
            "eval(",
            "new Function",
        ]
        for token in forbidden:
            self.assertNotIn(token, app_js, f"Forbidden unsafe DOM/JS sink found in app.js: {token}")

    def test_no_nan_undefined_or_broken_relative_links(self) -> None:
        html = (SITE_DIR / "index.html").read_text(encoding="utf-8")
        charts_js = (SITE_DIR / "assets" / "charts_data.js").read_text(encoding="utf-8")

        for label, content in [("index.html", html), ("charts_data.js", charts_js)]:
            self.assertNotIn("file:///", content, f"Local file URI leaked into {label}")
            self.assertIsNone(re.search(r"\bNaN\b", content), f"NaN found in {label}")
            self.assertIsNone(re.search(r"\bundefined\b", content), f"undefined found in {label}")

        # Validate every relative href/src targeting assets/, downloads/, or images/
        matches = re.findall(r'(?:href|src)="((?:assets|downloads|images)/[^"]+)"', html)
        self.assertGreater(len(matches), 5, "Expected multiple relative asset/download/image links")
        for rel in matches:
            target = SITE_DIR / rel
            self.assertTrue(target.exists(), f"Broken relative link in index.html: {rel}")

    def test_charts_data_json_validity(self) -> None:
        lines = (SITE_DIR / "assets" / "charts_data.js").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lines), 2, "Expected CHARTS_BY_LANG and SIM_DATA declarations")

        self.assertTrue(lines[0].startswith("const CHARTS_BY_LANG = "))
        charts_obj = json.loads(lines[0].removeprefix("const CHARTS_BY_LANG = ").rstrip(";"))
        self.assertIn("ro", charts_obj)
        self.assertIn("en", charts_obj)
        for lang in ("ro", "en"):
            self.assertIn("static", charts_obj[lang])
            self.assertIn("fan", charts_obj[lang])
            self.assertIn("oos", charts_obj[lang])
            self.assertGreaterEqual(len(charts_obj[lang]["static"]), 10)

        self.assertTrue(lines[1].startswith("const SIM_DATA = "))
        sim_obj = json.loads(lines[1].removeprefix("const SIM_DATA = ").rstrip(";"))
        for key in (
            "forecast_quarters",
            "baseline_qoq",
            "baseline_map",
            "p10",
            "p90",
            "hist_levels",
            "ea20_weights",
            "robor_weights",
        ):
            self.assertIn(key, sim_obj, f"Missing SIM_DATA key: {key}")
        self.assertGreaterEqual(len(sim_obj["hist_levels"]), 7)
        self.assertEqual(len(sim_obj["forecast_quarters"]), len(sim_obj["baseline_qoq"]))


if __name__ == "__main__":
    unittest.main()

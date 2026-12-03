"""
Tests for cashpilot/reports.py: all three reports for all three sample
businesses (spec Feature 8, Definition of Done), the parts every report must
have, the planted numbers each one should show, saving, and safety.

Before building the reports, the test saves Nimbus's loan-vs-equity funding
comparison and Brightpath's "largest customer leaves" scenario (TESTING.md
scenario 2), so the reports' saved-decision and saved-scenario sections are
checked too. Everything happens in a temporary folder.

Run all tests with:   python -m unittest discover tests
"""

import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from cashpilot import categorizer, decisions, reports, scenarios, storage
from cashpilot import profile as prof

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))     # to import the sample-report script
import generate_sample_reports as sample_script       # noqa: E402

TODAY = date(2026, 12, 3)
FIXTURE_FOLDER = PROJECT_ROOT / "tests" / "fixtures" / "small_cafe"
SAMPLE_REPORT_NAMES = ["riverbend_coffee_owner.html", "nimbus_labs_investor.html",
                       "brightpath_agency_lender.html"]


def settings_and_types(folder):
    profile = prof.load_profile(folder)
    types = categorizer.category_types(prof.load_template(profile["template_id"]))
    return profile, types, prof.effective_settings(profile, storage.load_config())


class TestSampleReports(unittest.TestCase):
    """Build all 9 reports once, then check what's in them."""

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folders = {slug: prof.load_sample_business(slug, Path(temp.name))
                       for slug in prof.SAMPLE_SLUGS}

        folder = cls.folders["nimbus_labs"]
        profile, types, settings = settings_and_types(folder)
        start = decisions.starting_point(profile, storage.load_transactions(folder), types,
                                         settings)
        results = decisions.compare_funding(250000, start, settings,
                                            {"annual_rate_pct": 9, "months": 60}, None, 2000000)
        decisions.save_decision(folder, decisions.funding_record(
            250000, results, decisions.funding_assumptions(start, settings)), TODAY)

        folder = cls.folders["brightpath_agency"]
        profile, types, settings = settings_and_types(folder)
        base = scenarios.baseline(profile, storage.load_transactions(folder), types, settings)
        result = scenarios.run_scenario(base, scenarios.preset("top_customer", base))
        scenarios.save_scenario(folder, scenarios.scenario_record(
            result, scenarios.scenario_assumptions(base, settings)), TODAY)

        cls.pages = {}
        for slug, folder in cls.folders.items():
            for audience in reports.AUDIENCES:
                cls.pages[slug, audience] = reports.build_report(folder, audience, TODAY)

    def test_every_report_has_the_required_parts(self):
        names = {"riverbend_coffee": "Riverbend Coffee Co.", "nimbus_labs": "Nimbus Labs",
                 "brightpath_agency": "Brightpath Agency"}
        for (slug, audience), page in self.pages.items():
            with self.subTest(sample=slug, audience=audience):
                self.assertTrue(page.startswith("<!DOCTYPE html>"))
                self.assertIn(names[slug], page)
                self.assertIn(reports.AUDIENCES[audience], page)
                self.assertIn("2026-12-03", page)                       # report date
                self.assertIn("to 2026-11-30", page)                    # data date range
                self.assertIn(reports.SAMPLE_LABEL, page)
                self.assertIn("Prepared with CashPilot", page)
                self.assertIn("cash-basis and based on stated assumptions", page)
                self.assertIn("<h2>Assumptions</h2>", page)
                self.assertIn("It is not financial, legal, or tax advice.", page)
                self.assertIn("data:image/png;base64,", page)          # at least one chart

    def test_reports_are_self_contained(self):
        for key, page in self.pages.items():
            with self.subTest(report=key):
                for outside in ("http://", "https://", "<script", "<link"):
                    self.assertNotIn(outside, page)

    def test_riverbend_owner_report(self):
        page = self.pages["riverbend_coffee", "owner"]
        self.assertIn("Net margin below target in Nov 2026", page)          # 3 things to know
        self.assertIn("57.7%", page)                                        # gross margin
        self.assertIn("$41,138", page)                                      # November revenue
        self.assertIn("Repairs &amp; Maintenance", page)                    # escaped "&"
        self.assertIn("SYSCO FOODS INV 88213", page)                        # duplicate payment
        self.assertIn("Budget vs actual: Nov 2026", page)
        self.assertEqual(page.count("data:image/png;base64,"), 4)           # all 4 charts

    def test_brightpath_lender_report(self):
        page = self.pages["brightpath_agency", "lender"]
        self.assertIn("Debt service coverage (DSCR): No debt.", page)
        self.assertIn("Largest customer leaves (Lumen Health Partners)", page)
        self.assertIn("-$19,277", page)
        self.assertIn("8.9 mo", page)
        self.assertIn("No proposed loan has been saved", page)

    def test_nimbus_investor_report(self):
        page = self.pages["nimbus_labs", "investor"]
        self.assertIn("Low runway: about 5.0 months of cash left", page)
        self.assertIn("+12.6%", page)                                       # growth vs October
        self.assertIn("Monthly burn rate", page)
        self.assertIn("$62,326", page)
        self.assertIn("11.1% of the company", page)                         # saved equity option
        self.assertIn("Not checked: Customer concentration", page)

    def test_nimbus_lender_report_checks_the_proposed_loan(self):
        page = self.pages["nimbus_labs", "lender"]
        self.assertIn("Ability to service a proposed loan", page)
        self.assertIn("$5,189.59", page)                                    # monthly payment
        self.assertIn("-12.01", page)                                       # DSCR with the loan
        self.assertIn("Does not meet your criteria", page)


class TestSavingAndSafety(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.businesses = Path(temp.name)

    def make_business(self, name):
        """A new coffee-shop business holding the hand-made fixture's transactions."""
        profile = prof.new_profile(name, "coffee_shop", 5000.0, "2026-08-31")
        folder = prof.create_business(profile, self.businesses)
        shutil.copyfile(FIXTURE_FOLDER / "transactions.csv", folder / "transactions.csv")
        return folder

    def test_generate_saves_the_file_and_logs_it(self):
        folder = self.make_business("Test Cafe")
        path = reports.generate_report(folder, "owner", TODAY)
        self.assertEqual(path, folder / "reports" / "2026-12-03_owner.html")
        self.assertTrue(path.exists())
        self.assertNotIn(reports.SAMPLE_LABEL, path.read_text(encoding="utf-8"))  # not a sample
        last = storage.read_audit_log(folder)[-1]
        self.assertEqual(last["action"], "report_generated")
        self.assertIn("reports/2026-12-03_owner.html", last["details"])

    def test_names_are_escaped(self):
        folder = self.make_business("Bob's <Bikes> & Co")
        page = reports.build_report(folder, "investor", TODAY)
        self.assertIn("Bob&#x27;s &lt;Bikes&gt; &amp; Co", page)
        self.assertNotIn("<Bikes>", page)

    def test_needs_a_complete_month(self):
        profile = prof.new_profile("Brand New", "coffee_shop", 1000.0, "2026-11-01")
        folder = prof.create_business(profile, self.businesses)
        with self.assertRaises(reports.ReportError):
            reports.build_report(folder, "owner", TODAY)

    def test_unknown_audience(self):
        with self.assertRaises(ValueError):
            reports.build_report(self.make_business("Test Cafe"), "press", TODAY)


class TestSampleReportFiles(unittest.TestCase):
    """The reports in sample_reports/ that are committed for the professor."""

    def test_disclaimer_wording_matches_the_app(self):
        import main        # main.py only starts the app when it's run, not when imported
        self.assertEqual(main.DISCLAIMER, "DISCLAIMER: " + reports.DISCLAIMER)

    def test_script_writes_one_report_per_sample(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = sample_script.generate_sample_reports(Path(temp))
            self.assertEqual([path.name for path in paths], SAMPLE_REPORT_NAMES)
            riverbend, nimbus, brightpath = [path.read_text(encoding="utf-8") for path in paths]
        for page in (riverbend, nimbus, brightpath):
            self.assertIn("2026-12-01", page)                      # the fixed report date
            self.assertIn(reports.SAMPLE_LABEL, page)
        self.assertIn("Second espresso machine", riverbend)       # saved comparison
        self.assertIn("Revenue -20%", riverbend)                  # saved scenario
        self.assertIn("11.1% of the company", nimbus)             # loan vs equity
        self.assertIn("Lumen Health Partners", brightpath)
        self.assertIn("-$19,277", brightpath)

    def test_committed_sample_reports_are_present_and_complete(self):
        for name in SAMPLE_REPORT_NAMES:
            with self.subTest(report=name):
                path = PROJECT_ROOT / "sample_reports" / name
                self.assertTrue(path.exists(), "Run: python scripts/generate_sample_reports.py")
                page = path.read_text(encoding="utf-8")
                self.assertIn(reports.SAMPLE_LABEL, page)
                self.assertIn(reports.DISCLAIMER, page)
                self.assertIn("data:image/png;base64,", page)


if __name__ == "__main__":
    unittest.main()

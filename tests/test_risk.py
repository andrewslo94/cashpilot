"""
Tests for cashpilot/risk.py: each risk & control check, the planted issues in
the three sample businesses, and the owner's flag reviews.

Most checks are tested with a few made-up transactions, so the expected
result is easy to see. The planted issues come from sample_data/PLANTED_ISSUES.md.
Tests that save anything use a temporary folder, so the real businesses/
folder is never touched.

Run all tests with:   python -m unittest discover tests
"""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from cashpilot import categorizer, storage
from cashpilot import forecast as fc
from cashpilot import profile as prof
from cashpilot import risk
from cashpilot import statements as st

FIXTURE_FOLDER = Path(__file__).resolve().parent / "fixtures" / "small_cafe"
TYPES = categorizer.category_types(prof.load_template("coffee_shop"))
SETTINGS = storage.load_config()          # the standard thresholds from config.json


def made_up(day, amount, category, description="TEST", counterparty=""):
    """A small made-up transaction for tests."""
    return {"date": day, "description": description, "amount": amount,
            "counterparty": counterparty, "account": "", "category": category}


def checks_found(flags):
    """{(check, severity), ...} for a list of flags."""
    return {(flag["check"], flag["severity"]) for flag in flags}


class TestTransactionChecks(unittest.TestCase):

    def test_duplicate_payments(self):
        transactions = [
            made_up("2026-10-01", -50.0, "Rent", "RENT"),
            made_up("2026-10-04", -50.0, "Rent", "RENT"),                  # 3 days: flagged
            made_up("2026-10-13", -100.0, "Ingredients & Supplies", "SYSCO INV 1"),
            # The same payment 2 days later (capitals and spaces don't matter): flagged.
            made_up("2026-10-15", -100.0, "Ingredients & Supplies", "sysco  inv 1"),
            made_up("2026-10-20", -100.0, "Ingredients & Supplies", "SYSCO INV 1"),   # 5 days later
            made_up("2026-10-21", -101.0, "Ingredients & Supplies", "SYSCO INV 1"),   # other amount
            made_up("2026-10-22", 80.0, "Card Sales", "SQUARE"),
            made_up("2026-10-22", 80.0, "Card Sales", "SQUARE"),           # money in: not a payment
            made_up("2026-10-25", -900.0, "Transfers", "TO SAVINGS"),
            made_up("2026-10-26", -900.0, "Transfers", "TO SAVINGS"),      # transfers: not payments
        ]
        flags = risk.check_duplicates(transactions, TYPES, ["2026-10"], SETTINGS)
        self.assertEqual([flag["subject"] for flag in flags], ["RENT", "SYSCO INV 1"])
        self.assertEqual(checks_found(flags), {("duplicate_payment", risk.WARNING)})
        self.assertEqual(flags[0]["area"], risk.INTERNAL_CONTROL)
        self.assertIn("paid on 2026-10-13 and again on 2026-10-15", flags[1]["found"])
        self.assertEqual(risk.check_duplicates(transactions, TYPES, ["2026-09"], SETTINGS), [])

    def test_large_payments(self):
        transactions = [
            made_up("2026-11-02", -5000.0, "Equipment Purchases", "OVEN"),   # exactly: flagged
            made_up("2026-11-03", -4999.99, "Rent", "RENT"),
            made_up("2026-11-04", -9000.0, "Payroll", "PAYROLL"),            # payroll: left out
            made_up("2026-11-05", -6000.0, "Loan Payments", "LOAN"),         # loan: left out
            made_up("2026-11-06", -7000.0, "Transfers", "TO SAVINGS"),       # transfer: left out
            made_up("2026-11-07", -5500.0, "Owner Draws", "OWNER DRAW"),
            made_up("2026-11-08", 9000.0, "Card Sales", "SQUARE"),           # money in
            made_up("2026-10-08", -8000.0, "Rent", "RENT"),                  # outside the months
        ]
        flags = risk.check_large_payments(transactions, TYPES, ["2026-11"], SETTINGS)
        self.assertEqual([flag["amount"] for flag in flags], [5000, 5500])
        self.assertEqual(checks_found(flags), {("large_payment", risk.INFO)})

    def test_uncategorized_spending(self):
        transactions = [made_up("2026-11-02", -900.0, "Rent"),
                        made_up("2026-11-03", -100.0, "Uncategorized"),
                        made_up("2026-11-04", -10000.0, "Transfers")]   # transfers don't count
        flags = risk.check_uncategorized(transactions, TYPES, ["2026-11"], SETTINGS)
        self.assertEqual(checks_found(flags), {("uncategorized_spending", risk.INFO)})
        self.assertIn("10.0%", flags[0]["found"])
        exactly_five = [made_up("2026-11-02", -950.0, "Rent"),
                        made_up("2026-11-03", -50.0, "Uncategorized")]
        self.assertEqual(risk.check_uncategorized(exactly_five, TYPES, ["2026-11"], SETTINGS), [])


class TestMonthChecks(unittest.TestCase):

    def test_spending_spikes(self):
        transactions = [made_up("2026-08-01", 1000.0, "Card Sales"),
                        made_up("2026-11-30", 1000.0, "Card Sales")]   # Aug-Nov are complete
        for month in ("2026-08", "2026-09", "2026-10"):
            transactions += [made_up(f"{month}-10", -100.0, "Repairs & Maintenance"),
                             made_up(f"{month}-10", -1000.0, "Utilities"),
                             made_up(f"{month}-10", -100.0, "Marketing")]
        transactions += [
            made_up("2026-11-10", -500.0, "Repairs & Maintenance"),   # 500 vs 100: spike
            made_up("2026-11-10", -1240.0, "Utilities"),              # only 124% of 1,000
            made_up("2026-11-10", -300.0, "Marketing"),               # up only $200
            made_up("2026-11-10", -300.0, "Payroll"),                 # new spending: spike
        ]
        flags = risk.check_spikes(transactions, TYPES, "2026-11", SETTINGS)
        self.assertEqual({flag["subject"] for flag in flags}, {"Repairs & Maintenance", "Payroll"})
        repairs = next(flag for flag in flags if flag["subject"] == "Repairs & Maintenance")
        self.assertEqual(repairs["amount"], 400)
        self.assertIn("average of $100 a month (Aug 2026 to Oct 2026)", repairs["found"])
        only_november = [t for t in transactions if t["date"] >= "2026-11-01"]
        self.assertIsNone(risk.check_spikes(only_november, TYPES, "2026-11", SETTINGS))

    def test_budget_overrun(self):
        transactions = storage.load_transactions(FIXTURE_FOLDER)
        budget = {"Card Sales": 10000, "Ingredients & Supplies": 4000, "Rent": 1500}
        flags = risk.check_budget(transactions, TYPES, budget, "2026-11", SETTINGS)
        self.assertEqual([flag["subject"] for flag in flags], ["Ingredients & Supplies"])
        self.assertIn("(+12.5%)", flags[0]["found"])
        self.assertIsNone(risk.check_budget(transactions, TYPES, {}, "2026-11", SETTINGS))

    def test_margins(self):
        profile = {"target_gross_margin_pct": 65, "target_net_margin_pct": 8}

        def pl(gross, net, revenue=1000.0):
            return {"month": "2026-11", "revenue": revenue, "gross_margin_pct": gross,
                    "net_margin_pct": net}
        flags = risk.check_margins(pl(50, 5), profile)
        self.assertEqual(checks_found(flags),
                         {("gross_margin", risk.WARNING), ("net_margin", risk.INFO)})
        self.assertEqual([round(flag["amount"], 2) for flag in flags], [150, 30])
        negative = risk.check_margins(pl(70, -10), profile)
        self.assertEqual(checks_found(negative), {("net_margin", risk.WARNING)})
        self.assertIn("lost money", negative[0]["found"])
        self.assertEqual(risk.check_margins(pl(65, 8), profile), [])     # exactly on target
        self.assertIsNone(risk.check_margins(pl(None, None, 0.0), profile))


class TestLookbackChecks(unittest.TestCase):

    def test_customer_concentration(self):
        def revenue(named_share):
            return [made_up("2026-11-02", 100.0 - named_share, "Card Sales"),
                    made_up("2026-11-03", float(named_share), "Catering & Events",
                            counterparty="Acme")]
        self.assertEqual(risk.check_customer_concentration(revenue(25), TYPES, ["2026-11"],
                                                           SETTINGS), [])
        warning = risk.check_customer_concentration(revenue(30), TYPES, ["2026-11"], SETTINGS)
        self.assertEqual(checks_found(warning), {("customer_concentration", risk.WARNING)})
        critical = risk.check_customer_concentration(revenue(45), TYPES, ["2026-11"], SETTINGS)
        self.assertEqual(checks_found(critical), {("customer_concentration", risk.CRITICAL)})
        unnamed = [made_up("2026-11-02", 100.0, "Card Sales")]
        self.assertIsNone(risk.check_customer_concentration(unnamed, TYPES, ["2026-11"],
                                                            SETTINGS))

    def test_vendor_concentration(self):
        costs = [made_up("2026-11-02", -500.0, "Ingredients & Supplies", counterparty="Sysco"),
                 made_up("2026-11-03", -300.0, "Coffee Beans", counterparty="Local Roaster"),
                 made_up("2026-11-04", -200.0, "Packaging & Disposables")]
        flags = risk.check_vendor_concentration(costs, TYPES, ["2026-11"], SETTINGS)
        self.assertEqual(checks_found(flags), {("vendor_concentration", risk.INFO)})
        self.assertIn("Sysco received $500, 50.0%", flags[0]["found"])
        even = [made_up("2026-11-02", -400.0, "Ingredients & Supplies", counterparty="Sysco"),
                made_up("2026-11-03", -600.0, "Coffee Beans")]
        self.assertEqual(risk.check_vendor_concentration(even, TYPES, ["2026-11"], SETTINGS), [])
        unnamed = [made_up("2026-11-02", -400.0, "Coffee Beans")]
        self.assertIsNone(risk.check_vendor_concentration(unnamed, TYPES, ["2026-11"], SETTINGS))

    def test_debt_coverage(self):
        fixture = storage.load_transactions(FIXTURE_FOLDER)
        dscr, income, debt = risk.debt_service_coverage(
            fixture, TYPES, ["2026-09", "2026-10", "2026-11"], [])
        self.assertAlmostEqual(income, 1333.33, places=2)     # (3,500 + 2,700 - 2,200) / 3
        self.assertEqual(debt, 500)
        self.assertAlmostEqual(dscr, 2.67, places=2)

        def month(operating_income, loan_payment):
            rows = [made_up("2026-11-02", 1000.0, "Card Sales"),
                    made_up("2026-11-03", -(1000.0 - operating_income), "Rent")]
            if loan_payment:
                rows.append(made_up("2026-11-04", -loan_payment, "Loan Payments"))
            return rows
        exactly_one = risk.check_dscr(month(100, 100), TYPES, ["2026-11"], [], SETTINGS)
        self.assertEqual(checks_found(exactly_one), {("weak_dscr", risk.WARNING)})
        below_one = risk.check_dscr(month(90, 100), TYPES, ["2026-11"], [], SETTINGS)
        self.assertEqual(checks_found(below_one), {("weak_dscr", risk.CRITICAL)})
        self.assertEqual(risk.check_dscr(month(125, 100), TYPES, ["2026-11"], [], SETTINGS), [])
        no_debt = risk.debt_service_coverage(month(100, 0), TYPES, ["2026-11"], [])
        self.assertIsNone(no_debt[0])
        loan = {"monthly_payment": 50.0}             # no payments in the data: use the loan
        self.assertEqual(risk.debt_service_coverage(month(100, 0), TYPES, ["2026-11"],
                                                    [loan])[0], 2.0)


class TestCashChecks(unittest.TestCase):

    def test_cushion_breach_from_the_forecast(self):
        fixture = storage.load_transactions(FIXTURE_FOLDER)
        profile = {"opening_cash": 5000.0, "opening_cash_date": "2026-08-31", "loans": []}
        falling = fc.build_forecast(profile, fixture, TYPES,
                                    dict(SETTINGS, monthly_growth_rate=-0.5))
        flags = risk.check_cushion(falling)
        self.assertEqual(checks_found(flags), {("cushion_breach", risk.CRITICAL)})
        self.assertIn("Jan 2027 (month 2 of the forecast)", flags[0]["found"])
        steady = fc.build_forecast(profile, fixture, TYPES, SETTINGS)
        self.assertEqual(risk.check_cushion(steady), [])
        self.assertEqual(risk.check_runway(steady, SETTINGS), [])   # 75.9 months

    def test_low_runway(self):
        losing = [made_up("2026-09-01", 1000.0, "Card Sales"),
                  made_up("2026-09-30", -2000.0, "Rent")]         # -1,000 a month
        for opening, severity in ((5000.0, risk.WARNING), (3500.0, risk.CRITICAL)):
            with self.subTest(opening_cash=opening):
                profile = {"opening_cash": opening, "opening_cash_date": "2026-08-31",
                           "loans": []}
                result = fc.build_forecast(profile, losing, TYPES, SETTINGS)
                self.assertEqual(checks_found(risk.check_runway(result, SETTINGS)),
                                 {("low_runway", severity)})

    def test_not_enough_data(self):
        mid_month = [made_up("2026-11-10", 100.0, "Card Sales")]
        profile = {"opening_cash": 0.0, "opening_cash_date": "2026-11-01", "loans": [],
                   "target_gross_margin_pct": 65, "target_net_margin_pct": 8}
        result = risk.run_checks(profile, mid_month, TYPES, {}, SETTINGS)
        self.assertEqual(result["flags"], [])
        self.assertEqual(result["unavailable"], [risk.NEED_DATA_NOTE])


class TestSampleBusinesses(unittest.TestCase):
    """Every planted issue is flagged, and nothing else (sample_data/PLANTED_ISSUES.md)."""

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        config = storage.load_config()
        cls.results = {}
        cls.data = {}
        for slug in prof.SAMPLE_SLUGS:
            folder = prof.load_sample_business(slug, Path(temp.name))
            profile = prof.load_profile(folder)
            types = categorizer.category_types(prof.load_template(profile["template_id"]))
            transactions = storage.load_transactions(folder)
            cls.data[slug] = (profile, transactions, types)
            cls.results[slug] = risk.run_checks(profile, transactions, types,
                                                st.load_budget(folder, types),
                                                prof.effective_settings(profile, config))

    def summary(self, slug):
        """[(check, severity, subject), ...] in the order shown."""
        return [(f["check"], f["severity"], f["subject"]) for f in self.results[slug]["flags"]]

    def test_riverbend(self):
        self.assertEqual(sorted(self.summary("riverbend_coffee")), sorted([
            ("net_margin", risk.WARNING, "net margin"),                        # -16.6%
            ("spending_spike", risk.WARNING, "Repairs & Maintenance"),         # R2
            ("budget_overrun", risk.WARNING, "Repairs & Maintenance"),
            ("gross_margin", risk.WARNING, "gross margin"),                    # R3: 57.7%
            ("duplicate_payment", risk.WARNING, "SYSCO FOODS INV 88213"),      # R1
            ("large_payment", risk.INFO,
             "2026-09-22|EQUIPMENT PURCHASE - NORTHWEST RESTAURANT SUPPLY|6250.00"),   # R5
        ]))
        self.assertEqual(self.results["riverbend_coffee"]["unavailable"], [])
        profile, transactions, types = self.data["riverbend_coffee"]
        dscr = risk.debt_service_coverage(transactions, types, ["2026-09", "2026-10", "2026-11"],
                                          profile["loans"])[0]
        self.assertEqual(round(dscr, 1), 4.2)

    def test_riverbend_has_no_critical_flags(self):
        severities = {flag["severity"] for flag in self.results["riverbend_coffee"]["flags"]}
        self.assertNotIn(risk.CRITICAL, severities)

    def test_nimbus(self):
        found = self.summary("nimbus_labs")
        self.assertEqual(sorted(found[:6]), sorted([
            ("low_runway", risk.WARNING, "runway"),                            # N1: 5.0 months
            ("net_margin", risk.WARNING, "net margin"),
            ("cushion_breach", risk.WARNING, "cushion"),                       # Feb 2027
            ("gross_margin", risk.WARNING, "gross margin"),
            ("spending_spike", risk.WARNING, "Cloud Hosting"),
            ("budget_overrun", risk.WARNING, "Cloud Hosting"),                 # N2: +35.8%
        ]))
        info = found[6:]
        self.assertEqual([check for check, _severity, _subject in info].count("large_payment"), 3)
        self.assertIn(("vendor_concentration", risk.INFO, "Amazon Web Services"), info)
        self.assertEqual(len(info), 4)
        self.assertTrue(any(note.startswith("Customer concentration")
                            for note in self.results["nimbus_labs"]["unavailable"]))

    def test_brightpath(self):
        flags = self.results["brightpath_agency"]["flags"]
        self.assertEqual(self.summary("brightpath_agency"),
                         [("customer_concentration", risk.CRITICAL, "Lumen Health Partners")])
        self.assertIn("44.8%", flags[0]["found"])                             # B1


class TestReviews(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.flag = risk.make_flag("duplicate_payment", "SYSCO|100.00|2026-10-14", risk.WARNING,
                                   risk.INTERNAL_CONTROL, "Possible duplicate payment: SYSCO",
                                   "'SYSCO' for $100.00 was paid on 2026-10-13 and 2026-10-14.",
                                   "why", "safeguard", 100.0)
        self.other = risk.make_flag("large_payment", "x", risk.INFO, risk.INTERNAL_CONTROL,
                                    "Large payment", "found", "why", "safeguard", 6000.0)

    def test_new_flags_are_open(self):
        open_flags, hidden = risk.apply_reviews([self.flag, self.other], {})
        self.assertEqual((len(open_flags), hidden), (2, 0))
        self.assertIsNone(open_flags[0]["review"])

    def test_reviewed_and_dismissed_flags_are_hidden(self):
        for decision in ("reviewed_ok", "dismissed"):
            with self.subTest(decision=decision):
                risk.review_flag(self.folder, self.flag, decision)
                open_flags, hidden = risk.apply_reviews([self.flag, self.other],
                                                        risk.load_reviews(self.folder))
                self.assertEqual(([f["id"] for f in open_flags], hidden), ([self.other["id"]], 1))

    def test_needs_action_stays_open(self):
        risk.review_flag(self.folder, self.flag, "needs_action", "  Call Sysco on Monday ")
        open_flags, hidden = risk.apply_reviews([self.flag], risk.load_reviews(self.folder))
        self.assertEqual(hidden, 0)
        self.assertEqual(open_flags[0]["review"]["decision"], "needs_action")
        self.assertEqual(open_flags[0]["review"]["note"], "Call Sysco on Monday")

    def test_flag_comes_back_when_its_numbers_change(self):
        risk.review_flag(self.folder, self.flag, "reviewed_ok")
        changed = dict(self.flag,
                       found="'SYSCO' for $100.00 was paid on 2026-10-13 and 2026-10-15.")
        open_flags, hidden = risk.apply_reviews([changed], risk.load_reviews(self.folder))
        self.assertEqual((len(open_flags), hidden), (1, 0))
        self.assertIsNone(open_flags[0]["review"])

    def test_review_is_saved_and_logged(self):
        risk.review_flag(self.folder, self.flag, "reviewed_ok", "Checked: two invoices",
                         today=date(2026, 12, 3))
        saved = risk.load_reviews(self.folder)[self.flag["id"]]
        self.assertEqual((saved["decision"], saved["date"]), ("reviewed_ok", "2026-12-03"))
        log = storage.read_audit_log(self.folder)
        self.assertEqual(log[-1]["action"], "flag_reviewed")
        self.assertEqual(log[-1]["details"], "Reviewed - OK: Possible duplicate payment: SYSCO "
                                             "(warning). Note: Checked: two invoices")

    def test_bad_decision_and_damaged_file(self):
        with self.assertRaises(ValueError):
            risk.review_flag(self.folder, self.flag, "ignore_forever")
        self.assertEqual(risk.load_reviews(self.folder), {})               # nothing saved
        for content in ([], {"reviews": {"x": {"decision": "maybe", "found": ""}}}):
            with self.subTest(content=content):
                storage.write_json(self.folder / "flag_reviews.json", content)
                with self.assertRaises(storage.StorageError):
                    risk.load_reviews(self.folder)


if __name__ == "__main__":
    unittest.main()

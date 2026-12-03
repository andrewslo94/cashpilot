"""
Tests for cashpilot/statements.py: months, the P&L, budgets, targets, trend,
KPIs, customer share, and current cash.

Part 1 uses a tiny hand-made fixture, tests/fixtures/small_cafe/transactions.csv
(coffee shop categories, opening cash $5,000 on 2026-08-31). Every expected
number below was worked out by hand:

                          Sep 2026        Oct 2026              Nov 2026
  Revenue                 12,000          12,000                 9,000
    (card + catering)     10,000+2,000    8,000+4,000            6,000+3,000
  COGS                     3,000           3,500 (3,600-100 refund) 4,500
  Gross profit             9,000 (75.0%)   8,500 (70.83%)         4,500 (50.0%)
  Operating expenses       5,500           5,800                  6,700
    (payroll 4,000 + rent 1,500; Oct + utilities 300; Nov + taxes 1,200)
  Operating income         3,500           2,700                 -2,200
  Debt service               500             500                    500
  Net cash income          3,000 (25.0%)   2,200 (18.33%)        -2,700 (-30.0%)
  Memo                       -             capex 2,500, draws 1,000,  uncategorized in 80
                                           loan proceeds 20,000,
                                           uncategorized out 50
  Net cash flow            3,000          18,650                 -2,620
    (all money in - out, except the Sep transfer of 1,000)

  Complete months: Sep-Nov (data runs 2026-08-31 to 2026-12-02).
  Current cash: 5,000 + 3,000 + 18,650 - 2,620 + 500 (Dec 2) = 24,530. The Aug 31
  sale is on the opening cash date, so it's already in the $5,000.
  Revenue growth Nov vs Oct: (9,000 - 12,000) / 12,000 = -25.0%.
  Top customer Sep-Nov: Acme Corp 6,000 of 33,000 revenue = 18.18%.

Part 2 loads the three sample businesses and checks every month against the
generator's answer key (sample_data/expected_totals.json) and the planted
results in sample_data/PLANTED_ISSUES.md.

Run all tests with:   python -m unittest discover tests
"""

import json
import tempfile
import unittest
from pathlib import Path

from cashpilot import categorizer, importer, storage
from cashpilot import profile as prof
from cashpilot import statements as st

FIXTURE_FOLDER = Path(__file__).resolve().parent / "fixtures" / "small_cafe"
ZERO_REVENUE_FILE = Path(__file__).resolve().parent / "fixtures" / "zero_revenue_month.csv"
EXPECTED_TOTALS_FILE = storage.SAMPLE_DATA_DIR / "expected_totals.json"
SETTINGS = {"budget_overrun_pct": 10, "revenue_shortfall_pct": 10, "forecast_lookback_months": 3}
FIXTURE_BUDGET = {"Card Sales": 10000, "Catering & Events": 3000, "Ingredients & Supplies": 4000,
                  "Payroll": 4000, "Rent": 1500, "Utilities": 250, "Marketing": 200}


class FixtureTestCase(unittest.TestCase):
    """Loads the hand-made fixture once."""

    @classmethod
    def setUpClass(cls):
        cls.transactions = storage.load_transactions(FIXTURE_FOLDER)
        cls.template = prof.load_template("coffee_shop")
        cls.types = categorizer.category_types(cls.template)
        cls.profile = {"opening_cash": 5000.0, "opening_cash_date": "2026-08-31",
                       "target_gross_margin_pct": 65, "target_net_margin_pct": 8}

    def pl(self, month):
        return st.monthly_pl(self.transactions, self.types, month)


class TestMonths(FixtureTestCase):

    def test_month_helpers(self):
        self.assertEqual(st.previous_month("2026-01"), "2025-12")
        self.assertEqual(st.next_month("2025-12"), "2026-01")
        self.assertEqual(st.month_range("2025-11", "2026-02"),
                         ["2025-11", "2025-12", "2026-01", "2026-02"])
        self.assertEqual(st.last_months("2026-02", 3), ["2025-12", "2026-01", "2026-02"])
        self.assertEqual(st.days_in_month("2028-02"), 29)          # leap year
        self.assertEqual(st.month_label("2026-11"), "Nov 2026")

    def test_fixture_complete_months(self):
        self.assertEqual(st.complete_months(self.transactions), ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(st.latest_complete_month(self.transactions), "2026-11")

    def test_complete_month_edges(self):
        def dates(*days):
            return [{"date": day} for day in days]
        # Starting on the 4th and ending 3 days before the month's end both still count.
        self.assertEqual(st.complete_months(dates("2026-11-04", "2026-11-27")), ["2026-11"])
        # Starting on the 5th or ending 4 days early don't.
        self.assertEqual(st.complete_months(dates("2026-11-05", "2026-12-31")), ["2026-12"])
        self.assertEqual(st.complete_months(dates("2026-10-01", "2026-11-26")), ["2026-10"])
        self.assertEqual(st.complete_months(dates("2026-11-10", "2026-11-20")), [])
        # A month in between with no transactions still counts.
        self.assertEqual(st.complete_months(dates("2026-09-01", "2026-11-30")),
                         ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(st.complete_months([]), [])
        self.assertIsNone(st.latest_complete_month([]))

    def test_change(self):
        self.assertEqual(st.change(9000, 12000), (-3000, -25.0))
        difference, pct = st.change(3000, -2700)          # % is measured against the size of -2,700
        self.assertEqual(difference, 5700)
        self.assertAlmostEqual(pct, 211.11, places=2)
        self.assertEqual(st.change(5, 0), (5, None))


class TestMonthlyPL(FixtureTestCase):

    def test_september(self):
        pl = self.pl("2026-09")
        self.assertEqual((pl["revenue"], pl["cogs"], pl["gross_profit"]), (12000, 3000, 9000))
        self.assertAlmostEqual(pl["gross_margin_pct"], 75.0, places=2)
        self.assertEqual(pl["operating_expense_lines"], {"Payroll": 4000, "Rent": 1500})
        self.assertEqual((pl["operating_income"], pl["debt_service"], pl["net_cash_income"]),
                         (3500, 500, 3000))
        self.assertAlmostEqual(pl["net_margin_pct"], 25.0, places=2)
        self.assertEqual(pl["net_cash_flow"], 3000)          # the transfer is left out

    def test_october_refund_and_memo_lines(self):
        pl = self.pl("2026-10")
        self.assertEqual(pl["revenue_lines"], {"Card Sales": 8000, "Catering & Events": 4000})
        self.assertEqual(pl["cogs"], 3500)                  # 3,600 less a 100 refund
        self.assertAlmostEqual(pl["gross_margin_pct"], 70.83, places=2)
        self.assertEqual(pl["operating_expenses"], 5800)
        self.assertEqual(pl["net_cash_income"], 2200)
        self.assertAlmostEqual(pl["net_margin_pct"], 18.33, places=2)
        self.assertEqual((pl["capex"], pl["owner_draws"], pl["financing_in"]), (2500, 1000, 20000))
        self.assertEqual((pl["uncategorized_in"], pl["uncategorized_out"]), (0, 50))
        self.assertEqual(pl["net_cash_flow"], 18650)

    def test_november_loss(self):
        pl = self.pl("2026-11")
        self.assertEqual((pl["revenue"], pl["cogs"], pl["gross_profit"]), (9000, 4500, 4500))
        self.assertAlmostEqual(pl["gross_margin_pct"], 50.0, places=2)
        self.assertEqual(pl["operating_expense_lines"],
                         {"Payroll": 4000, "Rent": 1500, "Taxes": 1200})
        self.assertEqual((pl["operating_income"], pl["net_cash_income"]), (-2200, -2700))
        self.assertAlmostEqual(pl["net_margin_pct"], -30.0, places=2)
        self.assertEqual(pl["uncategorized_in"], 80)
        self.assertEqual(pl["net_cash_flow"], -2620)

    def test_month_with_no_data(self):
        pl = self.pl("2026-07")
        self.assertEqual(pl["transaction_count"], 0)
        self.assertEqual(pl["revenue"], 0)
        self.assertIsNone(pl["gross_margin_pct"])
        self.assertIsNone(pl["net_margin_pct"])

    def test_zero_revenue_month_does_not_divide_by_zero(self):
        rent_only = [{"date": "2026-07-01", "description": "RENT", "amount": -100.0,
                      "counterparty": "", "account": "", "category": "Rent"}]
        pl = st.monthly_pl(rent_only, self.types, "2026-07")
        self.assertEqual(pl["net_cash_income"], -100)
        self.assertIsNone(pl["gross_margin_pct"])
        self.assertIsNone(pl["net_margin_pct"])

    def test_trend(self):
        rows = st.trend(self.transactions, self.types, ["2026-09", "2026-10", "2026-11"])
        self.assertEqual([r["revenue"] for r in rows], [12000, 12000, 9000])
        self.assertEqual([r["expenses"] for r in rows], [9000, 9800, 11700])
        self.assertEqual([r["net_cash_income"] for r in rows], [3000, 2200, -2700])

    def test_targets_check(self):
        september = st.targets_check(self.pl("2026-09"), self.profile)
        self.assertEqual([row["met"] for row in september], [True, True])
        november = st.targets_check(self.pl("2026-11"), self.profile)
        self.assertEqual([row["met"] for row in november], [False, False])
        self.assertEqual(november[0]["target_pct"], 65)
        empty = st.targets_check(self.pl("2026-07"), self.profile)
        self.assertEqual([row["met"] for row in empty], [None, None])   # N/A, not a failure

    def test_current_cash(self):
        self.assertEqual(st.current_cash(self.profile, self.transactions, self.types), 24530)


class TestBudgets(FixtureTestCase):

    def test_budget_vs_actual(self):
        rows = st.budget_vs_actual(self.transactions, self.types, FIXTURE_BUDGET,
                                   "2026-11", SETTINGS)
        found = {row["category"]: (row["budget"], row["actual"], row["variance"],
                                   row["variance_pct"], row["status"]) for row in rows}
        self.assertEqual(found, {
            "Card Sales": (10000, 6000, -4000, -40.0, st.UNDER_TARGET),
            "Catering & Events": (3000, 3000, 0, 0.0, st.ON_TRACK),
            "Ingredients & Supplies": (4000, 4500, 500, 12.5, st.OVER_BUDGET),
            "Payroll": (4000, 4000, 0, 0.0, st.ON_TRACK),
            "Rent": (1500, 1500, 0, 0.0, st.ON_TRACK),
            "Utilities": (250, 0, -250, -100.0, st.ON_TRACK),
            "Marketing": (200, 0, -200, -100.0, st.ON_TRACK),
            "Taxes": (None, 1200, None, None, st.NO_BUDGET),
            "Loan Payments": (None, 500, None, None, st.NO_BUDGET),
        })
        self.assertEqual([row["category"] for row in rows][:2], ["Card Sales", "Catering & Events"])

    def test_status_thresholds(self):
        # Exactly 10% over (or under) is still on track; just past it is flagged.
        self.assertEqual(st.budget_status("operating_expense", 1000, 1100, SETTINGS), st.ON_TRACK)
        self.assertEqual(st.budget_status("operating_expense", 1000, 1100.01, SETTINGS),
                         st.OVER_BUDGET)
        self.assertEqual(st.budget_status("revenue", 1000, 900, SETTINGS), st.ON_TRACK)
        self.assertEqual(st.budget_status("revenue", 1000, 899.99, SETTINGS), st.UNDER_TARGET)
        self.assertEqual(st.budget_status("revenue", 1000, 5000, SETTINGS), st.ON_TRACK)
        self.assertEqual(st.budget_status("payroll", None, 5, SETTINGS), st.NO_BUDGET)
        self.assertEqual(st.budget_status("payroll", 0, 5, SETTINGS), st.OVER_BUDGET)

    def test_suggest_budget_from_three_month_averages(self):
        suggested = st.suggest_budget(self.transactions, self.types,
                                      ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(suggested, {
            "Card Sales": 8000, "Catering & Events": 3000,
            "Ingredients & Supplies": 3667,        # 11,000 / 3 = 3,666.67
            "Payroll": 4000, "Rent": 1500, "Utilities": 100, "Taxes": 400,
            "Loan Payments": 500, "Owner Draws": 333,
        })    # no equipment (one-time), transfers, loan proceeds, or uncategorized

    def test_adjust_budget(self):
        adjusted = st.adjust_budget({"Card Sales": 8000, "Ingredients & Supplies": 3667,
                                     "Owner Draws": 333}, self.types, 5, -10)
        self.assertEqual(adjusted, {"Card Sales": 8400, "Ingredients & Supplies": 3300,
                                    "Owner Draws": 300})


class TestBudgetFile(FixtureTestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_save_and_load(self):
        self.assertEqual(st.load_budget(self.folder, self.types), {})      # none yet
        saved = st.save_budget(self.folder, {"Rent": 1500, "Utilities": 0, "Payroll": 4000.456},
                               self.types, "Entered by hand")
        self.assertEqual(saved, {"Rent": 1500, "Payroll": 4000.46})        # $0 removes it
        self.assertEqual(st.load_budget(self.folder, self.types), saved)
        log = storage.read_audit_log(self.folder)
        self.assertEqual((log[-1]["action"], log[-1]["details"]),
                         ("budget_saved", "Entered by hand"))

    def test_invalid_budgets_are_not_saved(self):
        for bad in ({"Transfers": 100}, {"Space Lasers": 100}, {"Rent": -5}):
            with self.subTest(budget=bad):
                with self.assertRaises(ValueError):
                    st.save_budget(self.folder, bad, self.types, "x")
        self.assertFalse((self.folder / "budget.json").exists())

    def test_damaged_budget_file(self):
        for content in ([], {"monthly_budget": {"Rent": -5}}, {"monthly_budget": {"Transfers": 5}},
                        {"monthly_budget": {"Rent": "lots"}}):
            with self.subTest(content=content):
                storage.write_json(self.folder / "budget.json", content)
                with self.assertRaises(storage.StorageError):
                    st.load_budget(self.folder, self.types)


class TestCustomersAndKPIs(FixtureTestCase):

    def test_top_customer_share(self):
        months = ["2026-09", "2026-10", "2026-11"]
        self.assertEqual(st.revenue_by_customer(self.transactions, self.types, months),
                         {"Acme Corp": 6000, "Beta LLC": 3000})
        name, share = st.top_customer_share(self.transactions, self.types, months)
        self.assertEqual(name, "Acme Corp")
        self.assertAlmostEqual(share, 18.18, places=2)
        self.assertEqual(st.top_customer_share(self.transactions, self.types, ["2026-07"]),
                         (None, None))

    def test_coffee_shop_kpis(self):
        results = st.kpis(self.transactions, self.types, self.template, "2026-11", SETTINGS)
        values = [result["value"] for result in results]
        self.assertAlmostEqual(values[0], 300.00, places=2)     # 9,000 / 30 days
        self.assertAlmostEqual(values[1], 50.00, places=2)      # COGS 4,500 / 9,000
        self.assertAlmostEqual(values[2], 44.44, places=2)      # payroll 4,000 / 9,000
        self.assertEqual(results[0]["unit"], "$")

    def test_general_template_kpis(self):
        template = prof.load_template("general_small_business")
        results = st.kpis(self.transactions, self.types, template, "2026-11", SETTINGS)
        growth, _payroll, customer = results
        self.assertAlmostEqual(growth["value"], -25.0, places=2)
        self.assertAlmostEqual(customer["value"], 18.18, places=2)
        self.assertIn("Acme Corp", customer["note"])
        first = st.kpis(self.transactions, self.types, template, "2026-08", SETTINGS)
        self.assertIsNone(first[0]["value"])                     # no July revenue to compare


class TestZeroRevenueFile(unittest.TestCase):
    """
    tests/fixtures/zero_revenue_month.csv (TESTING.md scenario 3): October 2026 has
    rent and software costs and $5,000 the owner put in, but no sales at all.
    """

    def test_margins_are_na_and_nothing_divides_by_zero(self):
        template = prof.load_template("general_small_business")
        types = categorizer.category_types(template)
        report = importer.check_file(ZERO_REVENUE_FILE, [], template["rules"])
        self.assertEqual((report["rows_read"], report["categorized"]), (4, 4))
        transactions = report["transactions"]
        self.assertEqual(st.complete_months(transactions), ["2026-10"])
        pl = st.monthly_pl(transactions, types, "2026-10")
        self.assertEqual(pl["revenue"], 0)
        self.assertIsNone(pl["gross_margin_pct"])
        self.assertIsNone(pl["net_margin_pct"])
        self.assertEqual(pl["net_cash_income"], -1660)          # 1,500 + 60 + 100 of costs
        self.assertEqual(pl["financing_in"], 5000)              # the owner's money isn't revenue
        targets = st.targets_check(pl, {"target_gross_margin_pct": 50,
                                        "target_net_margin_pct": 10})
        self.assertEqual([row["met"] for row in targets], [None, None])


class TestSampleBusinesses(unittest.TestCase):
    """The P&L for every sample month matches the generator's answer key."""

    @classmethod
    def setUpClass(cls):
        cls.expected = json.loads(EXPECTED_TOTALS_FILE.read_text(encoding="utf-8"))
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.samples = {}
        config = storage.load_config()
        for slug in prof.SAMPLE_SLUGS:
            folder = prof.load_sample_business(slug, Path(temp.name))
            profile = prof.load_profile(folder)
            template = prof.load_template(profile["template_id"])
            types = categorizer.category_types(template)
            cls.samples[slug] = {
                "profile": profile, "template": template, "types": types,
                "transactions": storage.load_transactions(folder),
                "budget": st.load_budget(folder, types),
                "settings": prof.effective_settings(profile, config),
            }

    def pl(self, slug, month="2026-11"):
        sample = self.samples[slug]
        return st.monthly_pl(sample["transactions"], sample["types"], month)

    def budget_rows(self, slug):
        sample = self.samples[slug]
        rows = st.budget_vs_actual(sample["transactions"], sample["types"], sample["budget"],
                                   "2026-11", sample["settings"])
        return {row["category"]: row for row in rows}

    def test_complete_months(self):
        for slug, count in (("riverbend_coffee", 18), ("nimbus_labs", 12),
                            ("brightpath_agency", 12)):
            with self.subTest(sample=slug):
                months = st.complete_months(self.samples[slug]["transactions"])
                self.assertEqual(len(months), count)
                self.assertEqual(months[-1], "2026-11")

    def test_every_month_matches_the_answer_key(self):
        for slug in prof.SAMPLE_SLUGS:
            for month, answer in self.expected[slug]["months"].items():
                with self.subTest(sample=slug, month=month):
                    pl = self.pl(slug, month)
                    by_type = answer["by_type"]
                    self.assertAlmostEqual(pl["revenue"], by_type.get("revenue", 0), places=2)
                    self.assertAlmostEqual(pl["cogs"], -by_type.get("cogs", 0), places=2)
                    opex = sum(by_type.get(t, 0) for t in ("operating_expense", "payroll", "tax"))
                    self.assertAlmostEqual(pl["operating_expenses"], -opex, places=2)
                    self.assertAlmostEqual(pl["debt_service"], -by_type.get("debt_service", 0),
                                           places=2)
                    self.assertAlmostEqual(pl["capex"], -by_type.get("capital_expenditure", 0),
                                           places=2)
                    self.assertAlmostEqual(pl["owner_draws"], -by_type.get("owner_draw", 0),
                                           places=2)
                    self.assertAlmostEqual(pl["financing_in"], by_type.get("financing", 0),
                                           places=2)
                    self.assertAlmostEqual(pl["net_cash_flow"], answer["net_cash_flow"], places=2)

    def test_current_cash_matches_ending_cash(self):
        for slug, sample in self.samples.items():
            with self.subTest(sample=slug):
                cash = st.current_cash(sample["profile"], sample["transactions"], sample["types"])
                self.assertAlmostEqual(cash, self.expected[slug]["ending_cash"], places=2)

    def test_planted_margins_and_growth(self):
        riverbend = self.pl("riverbend_coffee")
        self.assertAlmostEqual(riverbend["revenue"], 41138.00, places=2)
        self.assertEqual(round(riverbend["gross_margin_pct"], 1), 57.7)
        self.assertEqual(round(riverbend["net_margin_pct"], 1), -16.6)
        october = self.pl("riverbend_coffee", "2026-10")
        self.assertAlmostEqual(october["revenue"], 58644.01, places=2)
        self.assertEqual(round(st.change(riverbend["revenue"], october["revenue"])[1], 1), -29.9)

        nimbus, nimbus_october = self.pl("nimbus_labs"), self.pl("nimbus_labs", "2026-10")
        self.assertEqual(round(nimbus["gross_margin_pct"], 1), 60.3)
        self.assertEqual(round(nimbus["net_margin_pct"], 1), -198.7)
        self.assertEqual(round(st.change(nimbus["revenue"], nimbus_october["revenue"])[1], 1), 12.6)

        brightpath = self.pl("brightpath_agency")
        self.assertEqual(round(brightpath["gross_margin_pct"], 1), 83.3)
        self.assertEqual(round(brightpath["net_margin_pct"], 1), 27.0)

    def test_riverbend_only_november_misses_the_gross_margin_target(self):
        sample = self.samples["riverbend_coffee"]
        missed = [month for month in st.complete_months(sample["transactions"])
                  if not st.targets_check(self.pl("riverbend_coffee", month),
                                          sample["profile"])[0]["met"]]
        self.assertEqual(missed, ["2026-11"])

    def test_planted_budget_results(self):
        riverbend = self.budget_rows("riverbend_coffee")
        for category, pct, status in (("Card Sales", -28.0, st.UNDER_TARGET),
                                      ("Delivery App Sales", -26.9, st.UNDER_TARGET),
                                      ("Cash Deposits", -2.7, st.ON_TRACK)):
            with self.subTest(category=category):
                self.assertEqual(round(riverbend[category]["variance_pct"], 1), pct)
                self.assertEqual(riverbend[category]["status"], status)
        over = {c for c, row in riverbend.items() if row["status"] == st.OVER_BUDGET}
        self.assertEqual(over, {"Repairs & Maintenance"})

        nimbus = self.budget_rows("nimbus_labs")
        self.assertEqual(round(nimbus["Cloud Hosting"]["variance_pct"], 1), 35.8)
        over = {c for c, row in nimbus.items() if row["status"] == st.OVER_BUDGET}
        self.assertEqual(over, {"Cloud Hosting"})
        self.assertEqual(round(nimbus["Subscription Revenue"]["variance_pct"], 1), 11.0)
        self.assertEqual(nimbus["Subscription Revenue"]["status"], st.ON_TRACK)

        brightpath = self.budget_rows("brightpath_agency")
        self.assertEqual({row["status"] for row in brightpath.values()} - {st.NO_BUDGET},
                         {st.ON_TRACK})
        self.assertEqual(round(brightpath["Client Revenue"]["variance_pct"], 1), 7.0)

    def test_customer_share_and_kpis(self):
        brightpath = self.samples["brightpath_agency"]
        results = st.kpis(brightpath["transactions"], brightpath["types"],
                          brightpath["template"], "2026-11", brightpath["settings"])
        self.assertEqual(round(results[0]["value"], 1), 44.8)
        self.assertIn("Lumen Health Partners", results[0]["note"])

        riverbend = self.samples["riverbend_coffee"]
        name, share = st.top_customer_share(riverbend["transactions"], riverbend["types"],
                                            ["2026-09", "2026-10", "2026-11"])
        self.assertEqual((name, round(share, 1)), ("DoorDash", 4.9))

        nimbus = self.samples["nimbus_labs"]
        results = st.kpis(nimbus["transactions"], nimbus["types"], nimbus["template"],
                          "2026-11", nimbus["settings"])
        burn, runway, growth, cloud = results
        # Without a cash position (from forecast.py), burn and runway point to the forecast.
        self.assertIsNone(burn["value"])
        self.assertIn("cash forecast", runway["note"])
        self.assertEqual(round(growth["value"], 1), 12.6)
        self.assertAlmostEqual(cloud["value"], 10863.62 / 31081.10 * 100, places=2)


if __name__ == "__main__":
    unittest.main()

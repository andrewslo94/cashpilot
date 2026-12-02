"""
Tests for cashpilot/forecast.py: lookback months, burn rate, runway, the cash
cushion, the 12-month projection, and the assumptions list.

Part 1 uses the hand-made fixture tests/fixtures/small_cafe/transactions.csv
(see tests/test_statements.py for its monthly P&L). Opening cash is $5,000 on
2026-08-31, so current cash is $24,530. The lookback is Sep-Nov 2026.
Worked out by hand:

  Average month (Sep-Nov):
    Revenue      (24,000 card + 9,000 catering) / 3          = 11,000.00
    Costs        Ingredients 11,000/3 = 3,666.67, Payroll 4,000, Rent 1,500,
                 Utilities 100, Taxes 400, Owner Draws 333.33  = 10,000.00
    Uncategorized (-50 + 80) / 3                              =    +10.00 (money in)
    Loan payments: no loans in the profile, so the past average 1,500 / 3 = 500.00
  Each projected month: cash in 11,010 - cash out 10,500 = +510
    Dec 2026 ending cash = 24,530 + 510 = 25,040 ... Nov 2027 = 24,530 + 12 x 510 = 30,650

  Actual average net cash flow (no transfer, no loan proceeds):
    Sep 3,000; Oct 18,650 - 20,000 = -1,350; Nov -2,620  ->  -970 / 3 = -323.33
    Burn rate 323.33; runway 24,530 / 323.33 = 75.87 months
    (Runway uses actual history, which includes October's one-time $2,500
    grinder; the projection leaves it out, so cash still grows.)
  Operating costs (11,000 + 12,000 + 4,500 + 300 + 1,200) / 3 = 9,666.67
    Cushion (2 months) = 19,333.33

  With revenue falling 50% a month: revenue 5,500 / 2,750 / 1,375 / 687.50
    Ending cash 19,540 / 11,800 / 2,685 / -7,117.50
    Below the cushion in Jan 2027 (month 2, critical); below $0 in Mar 2027 (month 4).

Part 2 checks the three sample businesses against sample_data/PLANTED_ISSUES.md.

Run all tests with:   python -m unittest discover tests
"""

import tempfile
import unittest
from pathlib import Path

from cashpilot import categorizer, storage
from cashpilot import forecast as fc
from cashpilot import profile as prof
from cashpilot import statements as st

FIXTURE_FOLDER = Path(__file__).resolve().parent / "fixtures" / "small_cafe"


def made_up(date, amount, category):
    """A small made-up transaction for tests."""
    return {"date": date, "description": "TEST", "amount": amount, "counterparty": "",
            "account": "", "category": category}


class FixtureTestCase(unittest.TestCase):
    """Loads the hand-made fixture and the standard settings."""

    @classmethod
    def setUpClass(cls):
        cls.transactions = storage.load_transactions(FIXTURE_FOLDER)
        cls.types = categorizer.category_types(prof.load_template("coffee_shop"))
        cls.config = storage.load_config()

    def profile(self, loans=None):
        return {"opening_cash": 5000.0, "opening_cash_date": "2026-08-31", "loans": loans or []}

    def settings(self, **changes):
        settings = dict(self.config)
        settings.update(changes)
        return settings

    def forecast(self, loans=None, **setting_changes):
        return fc.build_forecast(self.profile(loans), self.transactions, self.types,
                                 self.settings(**setting_changes))


class TestHistory(FixtureTestCase):

    def test_lookback_months(self):
        self.assertEqual(fc.lookback_months(self.transactions, self.settings()),
                         ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(fc.lookback_months(self.transactions,
                                            self.settings(forecast_lookback_months=2)),
                         ["2026-10", "2026-11"])
        self.assertEqual(fc.lookback_months(self.transactions, self.settings(), "2026-10"),
                         ["2026-09", "2026-10"])
        self.assertEqual(fc.lookback_months([], self.settings()), [])

    def test_burn_rate_and_runway(self):
        months = ["2026-09", "2026-10", "2026-11"]
        average = fc.average_net_cash_flow(self.transactions, self.types, months)
        self.assertAlmostEqual(average, -323.33, places=2)
        self.assertAlmostEqual(fc.burn_rate(average), 323.33, places=2)
        self.assertAlmostEqual(fc.runway_months(24530, fc.burn_rate(average)), 75.87, places=2)
        self.assertEqual(fc.burn_rate(500), 0)                 # cash-flow positive
        self.assertIsNone(fc.runway_months(1000, 0))
        self.assertEqual(fc.runway_months(-50, 100), 0)        # already out of cash

    def test_operating_costs_and_cushion(self):
        result = self.forecast()
        self.assertAlmostEqual(result["average_operating_outflows"], 9666.67, places=2)
        self.assertAlmostEqual(result["cushion"], 19333.33, places=2)
        self.assertFalse(result["below_cushion_now"])

    def test_baseline(self):
        revenue, others = fc.baseline(self.transactions, self.types,
                                      ["2026-09", "2026-10", "2026-11"])
        self.assertAlmostEqual(revenue, 11000, places=2)
        expected = {"Ingredients & Supplies": -3666.67, "Payroll": -4000, "Rent": -1500,
                    "Utilities": -100, "Taxes": -400, "Owner Draws": -333.33,
                    "Uncategorized": 10}
        self.assertEqual(sorted(others), sorted(expected))     # no loan, capex, transfer, financing
        for category, amount in expected.items():
            self.assertAlmostEqual(others[category], amount, places=2, msg=category)

    def test_cash_at_month_end(self):
        profile = self.profile()
        self.assertAlmostEqual(fc.cash_at_month_end(profile, self.transactions, self.types,
                                                    "2026-11"), 24030, places=2)
        self.assertAlmostEqual(fc.cash_at_month_end(profile, self.transactions, self.types,
                                                    "2026-10"), 26650, places=2)
        self.assertEqual(fc.cash_at_month_end(profile, self.transactions, self.types,
                                              "2026-08"), 5000)     # the opening date itself
        self.assertIsNone(fc.cash_at_month_end(profile, self.transactions, self.types,
                                               "2026-07"))          # before the opening date


class TestProjection(FixtureTestCase):

    def test_without_loans_the_past_payment_continues(self):
        result = self.forecast()
        rows = result["months"]
        self.assertEqual(len(rows), 12)
        first = rows[0]
        self.assertEqual((first["number"], first["month"]), (1, "2026-12"))
        self.assertAlmostEqual(first["cash_in"], 11010, places=2)
        self.assertAlmostEqual(first["cash_out"], 10500, places=2)
        self.assertAlmostEqual(first["net"], 510, places=2)
        self.assertAlmostEqual(first["ending_cash"], 25040, places=2)
        self.assertEqual(rows[-1]["month"], "2027-11")
        self.assertAlmostEqual(rows[-1]["ending_cash"], 30650, places=2)
        self.assertIsNone(result["cushion_breach"])
        self.assertIsNone(result["zero_cash"])
        self.assertTrue(any("average past loan payment ($500" in line
                            for line in result["assumptions"]))

    def test_loan_payments_stop_when_paid_off(self):
        loan = {"name": "Test loan", "balance": 1000.0, "annual_rate_pct": 0.0,
                "monthly_payment": 500.0, "remaining_months": 2, "is_variable": False}
        result = self.forecast(loans=[loan])
        self.assertEqual([round(row["cash_out"], 2) for row in result["months"][:3]],
                         [10500, 10500, 10000])
        self.assertAlmostEqual(result["months"][2]["ending_cash"], 26560, places=2)
        self.assertIn("Loan payment: Test loan, $500.00 a month for 2 more months.",
                      result["assumptions"])

    def test_revenue_growth(self):
        result = self.forecast(monthly_growth_rate=0.02)
        self.assertAlmostEqual(result["months"][0]["cash_in"], 11230, places=2)   # 11,220 + 10
        self.assertAlmostEqual(result["months"][0]["ending_cash"], 25260, places=2)
        self.assertAlmostEqual(result["months"][1]["ending_cash"], 26214.40, places=2)
        self.assertTrue(any("grows 2.0% a month" in line for line in result["assumptions"]))

    def test_cushion_breach_and_running_out(self):
        result = self.forecast(monthly_growth_rate=-0.5)
        endings = [round(row["ending_cash"], 2) for row in result["months"][:4]]
        self.assertEqual(endings, [19540, 11800, 2685, -7117.5])
        self.assertEqual((result["cushion_breach"]["month"], result["cushion_breach"]["number"]),
                         ("2027-01", 2))
        self.assertEqual((result["zero_cash"]["month"], result["zero_cash"]["number"]),
                         ("2027-03", 4))
        self.assertEqual(fc.cushion_level(result), "critical")        # within 2 months
        self.assertTrue(any("falls 50.0% a month" in line for line in result["assumptions"]))

    def test_already_below_the_cushion(self):
        result = self.forecast(min_cash_cushion_months=3)            # cushion 29,000
        self.assertAlmostEqual(result["cushion"], 29000, places=2)
        self.assertTrue(result["below_cushion_now"])
        self.assertEqual(result["cushion_breach"]["number"], 1)

    def test_levels(self):
        settings = self.settings()
        for runway, level in ((None, "ok"), (2.9, "critical"), (5.0, "warning"), (6.0, "ok")):
            with self.subTest(runway=runway):
                self.assertEqual(fc.runway_level({"runway_months": runway}, settings), level)
        self.assertEqual(fc.cushion_level({"cushion_breach": None}), "ok")
        self.assertEqual(fc.cushion_level({"cushion_breach": {"number": 3}}), "warning")

    def test_assumptions_are_always_listed(self):
        lines = self.forecast()["assumptions"]
        self.assertIn("Averages are based on your last 3 complete months, Sep 2026 to Nov 2026.",
                      lines)
        self.assertTrue(any("0% growth" in line for line in lines))
        self.assertTrue(any("Starts from current cash of $24,530" in line for line in lines))
        self.assertTrue(any("Cash cushion = 2 months" in line for line in lines))
        self.assertTrue(any("Uncategorized" in line for line in lines))


class TestNotEnoughData(FixtureTestCase):

    def test_no_complete_month(self):
        mid_month = [made_up("2026-11-10", 100.0, "Card Sales"),
                     made_up("2026-11-20", -50.0, "Rent")]
        self.assertIsNone(fc.build_forecast(self.profile(), mid_month, self.types,
                                            self.settings()))
        self.assertIsNone(fc.cash_position(self.profile(), mid_month, self.types,
                                           self.settings(), "2026-11"))

    def test_limited_data(self):
        two_months = [t for t in self.transactions if "2026-09-01" <= t["date"] <= "2026-10-31"]
        result = fc.build_forecast(self.profile(), two_months, self.types, self.settings())
        self.assertTrue(result["limited_data"])
        self.assertEqual(result["lookback"], ["2026-09", "2026-10"])
        self.assertFalse(self.forecast()["limited_data"])

    def test_cash_flow_positive(self):
        profitable = [made_up("2026-10-01", 1000.0, "Card Sales"),
                      made_up("2026-10-31", -400.0, "Rent")]
        result = fc.build_forecast(self.profile(), profitable, self.types, self.settings())
        self.assertEqual(result["burn_rate"], 0)
        self.assertIsNone(result["runway_months"])
        self.assertEqual(fc.runway_level(result, self.settings()), "ok")


class TestCashKPIs(FixtureTestCase):

    def test_burn_and_runway_kpis(self):
        position = fc.cash_position(self.profile(), self.transactions, self.types,
                                    self.settings(), "2026-11")
        self.assertAlmostEqual(position["cash"], 24030, places=2)
        self.assertAlmostEqual(position["runway_months"], 24030 / (970 / 3), places=2)
        template = prof.load_template("saas_startup")
        burn, runway, _growth, _cloud = st.kpis(self.transactions, self.types, template,
                                                "2026-11", self.settings(), position)
        self.assertAlmostEqual(burn["value"], 323.33, places=2)
        self.assertEqual(burn["unit"], "$")
        self.assertAlmostEqual(runway["value"], 74.32, places=2)
        self.assertEqual(runway["unit"], "months")
        self.assertIn("$24,030 cash", runway["note"])

    def test_positive_and_unknown_cash(self):
        positive = {"months": ["2026-11"], "cash": 1000.0, "burn_rate": 0.0,
                    "runway_months": None}
        self.assertEqual(st.cash_kpi("monthly_burn", positive)[0], 0)
        value, _unit, note = st.cash_kpi("runway_months", positive)
        self.assertIsNone(value)
        self.assertIn("no runway limit", note)
        unknown = dict(positive, cash=None, burn_rate=100.0)
        self.assertIn("isn't known", st.cash_kpi("runway_months", unknown)[2])


class TestSampleBusinesses(unittest.TestCase):
    """The planted forecast results in sample_data/PLANTED_ISSUES.md."""

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        config = storage.load_config()
        cls.results = {}
        cls.settings = {}
        for slug in prof.SAMPLE_SLUGS:
            folder = prof.load_sample_business(slug, Path(temp.name))
            profile = prof.load_profile(folder)
            types = categorizer.category_types(prof.load_template(profile["template_id"]))
            cls.settings[slug] = prof.effective_settings(profile, config)
            cls.results[slug] = fc.build_forecast(profile, storage.load_transactions(folder),
                                                  types, cls.settings[slug])

    def test_nimbus_runs_low(self):
        result = self.results["nimbus_labs"]
        self.assertAlmostEqual(result["average_net_cash_flow"], -62325.77, places=2)
        self.assertEqual(round(result["runway_months"], 1), 5.0)
        self.assertEqual(fc.runway_level(result, self.settings["nimbus_labs"]), "warning")
        self.assertAlmostEqual(result["cushion"], 180651.48, places=2)
        self.assertEqual((result["cushion_breach"]["month"], result["cushion_breach"]["number"]),
                         ("2027-02", 3))
        self.assertEqual(fc.cushion_level(result), "warning")       # month 3, not within 2
        self.assertEqual(result["zero_cash"]["month"], "2027-05")
        self.assertIn("No loan payments.", result["assumptions"])

    def test_riverbend_is_healthy(self):
        result = self.results["riverbend_coffee"]
        self.assertAlmostEqual(result["average_net_cash_flow"], -2382.12, places=2)
        self.assertEqual(round(result["runway_months"]), 65)
        self.assertEqual(fc.runway_level(result, self.settings["riverbend_coffee"]), "ok")
        self.assertAlmostEqual(result["cushion"], 91072.24, places=2)
        self.assertIsNone(result["cushion_breach"])
        self.assertTrue(any("Espresso equipment loan" in line for line in result["assumptions"]))

    def test_brightpath_is_cash_flow_positive(self):
        result = self.results["brightpath_agency"]
        self.assertAlmostEqual(result["average_net_cash_flow"], 7723.13, places=2)
        self.assertEqual(result["burn_rate"], 0)
        self.assertIsNone(result["runway_months"])
        self.assertAlmostEqual(result["cushion"], 96020.41, places=2)
        self.assertIsNone(result["cushion_breach"])
        self.assertIsNone(result["zero_cash"])


if __name__ == "__main__":
    unittest.main()

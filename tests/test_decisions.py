"""
Tests for cashpilot/decisions.py: building and checking options, evaluating
and ranking them, the funding comparison, and saving decisions.

Most tests use a simple made-up starting point (START below), so the expected
numbers can be worked out by hand:
  cash $50,000; average net cash flow +$1,000 a month; cushion $20,000;
  forecast ending cash $51,000, $52,000, ... $62,000 (months 1-12);
  operating income $3,000 a month; debt payments $500 a month (DSCR 6.0);
  average monthly operating inflow (revenue) $20,000.

  Espresso machine: $12,000 upfront, +$1,500 in, -$300 cost = +$1,200 a month
  for 36 months, $1,000 salvage. Payback 12,000 / 1,200 = 10 months. Cash after
  buying: $38,000, the lowest point (month 1 is 51,000 - 12,000 + 1,200 = 40,200).

  Same machine on an 8%, 24-month loan: payment $542.73, so DSCR =
  (3,000 + 1,200) / (500 + 542.73) = 4.03, and the payment is 2.7% of $20,000.

  Barista hire: salary $4,000 + 20% burden = $4,800; brings in $5,500; starts in
  month 3; $1,000 hiring cost. Flows: 0, 0, then +$700. Payback month 4
  (700 by month 3, 1,400 by month 4).

The Nimbus sample checks TESTING.md scenario 2: a $250,000 loan vs a $250,000
equity raise at a $2,000,000 pre-money valuation.

Run all tests with:   python -m unittest discover tests
"""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from cashpilot import categorizer, storage
from cashpilot import decisions as dl
from cashpilot import finance_math as fm
from cashpilot import profile as prof

SETTINGS = storage.load_config()       # 10% discount rate, 24-month payback, DSCR 1.25, 30%
START = {
    "cash": 50000.0, "average_net_cash_flow": 1000.0, "runway_months": None,
    "cushion": 20000.0, "forecast": [50000.0 + 1000 * month for month in range(1, 13)],
    "lookback": ["2026-09", "2026-10", "2026-11"], "operating_income": 3000.0,
    "debt_service": 500.0, "dscr": 6.0, "operating_inflow": 20000.0,
}
LOAN = {"name": "Equipment loan", "balance": 27746.25, "annual_rate_pct": 7.5,
        "monthly_payment": 1202.28, "remaining_months": 25, "is_variable": False}
MONTHLY_RATE = fm.monthly_discount_rate(10)


def present_value(flow, month):
    """What `flow` received at the end of `month` is worth today at 10% a year."""
    return flow / (1 + MONTHLY_RATE) ** month


def espresso(loan=None):
    return dl.investment_option("Espresso machine", 12000, 1500, 300, 36, 1000, loan)


def barista():
    return dl.hire_option("Barista", 4000, 20, 5500, 3, 24, 1000)


def passed(result):
    """[True / False / None, ...] for a result's criteria."""
    return [row["passed"] for row in result["criteria"]]


class TestBuildingOptions(unittest.TestCase):

    def test_investment(self):
        option = espresso()
        self.assertEqual(option["flows"], [1200] * 36)
        self.assertEqual((option["upfront"], option["salvage"], option["monthly_impact"]),
                         (12000, 1000, 1200))

    def test_hire(self):
        option = barista()
        self.assertEqual(option["flows"][:4], [0, 0, 700, 700])
        self.assertEqual(len(option["flows"]), 24)
        self.assertEqual(option["details"]["loaded_cost"], 4800)
        self.assertEqual(option["upfront"], 1000)

    def test_debt_paydown(self):
        option = dl.paydown_option("Pay down the loan", LOAN, 10000)
        details = option["details"]
        self.assertEqual((details["original_months"], details["new_months"],
                          details["months_saved"]), (25, 16, 9))
        # Interest saved = (old total paid) - (new total paid) - the extra payment.
        original = fm.amortization_schedule(27746.25, 7.5, 1202.28)
        new = fm.amortization_schedule(17746.25, 7.5, 1202.28)
        saved = (sum(r["payment"] for r in original) - sum(r["payment"] for r in new) - 10000)
        self.assertAlmostEqual(details["interest_saved"], saved, places=2)
        self.assertEqual(option["flows"][0], 0)                    # same payment at first
        self.assertAlmostEqual(option["flows"][20], 1202.28, places=2)   # later: no payment
        whole = dl.paydown_option("Pay it all off", LOAN, 27746.25)
        self.assertEqual(whole["details"]["months_saved"], 25)

    def test_invalid_inputs_are_all_listed(self):
        with self.assertRaises(dl.DecisionError) as context:
            dl.investment_option(" ", -5, 100, 0, 0, 0, {"annual_rate_pct": 150, "months": 0})
        problems = context.exception.problems
        for text in ("short name", "Upfront cost must be $0 or more", "Useful life",
                     "interest rate must be from 0% to 100%", "term must be a whole number"):
            self.assertTrue(any(text in problem for problem in problems), text)

    def test_other_invalid_inputs(self):
        cases = [
            (lambda: dl.hire_option("Hire", 0, 20, 0, 1, 12), "Monthly salary must be more"),
            (lambda: dl.hire_option("Hire", 4000, 120, 0, 1, 12), "Burden rate"),
            (lambda: dl.hire_option("Hire", 4000, 20, 0, 13, 12), "Start month must be"),
            (lambda: dl.paydown_option("Pay", LOAN, 0), "Extra payment must be more"),
            (lambda: dl.paydown_option("Pay", LOAN, 30000), "can't be more than the loan"),
            (lambda: dl.compare_options([], START, SETTINGS), "Compare from 1 to 4"),
            (lambda: dl.compare_options([espresso()] * 5, START, SETTINGS), "Compare from 1 to 4"),
        ]
        for build, text in cases:
            with self.subTest(expected=text):
                with self.assertRaises(dl.DecisionError) as context:
                    build()
                self.assertIn(text, str(context.exception))


class TestEvaluatingOptions(unittest.TestCase):

    def test_investment_paid_from_cash(self):
        result = dl.evaluate_option(espresso(), START, SETTINGS)
        expected_npv = (-12000 + sum(present_value(1200, m) for m in range(1, 37))
                        + present_value(1000, 36))
        self.assertAlmostEqual(result["npv"], expected_npv, places=2)
        self.assertEqual(result["payback_months"], 10)
        self.assertAlmostEqual(fm.npv_at_monthly_rate(12000, [1200] * 36,
                                                      (1 + result["irr"]) ** (1 / 12) - 1,
                                                      1000), 0, places=2)
        self.assertEqual((result["cash_after"], result["lowest_cash"]), (38000, 38000))
        self.assertIsNone(result["runway_months"])                 # still cash-flow positive
        self.assertEqual(passed(result), [True, True, True, None])  # DSCR: paid from cash
        self.assertTrue(result["meets_all"])

    def test_investment_paid_with_a_loan(self):
        result = dl.evaluate_option(espresso({"annual_rate_pct": 8, "months": 24}), START,
                                    SETTINGS)
        cash_result = dl.evaluate_option(espresso(), START, SETTINGS)
        self.assertAlmostEqual(result["npv"], cash_result["npv"])  # NPV judges the machine itself
        self.assertAlmostEqual(result["loan_payment"], 542.73, places=2)
        self.assertEqual((result["upfront_cash"], result["cash_after"]), (0, 50000))
        self.assertAlmostEqual(result["dscr_after"], 4200 / 1042.73, places=4)
        self.assertEqual(passed(result), [True, True, True, True, True])
        self.assertIn("2.7% of $20,000", result["criteria"][4]["detail"])

    def test_hire(self):
        result = dl.evaluate_option(barista(), START, SETTINGS)
        expected_npv = -1000 + sum(present_value(700, m) for m in range(3, 25))
        self.assertAlmostEqual(result["npv"], expected_npv, places=2)
        self.assertEqual(result["payback_months"], 4)

    def test_hire_that_only_costs_money_fails_every_criterion(self):
        option = dl.hire_option("Assistant", 4000, 20, 0, 1, 12)
        result = dl.evaluate_option(option, START, SETTINGS)
        self.assertLess(result["npv"], 0)
        self.assertIsNone(result["payback_months"])
        self.assertIsNone(result["irr"])
        # Cash falls 50,000 + 1,000m - 4,800m, to $4,400 by month 12 (cushion $20,000).
        self.assertAlmostEqual(result["lowest_cash"], 4400, places=2)
        self.assertAlmostEqual(result["runway_months"], 50000 / 3800, places=2)
        self.assertEqual(passed(result), [False, False, False, None])
        self.assertFalse(result["meets_all"])

    def test_debt_paydown_earns_the_loans_interest_rate(self):
        result = dl.evaluate_option(dl.paydown_option("Pay down", LOAN, 10000), START, SETTINGS)
        # Paying off a 7.5% loan "earns" 7.5% a year, compounded monthly: 7.76%.
        self.assertAlmostEqual(result["irr"], (1 + 0.075 / 12) ** 12 - 1, places=4)
        self.assertLess(result["npv"], 0)      # 7.76% is less than the 10% discount rate

    def test_ranked_by_npv_with_a_clear_label(self):
        options = [dl.hire_option("Assistant", 4000, 20, 0, 1, 12), espresso(), barista()]
        ranked = dl.compare_options(options, START, SETTINGS)
        self.assertEqual([r["name"] for r in ranked], ["Espresso machine", "Barista", "Assistant"])
        self.assertIn("not advice", dl.RANKING_NOTE)

    def test_assumptions_are_listed(self):
        lines = dl.capital_assumptions(START, SETTINGS,
                                       [espresso({"annual_rate_pct": 8, "months": 24}),
                                        barista(), dl.paydown_option("Pay", LOAN, 100)])
        text = " ".join(lines)
        for expected in ("10% yearly discount rate", "no growth or inflation", "burden rate",
                         "Debt paydown is one extra payment now", "borrows its whole upfront"):
            self.assertIn(expected, text)


class TestFunding(unittest.TestCase):

    def test_affordable_loan(self):
        result = dl.loan_funding(12000, 6, 12, START, SETTINGS)
        payment = fm.loan_payment(12000, 6, 12)
        self.assertAlmostEqual(result["monthly_cost"], payment)
        self.assertAlmostEqual(result["total_interest"], payment * 12 - 12000)
        self.assertAlmostEqual(result["dscr_after"], 3000 / (500 + payment))
        self.assertEqual(result["cash_after"], 62000)
        self.assertTrue(result["meets_all"])
        self.assertIn("keeps 100% ownership", result["summary"])
        self.assertIn("Meets your affordability criteria.", result["summary"])

    def test_loan_too_big_to_afford(self):
        result = dl.loan_funding(200000, 6, 12, START, SETTINGS)
        self.assertFalse(result["meets_all"])
        self.assertEqual([row["passed"] for row in result["checks"]], [False, False])
        self.assertIn("Does not meet your criteria because: DSCR would be 0.17 (your minimum "
                      "is 1.25); the payment of $17,213 would be 86.1%", result["summary"])

    def test_line_of_credit_and_equity(self):
        line = dl.credit_line_funding(12000, 12, START, SETTINGS)
        self.assertEqual(line["monthly_cost"], 120)
        self.assertAlmostEqual(line["dscr_after"], 3000 / 620)
        equity = dl.equity_funding(250000, 2000000, START)
        self.assertAlmostEqual(equity["ownership_sold_pct"], 11.11, places=2)
        self.assertEqual((equity["post_money"], equity["monthly_cost"]), (2250000, 0))
        self.assertIsNone(equity["meets_all"])                    # no debt to check
        self.assertIn("permanently give up 11.1% of the company", equity["summary"])

    def test_no_revenue_to_pay_from(self):
        no_revenue = dict(START, operating_inflow=0.0)
        result = dl.loan_funding(12000, 6, 12, no_revenue, SETTINGS)
        self.assertIn("no operating inflow", result["checks"][1]["detail"])
        self.assertFalse(result["meets_all"])

    def test_compare_funding_lists_every_problem(self):
        results = dl.compare_funding(12000, START, SETTINGS, {"annual_rate_pct": 6, "months": 12},
                                     12, 100000)
        self.assertEqual([r["name"] for r in results], ["Bank loan", "Line of credit", "Equity"])
        with self.assertRaises(dl.DecisionError) as context:
            dl.compare_funding(12000, START, SETTINGS, {"annual_rate_pct": 150, "months": 0},
                               None, 0)
        self.assertEqual(len(context.exception.problems), 3)   # rate, term, valuation
        with self.assertRaises(dl.DecisionError):
            dl.compare_funding(12000, START, SETTINGS)          # nothing chosen


class TestSampleBusinesses(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.starts = {}
        cls.settings = {}
        for slug in ("nimbus_labs", "riverbend_coffee"):
            folder = prof.load_sample_business(slug, Path(temp.name))
            profile = prof.load_profile(folder)
            types = categorizer.category_types(prof.load_template(profile["template_id"]))
            cls.settings[slug] = prof.effective_settings(profile, storage.load_config())
            cls.starts[slug] = dl.starting_point(profile, storage.load_transactions(folder),
                                                 types, cls.settings[slug])

    def test_nimbus_loan_vs_equity(self):
        """TESTING.md scenario 2: $250,000 loan vs equity at a $2M pre-money valuation."""
        start = self.starts["nimbus_labs"]
        loan, equity = dl.compare_funding(250000, start, self.settings["nimbus_labs"],
                                          {"annual_rate_pct": 9, "months": 60}, None, 2000000)
        self.assertAlmostEqual(loan["monthly_cost"], 5189.59, places=2)
        self.assertLess(loan["dscr_after"], 0)              # it loses money every month
        self.assertFalse(loan["meets_all"])
        self.assertIn("Does not meet your criteria because: DSCR would be", loan["summary"])
        self.assertEqual(round(equity["ownership_sold_pct"], 1), 11.1)
        self.assertEqual(round(loan["runway_months"], 1), 8.4)    # 564,201 / 67,515
        self.assertEqual(round(equity["runway_months"], 1), 9.1)  # 564,201 / 62,326

    def test_riverbend_starting_point(self):
        start = self.starts["riverbend_coffee"]
        self.assertAlmostEqual(start["cash"], 154838.12, places=2)
        self.assertEqual(round(start["dscr"], 1), 4.2)
        self.assertAlmostEqual(start["debt_service"], 1202.28, places=2)
        self.assertEqual(len(start["forecast"]), 12)

    def test_no_complete_month(self):
        mid_month = [{"date": "2026-11-10", "description": "SALE", "amount": 10.0,
                      "counterparty": "", "account": "", "category": "Card Sales"}]
        profile = {"opening_cash": 0.0, "opening_cash_date": "2026-11-01", "loans": []}
        types = categorizer.category_types(prof.load_template("coffee_shop"))
        self.assertIsNone(dl.starting_point(profile, mid_month, types, SETTINGS))


class TestSavingDecisions(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_save_and_load(self):
        self.assertEqual(dl.load_decisions(self.folder), [])
        options = [espresso(), dl.hire_option("Assistant", 4000, 20, 0, 1, 12)]
        results = dl.compare_options(options, START, SETTINGS)
        capital = dl.capital_record(results, dl.capital_assumptions(START, SETTINGS, options))
        dl.save_decision(self.folder, capital, today=date(2026, 12, 3))
        funding_results = dl.compare_funding(250000, START, SETTINGS,
                                             {"annual_rate_pct": 9, "months": 60}, None, 2000000)
        funding = dl.funding_record(250000, funding_results,
                                    dl.funding_assumptions(START, SETTINGS))
        dl.save_decision(self.folder, funding, today=date(2026, 12, 3))

        saved = dl.load_decisions(self.folder)
        self.assertEqual([record["type"] for record in saved], ["capital", "funding"])
        self.assertEqual(saved[0]["title"], "Compared: Espresso machine, Assistant")
        self.assertIsNone(saved[0]["options"][1]["irr_pct"])        # N/A survives saving
        self.assertEqual(saved[1]["title"], "Funding $250,000: bank loan vs equity")
        self.assertEqual(saved[1]["proposed_loan"]["months"], 60)
        self.assertAlmostEqual(saved[1]["proposed_loan"]["monthly_payment"], 5189.59, places=2)
        self.assertEqual(saved[1]["saved_on"], "2026-12-03")
        log = storage.read_audit_log(self.folder)
        self.assertEqual([entry["action"] for entry in log], ["decision_saved"] * 2)
        self.assertEqual(log[1]["details"], "Funding $250,000: bank loan vs equity")

    def test_damaged_file(self):
        for content in ({"decisions": "oops"}, {"decisions": [{"title": "x", "type": "other"}]}):
            with self.subTest(content=content):
                storage.write_json(self.folder / "decisions.json", content)
                with self.assertRaises(storage.StorageError):
                    dl.load_decisions(self.folder)


if __name__ == "__main__":
    unittest.main()

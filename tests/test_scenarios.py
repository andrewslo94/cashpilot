"""
Tests for cashpilot/scenarios.py: the preset and custom stress tests.

Most tests use a simple made-up baseline (BASE below), so every expected
number can be worked out by hand:
  cash $50,000; cushion $20,000; forecast ending cash $51,000, $52,000, ...
  $62,000 for Dec 2026 - Nov 2027 (+$1,000 a month)
  average revenue $20,000; operating income $2,000; loan payments $500
  (DSCR 4.0); net cash income $1,500; net cash flow +$1,000 a month
  average costs: Rent $3,000, Payroll $8,000; largest customer Acme, $5,000 a month

  Revenue -20%: -$4,000 a month -> net cash flow -$3,000, runway 50,000 / 3,000 =
    16.7 months; cash 50,000 - 3,000m drops below $20,000 in month 11 (Oct 2027);
    DSCR (2,000 - 4,000) / 500 = -4.0.
  Acme leaves: -$5,000 a month -> net cash flow -$4,000, runway 12.5 months;
    below the cushion in month 8 (Jul 2027).
  Rent +10%: -$300 -> still +$700 a month; DSCR (2,000 - 300) / 500 = 3.4.
  Payroll +15%: -$1,200 -> -$200 a month, runway 250 months; DSCR 1.6.
  $35,000 emergency: cash $15,000 now; ending cash 15,000 + 1,000m is below the
    $20,000 cushion from month 1.

The sample tests check Brightpath's planted "largest customer leaves" result
(sample_data/PLANTED_ISSUES.md) and that Nimbus explains why it's unavailable.

Run all tests with:   python -m unittest discover tests
"""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from cashpilot import categorizer, storage
from cashpilot import finance_math as fm
from cashpilot import profile as prof
from cashpilot import scenarios as sc
from cashpilot import statements as st

TYPES = categorizer.category_types(prof.load_template("coffee_shop"))
MONTHS = st.month_range("2026-12", "2027-11")
ROWS = [{"number": number, "month": month, "ending_cash": 50000.0 + 1000 * number}
        for number, month in enumerate(MONTHS, start=1)]


def make_base(**changes):
    """The made-up baseline described at the top of this file."""
    base = {
        "forecast": {"months": ROWS}, "lookback": ["2026-09", "2026-10", "2026-11"],
        "cash": 50000.0, "cushion": 20000.0, "revenue": 20000.0, "net_cash_income": 1500.0,
        "net_cash_flow": 1000.0, "operating_income": 2000.0, "debt_service": 500.0,
        "dscr": 4.0, "costs": {"Rent": 3000.0, "Payroll": 8000.0}, "types": TYPES,
        "customer": {"name": "Acme", "monthly_revenue": 5000.0}, "loans": [], "growth": 0.0,
    }
    base.update(changes)
    return base


def run(key, base=None, **options):
    base = base or make_base()
    return sc.run_scenario(base, sc.preset(key, base, **options))


class TestPresets(unittest.TestCase):

    def test_baseline_numbers_are_kept(self):
        before = run("revenue_20")["baseline"]
        self.assertEqual((before["net_cash_flow"], before["dscr"]), (1000, 4.0))
        self.assertIsNone(before["runway_months"])             # cash-flow positive
        self.assertIsNone(before["cushion_breach"])

    def test_revenue_down_20_percent(self):
        result = run("revenue_20")
        after = result["scenario"]
        self.assertEqual(result["monthly_change"], -4000)
        self.assertEqual((after["net_cash_flow"], after["net_cash_income"]), (-3000, -2500))
        self.assertAlmostEqual(after["runway_months"], 16.67, places=2)
        self.assertEqual(after["cushion_breach"], {"month": "2027-10", "number": 11})
        self.assertIsNone(after["zero_cash"])
        self.assertEqual(after["dscr"], -4.0)
        self.assertIn("Revenue -20%: -$4,000 a month vs your average of $20,000.",
                      result["changes"])
        self.assertIn("Runway would go from no limit to about 16.7 months", result["summary"])

    def test_largest_customer_leaves(self):
        result = run("top_customer")
        self.assertEqual(result["name"], "Largest customer leaves (Acme)")
        self.assertEqual(result["scenario"]["net_cash_flow"], -4000)
        self.assertEqual(result["scenario"]["runway_months"], 12.5)
        self.assertEqual(result["scenario"]["cushion_breach"]["month"], "2027-07")

    def test_largest_customer_needs_customer_names(self):
        with self.assertRaises(sc.ScenarioError) as context:
            sc.preset("top_customer", make_base(customer=None))
        self.assertIn("isn't available", str(context.exception))
        self.assertIn("customer names", str(context.exception))

    def test_rent_and_payroll(self):
        rent = run("rent_10")["scenario"]
        self.assertEqual(rent["net_cash_flow"], 700)
        self.assertIsNone(rent["runway_months"])
        self.assertAlmostEqual(rent["dscr"], 3.4)
        payroll = run("payroll_15")["scenario"]
        self.assertEqual(payroll["net_cash_flow"], -200)
        self.assertEqual(payroll["runway_months"], 250)
        self.assertAlmostEqual(payroll["dscr"], 1.6)

    def test_rent_categories_in_every_template(self):
        expected = {"coffee_shop": ["Rent"], "general_small_business": ["Rent"],
                    "saas_startup": ["Office & Coworking"], "service_agency": ["Office Lease"]}
        for template_id, rent in expected.items():
            with self.subTest(template=template_id):
                types = categorizer.category_types(prof.load_template(template_id))
                self.assertEqual(sc.rent_categories(types), rent)
        with self.assertRaises(sc.ScenarioError):
            sc.preset("rent_10", make_base(types={"Payroll": "payroll"}))

    def test_one_time_emergency(self):
        result = run("emergency", emergency_amount=35000)
        after = result["scenario"]
        self.assertEqual(after["cash"], 15000)
        self.assertEqual(result["monthly_change"], 0)
        self.assertEqual(after["cushion_breach"]["number"], 1)
        self.assertIn("cash would drop from $50,000 to $15,000 right away", result["summary"])
        with self.assertRaises(sc.ScenarioError):
            sc.preset("emergency", make_base(), emergency_amount=0)

    def test_revenue_change_follows_the_growth_rate(self):
        result = run("revenue_20", make_base(growth=0.1))
        after = result["scenario"]
        # Month 1 loses 4,000 x 1.1 = 4,400 (51,000 -> 46,600); month 2 another
        # 4,000 x 1.21 = 4,840 (52,000 - 9,240 = 42,760). The loss keeps growing.
        self.assertEqual([round(x, 2) for x in after["endings"][:2]], [46600, 42760])
        self.assertEqual(after["cushion_breach"]["month"], "2027-06")     # month 7
        self.assertEqual(after["zero_cash"]["month"], "2027-08")          # month 9


class TestInterestRates(unittest.TestCase):

    def variable_loan(self, months=12):
        return {"name": "Equipment line", "balance": 12000.0, "annual_rate_pct": 6.0,
                "monthly_payment": round(fm.loan_payment(12000, 6, months), 2),
                "remaining_months": months, "is_variable": True}

    def test_variable_loan_is_repriced(self):
        loan = self.variable_loan()
        result = run("rates_2", make_base(loans=[loan]))
        extra = fm.loan_payment(12000, 8, 12) - loan["monthly_payment"]
        self.assertAlmostEqual(result["monthly_change"], -extra, places=6)
        self.assertAlmostEqual(result["scenario"]["dscr"], 2000 / (500 + extra), places=6)
        self.assertTrue(any("6% -> 8%" in line for line in result["changes"]))

    def test_extra_payment_stops_when_the_loan_ends(self):
        loan = self.variable_loan(months=3)
        result = run("rates_2", make_base(loans=[loan]))
        extra = fm.loan_payment(12000, 8, 3) - loan["monthly_payment"]
        # After month 3 there's nothing more to pay, so the gap stays at 3 x extra.
        self.assertAlmostEqual(result["scenario"]["ending_cash"], 62000 - 3 * extra, places=6)

    def test_fixed_rate_loans_and_no_loans(self):
        fixed = dict(self.variable_loan(), is_variable=False)
        result = run("rates_2", make_base(loans=[fixed]))
        self.assertEqual(result["summary"], "Interest rates +2 points: no change to your numbers.")
        self.assertIn("Your loans have fixed rates", result["notes"][0])
        self.assertIn("wouldn't change anything", result["notes"][0])
        no_loans = run("rates_2", make_base(loans=[]))
        self.assertIn("You have no loans", no_loans["notes"][0])
        proposed = {"amount": 250000.0, "annual_rate_pct": 9.0, "months": 60,
                    "monthly_payment": fm.loan_payment(250000, 9, 60)}
        base = make_base(loans=[fixed])
        with_proposed = sc.run_scenario(base, sc.preset("rates_2", base), proposed_loan=proposed)
        self.assertIn("at 11% instead of $5,190 at 9%", with_proposed["notes"][0])
        self.assertIn("fixed rates, so their payments don't change", with_proposed["notes"][1])


class TestCustom(unittest.TestCase):

    def test_combined_changes(self):
        base = make_base()
        adjustments = sc.custom("Bad quarter", base, revenue_pct=-10, category_pct={"Rent": 50},
                                one_time_cost=5000, monthly_cost=700)
        result = sc.run_scenario(base, adjustments)
        after = result["scenario"]
        self.assertEqual(result["monthly_change"], -4200)    # -2,000 - 1,500 - 700
        self.assertEqual((after["cash"], after["net_cash_flow"]), (45000, -3200))
        self.assertAlmostEqual(after["runway_months"], 45000 / 3200)
        self.assertEqual(after["cushion_breach"]["number"], 8)
        self.assertEqual(len(result["changes"]), 4)

    def test_invalid_custom_scenario_lists_every_problem(self):
        with self.assertRaises(sc.ScenarioError) as context:
            sc.custom(" ", make_base(), revenue_pct=-150, category_pct={"Transfers": 10},
                      one_time_cost=-1, monthly_cost=-1)
        self.assertEqual(len(context.exception.problems), 5)


class TestSampleBusinesses(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.bases = {}
        for slug in prof.SAMPLE_SLUGS:
            folder = prof.load_sample_business(slug, Path(temp.name))
            profile = prof.load_profile(folder)
            types = categorizer.category_types(prof.load_template(profile["template_id"]))
            settings = prof.effective_settings(profile, storage.load_config())
            cls.bases[slug] = sc.baseline(profile, storage.load_transactions(folder), types,
                                          settings)

    def test_brightpath_loses_lumen(self):
        """PLANTED_ISSUES.md: about -$19,300 a month and about 9 months of runway."""
        result = run("top_customer", self.bases["brightpath_agency"])
        self.assertIn("Lumen Health Partners", result["name"])
        self.assertAlmostEqual(result["monthly_change"], -27000, places=2)
        self.assertAlmostEqual(result["scenario"]["net_cash_flow"], -19276.87, places=2)
        self.assertEqual(round(result["scenario"]["runway_months"], 1), 8.9)
        self.assertEqual(result["scenario"]["cushion_breach"]["month"], "2027-03")
        self.assertEqual(result["scenario"]["zero_cash"]["month"], "2027-08")
        self.assertIsNone(result["baseline"]["runway_months"])

    def test_nimbus_largest_customer_is_unavailable(self):
        with self.assertRaises(sc.ScenarioError) as context:
            sc.preset("top_customer", self.bases["nimbus_labs"])
        self.assertIn("customer names", str(context.exception))

    def test_riverbend_baseline_matches_the_forecast(self):
        base = self.bases["riverbend_coffee"]
        result = run("rates_2", base)            # its espresso loan has a fixed rate
        self.assertEqual(round(result["baseline"]["runway_months"]), 65)
        self.assertEqual(round(result["baseline"]["dscr"], 1), 4.2)
        self.assertIn("Your loans have fixed rates", result["notes"][0])

    def test_every_preset_runs_for_every_sample(self):
        for slug, base in self.bases.items():
            for key in sc.PRESETS:
                with self.subTest(sample=slug, scenario=key):
                    try:
                        result = run(key, base, **({"emergency_amount": 10000}
                                                   if key == "emergency" else {}))
                    except sc.ScenarioError:
                        self.assertEqual((slug, key), ("nimbus_labs", "top_customer"))
                        continue
                    self.assertTrue(result["summary"])


class TestSavingScenarios(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_save_and_load(self):
        self.assertEqual(sc.load_scenarios(self.folder), [])
        result = run("revenue_20")
        record = sc.scenario_record(result, sc.scenario_assumptions(make_base(), {}))
        sc.save_scenario(self.folder, record, today=date(2026, 12, 3))
        saved = sc.load_scenarios(self.folder)
        self.assertEqual(len(saved), 1)
        self.assertEqual((saved[0]["name"], saved[0]["saved_on"]), ("Revenue -20%", "2026-12-03"))
        self.assertEqual(saved[0]["scenario"]["cushion_breach"]["month"], "2027-10")
        log = storage.read_audit_log(self.folder)
        self.assertEqual(log[-1]["action"], "scenario_saved")
        self.assertTrue(log[-1]["details"].startswith("Revenue -20%: average net cash flow"))

    def test_damaged_file(self):
        storage.write_json(self.folder / "scenarios.json", {"scenarios": [{"name": 5}]})
        with self.assertRaises(storage.StorageError):
            sc.load_scenarios(self.folder)

    def test_assumptions(self):
        lines = " ".join(sc.scenario_assumptions(make_base(), {}))
        for text in ("Sep 2026 to Nov 2026", "cushion stays at $20,000", "paid right away",
                     "variable-rate loans"):
            self.assertIn(text, lines)


if __name__ == "__main__":
    unittest.main()

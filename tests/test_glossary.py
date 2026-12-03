"""
Tests for cashpilot/glossary.py: the plain-English "What's this?"
explanations.

Run all tests with:   python -m unittest discover tests
"""

import unittest

from cashpilot import glossary, storage

CONFIG = storage.load_config()
MAX_LENGTH = 400        # about three short sentences: enough to explain, short enough to read


class TestEntries(unittest.TestCase):

    def test_every_entry_is_short_and_complete(self):
        self.assertGreaterEqual(len(glossary.TERMS), 30)
        for key, item in glossary.TERMS.items():
            with self.subTest(key=key):
                self.assertEqual(set(item), {"term", "meaning"})
                self.assertEqual(key, glossary.key_for(key))     # keys are already lowercase
                self.assertTrue(item["term"].strip())
                self.assertTrue(item["meaning"].endswith("."))
                self.assertLessEqual(len(item["meaning"]), MAX_LENGTH)

    def test_default_numbers_match_config(self):
        """If config.json changes, these explanations must change too."""
        expected = {
            "burn_rate": f"last {CONFIG['forecast_lookback_months']} complete months",
            "runway": (f"under {CONFIG['runway_warning_months']} months and marks under "
                       f"{CONFIG['runway_critical_months']} months"),
            "cash_cushion": f"{CONFIG['min_cash_cushion_months']} months of your running costs",
            "forecast": f"next {CONFIG['forecast_horizon_months']} months",
            "variance": (f"more than {CONFIG['budget_overrun_pct']}% above its budget, and "
                         f"revenue is marked Under target when it's more than "
                         f"{CONFIG['revenue_shortfall_pct']}% below"),
            "spending_spike": (f"more than {CONFIG['spike_pct']}% above that average and up by "
                               f"more than ${CONFIG['spike_min_dollars']:,}"),
            "duplicate_payment": f"within {CONFIG['duplicate_window_days']} days",
            "large_payment": f"${CONFIG['large_payment_threshold']:,} or more",
            "customer_concentration": (
                f"above {CONFIG['customer_concentration_warning_pct']}% and marks above "
                f"{CONFIG['customer_concentration_critical_pct']}% as critical"),
            "vendor_concentration": f"Above {CONFIG['vendor_concentration_pct']}%",
            "dscr": f"warns below {CONFIG['min_dscr']:g}",
            "discount_rate": f"{CONFIG['default_discount_rate']}% a year by default",
            "payback": f"within {CONFIG['max_payback_months']} months",
            "payroll_burden": f"{CONFIG['payroll_burden_pct']}% by default",
        }
        for key, text in expected.items():
            with self.subTest(key=key):
                self.assertIn(text, glossary.explain(key))

    def test_post_money_example_is_right(self):
        # 250,000 / (2,000,000 + 250,000) = 11.1%
        self.assertEqual(f"{250_000 / 2_250_000 * 100:.1f}%", "11.1%")
        self.assertIn("= 11.1%", glossary.explain("post_money"))


class TestLookup(unittest.TestCase):

    def test_names_are_flexible(self):
        meaning = glossary.TERMS["cash_cushion"]["meaning"]
        for name in ("cash_cushion", "Cash cushion", "  CASH-CUSHION "):
            self.assertEqual(glossary.explain(name), meaning)
        self.assertEqual(glossary.entry("DSCR")["term"], "Debt service coverage ratio (DSCR)")

    def test_unknown_term(self):
        with self.assertRaises(KeyError):
            glossary.explain("synergy")

    def test_all_terms_sorted_by_name(self):
        names = [item["term"] for item in glossary.all_terms()]
        self.assertEqual(len(names), len(glossary.TERMS))
        self.assertEqual(names, sorted(names, key=str.lower))


if __name__ == "__main__":
    unittest.main()

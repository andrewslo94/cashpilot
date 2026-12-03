"""
Tests for cashpilot/charts.py: each chart comes back as a PNG image written as
text (a data URI), and a chart with nothing to show comes back as None.

The charts use the hand-made fixture tests/fixtures/small_cafe/transactions.csv.

Run all tests with:   python -m unittest discover tests
"""

import base64
import unittest
from pathlib import Path

from cashpilot import categorizer, charts, storage
from cashpilot import forecast as fc
from cashpilot import profile as prof
from cashpilot import statements as st

FIXTURE_FOLDER = Path(__file__).resolve().parent / "fixtures" / "small_cafe"
PNG_START = b"\x89PNG\r\n\x1a\n"        # the first 8 bytes of every PNG file
DATA_URI_START = "data:image/png;base64,"


class ChartTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.transactions = storage.load_transactions(FIXTURE_FOLDER)
        cls.types = categorizer.category_types(prof.load_template("coffee_shop"))
        cls.settings = storage.load_config()
        cls.profile = {"opening_cash": 5000.0, "opening_cash_date": "2026-08-31", "loans": []}

    def assert_png(self, uri):
        """The data URI holds a real PNG image."""
        self.assertTrue(uri.startswith(DATA_URI_START))
        image = base64.b64decode(uri[len(DATA_URI_START):])
        self.assertTrue(image.startswith(PNG_START))
        self.assertGreater(len(image), 5000)            # a real picture, not an empty file


class TestDollarLabels(unittest.TestCase):

    def test_dollars(self):
        examples = {500: "$500", 1500: "$1.5K", 10000: "$10K", 25000: "$25K",
                    2000000: "$2M", 1250000: "$1.2M", -3000: "-$3K", 0: "$0"}
        for value, label in examples.items():
            with self.subTest(value=value):
                self.assertEqual(charts.dollars(value), label)


class TestCharts(ChartTestCase):

    def test_revenue_vs_expenses(self):
        rows = st.trend(self.transactions, self.types, ["2026-09", "2026-10", "2026-11"])
        self.assert_png(charts.revenue_vs_expenses_chart(rows))
        self.assertIsNone(charts.revenue_vs_expenses_chart([]))

    def test_cash_forecast(self):
        result = fc.build_forecast(self.profile, self.transactions, self.types, self.settings)
        self.assert_png(charts.cash_forecast_chart(result))
        # Cash going below $0 adds a $0 line; it still draws fine.
        falling = fc.build_forecast(self.profile, self.transactions, self.types,
                                    dict(self.settings, monthly_growth_rate=-0.5))
        self.assert_png(charts.cash_forecast_chart(falling))
        self.assertIsNone(charts.cash_forecast_chart(None))

    def test_expense_breakdown(self):
        november = st.monthly_pl(self.transactions, self.types, "2026-11")
        self.assert_png(charts.expense_breakdown_chart(november))
        empty_month = st.monthly_pl(self.transactions, self.types, "2026-07")
        self.assertIsNone(charts.expense_breakdown_chart(empty_month))

    def test_budget_vs_actual(self):
        budget = {"Card Sales": 10000, "Ingredients & Supplies": 4000, "Rent": 1500}
        rows = st.budget_vs_actual(self.transactions, self.types, budget, "2026-11",
                                   self.settings)
        self.assert_png(charts.budget_vs_actual_chart(rows, "2026-11"))
        unbudgeted = [row for row in rows if row["budget"] is None]
        self.assertIsNone(charts.budget_vs_actual_chart(unbudgeted, "2026-11"))


if __name__ == "__main__":
    unittest.main()

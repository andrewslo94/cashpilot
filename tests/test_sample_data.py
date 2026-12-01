"""
Tests for the simulated sample data made by scripts/generate_sample_data.py.

They check three things:
  1. The generator is reproducible, and the files committed in sample_data/
     are up to date.
  2. The CSV files are clean, and every row lands in the category the
     generator intended when the template's keyword rules are applied.
  3. Every planted issue in sample_data/PLANTED_ISSUES.md is really in the
     data, and the healthy parts of each business stay healthy.

The checks in part 3 use simplified versions of the spec's formulas, written
here only to check the data. The real versions are built and tested in
Steps 6-8.

Run all tests with:   python -m unittest discover tests
"""

import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = PROJECT_ROOT / "sample_data"

# Let this file import the generator script and the template test helpers.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_sample_data as generator  # noqa: E402
from test_templates import keyword_matches, load_template  # noqa: E402

SLUGS = ["riverbend_coffee", "nimbus_labs", "brightpath_agency"]
LATEST = "2026-11"                                # latest complete month in the data
LOOKBACK = ["2026-09", "2026-10", "2026-11"]      # last 3 complete months
BEFORE_LATEST = ["2026-08", "2026-09", "2026-10"]  # 3 months before the latest
EXPENSE_TYPES = ("cogs", "operating_expense", "payroll", "tax")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def first_matching_category(description, rules):
    """Apply keyword rules in order; the first match wins. No match = Uncategorized."""
    for rule in rules:
        if keyword_matches(rule["keyword"], description):
            return rule["category"]
    return "Uncategorized"


def spent(month, category):
    """Money spent in a category in one month, as a positive number."""
    return -month["by_category"].get(category, 0.0)


def gross_margin_pct(month):
    """(Revenue - COGS) / Revenue x 100 for one month."""
    revenue = month["by_type"].get("revenue", 0.0)
    cogs = -month["by_type"].get("cogs", 0.0)
    return (revenue - cogs) / revenue * 100


def operating_income(month):
    """Revenue minus COGS, operating expenses, payroll, and tax for one month."""
    return sum(month["by_type"].get(t, 0.0) for t in ("revenue",) + EXPENSE_TYPES)


def find_duplicate_payments(txns, window_days=3):
    """Pairs of outflows with the same description and amount, within window_days."""
    outflows = sorted((t for t in txns if t["amount"] < 0), key=lambda t: t["date"])
    pairs = []
    for index, first in enumerate(outflows):
        for second in outflows[index + 1:]:
            if (second["date"] - first["date"]).days > window_days:
                break
            if (second["description"], second["amount"]) == (first["description"], first["amount"]):
                pairs.append((first["description"], first["amount"], first["date"], second["date"]))
    return pairs


class SampleDataTestCase(unittest.TestCase):
    """Loads the answer key and the generated businesses once per test class."""

    @classmethod
    def setUpClass(cls):
        with open(SAMPLE_DIR / "expected_totals.json", encoding="utf-8") as file:
            cls.answer_key = json.load(file)
        cls.businesses = {b["profile"]["slug"]: b for b in generator.build_all_businesses()}

    def months(self, slug):
        return self.answer_key[slug]["months"]

    def category_types(self, slug):
        template = load_template(self.businesses[slug]["profile"]["template_id"])
        return {c["name"]: c["type"] for c in template["categories"]}

    def over_budget(self, slug):
        """Expense categories more than 10% over budget in the latest month."""
        latest = self.months(slug)[LATEST]
        types = self.category_types(slug)
        over = set()
        for category, budget in self.businesses[slug]["budget"]["monthly_budget"].items():
            if types[category] != "revenue" and budget > 0:
                if (spent(latest, category) - budget) / budget * 100 > 10:
                    over.add(category)
        return over

    def spikes(self, slug):
        """Expense categories over 125% of their prior 3-month average and up more than $250."""
        months = self.months(slug)
        found = set()
        for category, category_type in self.category_types(slug).items():
            if category_type in EXPENSE_TYPES:
                latest = spent(months[LATEST], category)
                average = sum(spent(months[k], category) for k in BEFORE_LATEST) / 3
                if latest > 1.25 * average and latest - average > 250:
                    found.add(category)
        return found

    def top_customer_share(self, slug):
        """(name, % of lookback revenue) for the largest named customer, or (None, 0.0)."""
        months = self.months(slug)
        total = sum(months[k]["by_type"].get("revenue", 0.0) for k in LOOKBACK)
        by_customer = {}
        for key in LOOKBACK:
            for name, amount in months[key]["revenue_by_counterparty"].items():
                if name != "(none)":
                    by_customer[name] = by_customer.get(name, 0.0) + amount
        if not by_customer:
            return None, 0.0
        top = max(by_customer, key=by_customer.get)
        return top, by_customer[top] / total * 100

    def top_vendor_share(self, slug):
        """% of lookback COGS paid to the largest single vendor."""
        types = self.category_types(slug)
        by_vendor = {}
        for txn in self.businesses[slug]["transactions"]:
            if types[txn["category"]] == "cogs" and txn["date"].strftime("%Y-%m") in LOOKBACK:
                by_vendor[txn["counterparty"]] = by_vendor.get(txn["counterparty"], 0.0) - txn["amount"]
        return max(by_vendor.values()) / sum(by_vendor.values()) * 100

    def runway_months(self, slug):
        """Ending cash / average monthly burn over the lookback. None = cash-flow positive."""
        months = self.months(slug)
        average = sum(months[k]["net_cash_flow_excl_financing"] for k in LOOKBACK) / 3
        if average >= 0:
            return None
        return self.answer_key[slug]["ending_cash"] / -average


# ---------------------------------------------------------------------------
# 1 and 2: reproducible, clean files
# ---------------------------------------------------------------------------

class TestSampleFiles(SampleDataTestCase):

    def test_generator_is_reproducible_and_committed_files_are_current(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            written = generator.generate_all(Path(first))
            generator.generate_all(Path(second))
            for relative in written:
                with self.subTest(file=relative):
                    new_bytes = (Path(first) / relative).read_bytes()
                    self.assertEqual(new_bytes, (Path(second) / relative).read_bytes(),
                                     "Running the generator twice gave different files")
                    # Git on Windows may turn "\n" line endings into "\r\n"; ignore that.
                    committed = (SAMPLE_DIR / relative).read_bytes().replace(b"\r\n", b"\n")
                    self.assertEqual(new_bytes, committed,
                                     "Out of date: run python scripts/generate_sample_data.py")

    def test_sample_csvs_are_clean(self):
        for slug in SLUGS:
            with self.subTest(business=slug):
                with open(SAMPLE_DIR / f"{slug}_transactions.csv", encoding="utf-8",
                          newline="") as file:
                    rows = list(csv.DictReader(file))
                self.assertEqual(list(rows[0].keys()), generator.CSV_COLUMNS)
                self.assertEqual(len(rows), self.answer_key[slug]["rows"])
                seen = set()
                for row in rows:
                    self.assertLessEqual(date.fromisoformat(row["date"]), generator.DATA_END)
                    self.assertTrue(row["description"].strip())
                    self.assertNotEqual(float(row["amount"]), 0.0)
                    # The importer skips exact repeats, so the samples must have none.
                    key = (row["date"], row["description"], row["amount"])
                    self.assertNotIn(key, seen, f"Exact duplicate row: {key}")
                    seen.add(key)

    def test_every_row_lands_in_its_intended_category(self):
        for slug, business in self.businesses.items():
            rules = load_template(business["profile"]["template_id"])["rules"]
            with self.subTest(business=slug):
                for txn in business["transactions"]:
                    self.assertEqual(first_matching_category(txn["description"], rules),
                                     txn["category"], txn["description"])

    def test_only_riverbend_has_a_duplicate_payment(self):
        for slug in SLUGS:
            with self.subTest(business=slug):
                pairs = find_duplicate_payments(self.businesses[slug]["transactions"])
                self.assertEqual(len(pairs), 1 if slug == "riverbend_coffee" else 0)

    def test_malformed_file_layout(self):
        lines = (SAMPLE_DIR / "malformed_transactions.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 12)            # header + 11 data rows
        self.assertEqual(lines[1], lines[8])        # the planted exact duplicate


# ---------------------------------------------------------------------------
# 3: planted issues (see sample_data/PLANTED_ISSUES.md)
# ---------------------------------------------------------------------------

class TestRiverbendPlantedIssues(SampleDataTestCase):
    slug = "riverbend_coffee"

    def test_november_is_the_only_month_below_gross_margin_target(self):
        target = self.businesses[self.slug]["profile"]["target_gross_margin_pct"]
        below = [key for key, month in self.months(self.slug).items()
                 if gross_margin_pct(month) < target]
        self.assertEqual(below, [LATEST])

    def test_spending_spike_only_in_repairs(self):
        self.assertEqual(self.spikes(self.slug), {"Repairs & Maintenance"})

    def test_over_budget_only_in_repairs(self):
        self.assertEqual(self.over_budget(self.slug), {"Repairs & Maintenance"})

    def test_duplicate_sysco_payment(self):
        pairs = find_duplicate_payments(self.businesses[self.slug]["transactions"])
        self.assertEqual(pairs, [("SYSCO FOODS INV 88213", -1842.50,
                                  date(2026, 10, 13), date(2026, 10, 14))])

    def test_one_large_payment_above_threshold(self):
        types = self.category_types(self.slug)
        large = [t["description"] for t in self.businesses[self.slug]["transactions"]
                 if t["amount"] <= -5000
                 and types[t["category"]] not in ("payroll", "debt_service", "transfer")]
        self.assertEqual(large, ["EQUIPMENT PURCHASE - NORTHWEST RESTAURANT SUPPLY"])

    def test_uncategorized_rows_are_recent_and_below_flag_threshold(self):
        txns = self.businesses[self.slug]["transactions"]
        uncategorized = [t for t in txns if t["category"] == "Uncategorized"]
        self.assertEqual(len(uncategorized), 6)
        for txn in uncategorized:
            self.assertIn(txn["date"].strftime("%Y-%m"), LOOKBACK)
        uncategorized_out = sum(-t["amount"] for t in uncategorized if t["amount"] < 0)
        all_out = sum(-t["amount"] for t in txns
                      if t["amount"] < 0 and t["category"] != "Transfers"
                      and t["date"].strftime("%Y-%m") in LOOKBACK)
        self.assertLess(uncategorized_out / all_out * 100, 5)

    def test_no_concentration_and_healthy_coverage(self):
        _name, customer_share = self.top_customer_share(self.slug)
        self.assertLess(customer_share, 25)
        self.assertLess(self.top_vendor_share(self.slug), 40)
        runway = self.runway_months(self.slug)
        self.assertTrue(runway is None or runway > 6)
        months = self.months(self.slug)
        income = sum(operating_income(months[k]) for k in LOOKBACK)
        debt = sum(-months[k]["by_type"].get("debt_service", 0.0) for k in LOOKBACK)
        self.assertGreaterEqual(income / debt, 1.25)


class TestNimbusPlantedIssues(SampleDataTestCase):
    slug = "nimbus_labs"

    def test_runway_is_about_five_months(self):
        runway = self.runway_months(self.slug)
        self.assertIsNotNone(runway)
        self.assertGreater(runway, 4.5)
        self.assertLess(runway, 5.5)

    def test_cloud_hosting_is_the_only_budget_overrun(self):
        self.assertEqual(self.over_budget(self.slug), {"Cloud Hosting"})

    def test_seed_round_is_financing_not_revenue(self):
        january = self.months(self.slug)["2026-01"]
        self.assertEqual(january["by_type"]["financing"], generator.NIMBUS_SEED_ROUND)
        self.assertLess(january["by_type"]["revenue"], 20000)


class TestBrightpathPlantedIssues(SampleDataTestCase):
    slug = "brightpath_agency"

    def test_one_client_is_over_40_percent_of_revenue(self):
        name, share = self.top_customer_share(self.slug)
        self.assertEqual(name, "Lumen Health Partners")
        self.assertGreater(share, 40)
        self.assertLess(share, 50)

    def test_otherwise_healthy(self):
        profile = self.businesses[self.slug]["profile"]
        latest = self.months(self.slug)[LATEST]
        revenue = latest["by_type"]["revenue"]
        self.assertIsNone(self.runway_months(self.slug))        # cash-flow positive
        self.assertEqual(self.over_budget(self.slug), set())
        self.assertEqual(self.spikes(self.slug), set())
        self.assertLess(self.top_vendor_share(self.slug), 40)
        self.assertGreaterEqual(gross_margin_pct(latest), profile["target_gross_margin_pct"])
        # No debt, so operating income equals net cash income here.
        self.assertGreaterEqual(operating_income(latest) / revenue * 100,
                                profile["target_net_margin_pct"])


if __name__ == "__main__":
    unittest.main()

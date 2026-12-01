"""
Tests for the industry templates in templates/.

These checks catch mistakes in the JSON files early, for example a rule that
points to a category that doesn't exist, a misspelled category type, or a
rule that can never be used because an earlier rule always matches first.

Run all tests with:   python -m unittest discover tests
"""

import json
import re
import unittest
from pathlib import Path

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

EXPECTED_TEMPLATES = [
    "coffee_shop",
    "saas_startup",
    "service_agency",
    "general_small_business",
]

REQUIRED_KEYS = [
    "template_id", "name", "description", "default_targets",
    "categories", "rules", "kpis",
]

# Every category type CashPilot understands: spec Feature 2, plus "financing"
# from CLAUDE.md section 15.1. When the categorizer is built (Step 5), this
# list moves into the cashpilot package and this test will import it from there.
CATEGORY_TYPES = [
    "revenue", "cogs", "operating_expense", "payroll", "debt_service",
    "capital_expenditure", "owner_draw", "tax", "transfer", "financing",
    "uncategorized",
]

# KPI kinds that statements.py (Step 6) and forecast.py (Step 7) will calculate.
KPI_KINDS = [
    "average_daily_revenue",
    "type_pct_of_revenue",       # needs a "type", e.g. "cogs"
    "category_pct_of_revenue",   # needs a "category", e.g. "Cloud Hosting"
    "revenue_growth_mom_pct",
    "monthly_burn",
    "runway_months",
    "top_customer_share_pct",
]


def load_template(template_id):
    """Read one template file and return it as a Python dictionary."""
    path = TEMPLATES_DIR / f"{template_id}.json"
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def keyword_matches(keyword, text):
    """
    Return True if the keyword appears in the text at the start of a word,
    ignoring upper/lower case. This is the same matching rule the
    categorizer will use (CLAUDE.md section 15.1).

    Example: "RENT" matches "RENT" and "RENTAL" but not "PARENT" or "CURRENT".
    """
    pattern = r"\b" + re.escape(keyword)
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


class TestTemplates(unittest.TestCase):
    """Checks that apply to every template file."""

    def test_all_expected_templates_exist(self):
        for template_id in EXPECTED_TEMPLATES:
            path = TEMPLATES_DIR / f"{template_id}.json"
            self.assertTrue(path.exists(), f"Missing template file: {path.name}")

    def test_required_keys_and_matching_id(self):
        # subTest runs the same check once per template and names the
        # template in the error message if one fails.
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                template = load_template(template_id)
                for key in REQUIRED_KEYS:
                    self.assertIn(key, template)
                self.assertEqual(template["template_id"], template_id)

    def test_default_targets_are_valid_percentages(self):
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                targets = load_template(template_id)["default_targets"]
                for key in ["target_gross_margin_pct", "target_net_margin_pct"]:
                    self.assertIn(key, targets)
                    self.assertGreaterEqual(targets[key], 0)
                    self.assertLessEqual(targets[key], 100)

    def test_category_names_are_unique_and_types_are_valid(self):
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                categories = load_template(template_id)["categories"]
                names = [category["name"] for category in categories]
                self.assertEqual(len(names), len(set(names)), "Duplicate category name")
                for category in categories:
                    self.assertIn(category["type"], CATEGORY_TYPES,
                                  f"Unknown type for {category['name']}")

    def test_every_category_type_is_available(self):
        # So the user can always assign any kind of transaction to a category.
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                categories = load_template(template_id)["categories"]
                types_used = {category["type"] for category in categories}
                for category_type in CATEGORY_TYPES:
                    self.assertIn(category_type, types_used,
                                  f"No category with type '{category_type}'")

    def test_rules_point_to_existing_categories(self):
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                template = load_template(template_id)
                category_types = {c["name"]: c["type"] for c in template["categories"]}
                for rule in template["rules"]:
                    self.assertIn(rule["category"], category_types,
                                  f"Rule '{rule['keyword']}' points to a missing category")
                    self.assertNotEqual(category_types[rule["category"]], "uncategorized",
                                        f"Rule '{rule['keyword']}' points to Uncategorized")

    def test_rule_keywords_are_clean_and_not_repeated(self):
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                rules = load_template(template_id)["rules"]
                seen = set()
                for rule in rules:
                    keyword = rule["keyword"]
                    self.assertEqual(keyword, keyword.strip(), f"Extra spaces in '{keyword}'")
                    self.assertTrue(keyword[:1].isalnum(),
                                    f"Keyword must start with a letter or number: '{keyword}'")
                    self.assertNotIn(keyword.upper(), seen, f"Repeated keyword '{keyword}'")
                    seen.add(keyword.upper())

    def test_no_rule_is_hidden_by_an_earlier_rule(self):
        # First match wins. If an earlier keyword (e.g. "MAINTENANCE") would
        # match a later keyword (e.g. "MAINTENANCE FEE") and they go to
        # different categories, the later rule could never be used.
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                rules = load_template(template_id)["rules"]
                for later_index, later in enumerate(rules):
                    for earlier in rules[:later_index]:
                        hidden = keyword_matches(earlier["keyword"], later["keyword"])
                        if hidden and earlier["category"] != later["category"]:
                            self.fail(f"'{later['keyword']}' ({later['category']}) is hidden "
                                      f"by earlier rule '{earlier['keyword']}' "
                                      f"({earlier['category']})")

    def test_kpis_are_valid(self):
        for template_id in EXPECTED_TEMPLATES:
            with self.subTest(template=template_id):
                template = load_template(template_id)
                category_names = {c["name"] for c in template["categories"]}
                self.assertGreater(len(template["kpis"]), 0)
                for kpi in template["kpis"]:
                    self.assertIn(kpi["kind"], KPI_KINDS)
                    self.assertTrue(kpi.get("label"), "KPI needs a label")
                    self.assertTrue(kpi.get("description"), "KPI needs a description")
                    if kpi["kind"] == "type_pct_of_revenue":
                        self.assertIn(kpi.get("type"), CATEGORY_TYPES)
                    if kpi["kind"] == "category_pct_of_revenue":
                        self.assertIn(kpi.get("category"), category_names)


class TestKeywordMatching(unittest.TestCase):
    """Known-answer checks for the word-start matching rule used above."""

    def test_matches_at_start_of_word(self):
        self.assertTrue(keyword_matches("RENT", "MONTHLY RENT - OAK ST"))
        self.assertTrue(keyword_matches("RENT", "EQUIPMENT RENTAL"))
        self.assertTrue(keyword_matches("sysco", "SYSCO FOODS #123"))

    def test_does_not_match_inside_a_word(self):
        self.assertFalse(keyword_matches("RENT", "PARENT COMPANY"))
        self.assertFalse(keyword_matches("RENT", "CURRENT ACCOUNT"))
        self.assertFalse(keyword_matches("IRS", "FIRST NATIONAL BANK"))


if __name__ == "__main__":
    unittest.main()

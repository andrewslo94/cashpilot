"""
Tests for cashpilot/categorizer.py: keyword matching, the business's own
rules, grouping uncategorized transactions, and assigning categories.

The sample files are categorized and compared with the generator's answer key
(sample_data/expected_totals.json), so every sample row is checked. Tests that
save anything use a temporary business folder, so the real businesses/ folder
is never touched.

Run all tests with:   python -m unittest discover tests
"""

import json
import tempfile
import unittest
from pathlib import Path

from cashpilot import categorizer as cat
from cashpilot import importer, storage
from cashpilot import profile as prof

EXPECTED_TOTALS_FILE = storage.SAMPLE_DATA_DIR / "expected_totals.json"
RIVERBEND_FILE = storage.SAMPLE_DATA_DIR / "riverbend_coffee_transactions.csv"
SAMPLE_FILES = {
    "riverbend_coffee": ("riverbend_coffee_transactions.csv", "coffee_shop"),
    "nimbus_labs": ("nimbus_labs_transactions.csv", "saas_startup"),
    "brightpath_agency": ("brightpath_agency_transactions.csv", "service_agency"),
}


def transaction(description, amount=-10.0, category=cat.UNCATEGORIZED, date="2026-11-02"):
    """A small made-up transaction for tests."""
    return {"date": date, "description": description, "amount": amount,
            "counterparty": "", "account": "", "category": category}


def uncategorized(transactions):
    """The transactions still marked Uncategorized."""
    return [t for t in transactions if t["category"] == cat.UNCATEGORIZED]


class TestMatching(unittest.TestCase):

    def test_keyword_matches_at_the_start_of_a_word(self):
        self.assertTrue(cat.keyword_matches("PG&E", "PG&E UTILITY BILL"))
        self.assertTrue(cat.keyword_matches("amzn mktp", "AMZN MKTP US*2K41L0"))
        self.assertTrue(cat.keyword_matches("CHECK", "MOBILE CHECK DEPOSIT"))
        self.assertFalse(cat.keyword_matches("CHECK", "PAYCHECK ADVANCE"))
        self.assertFalse(cat.keyword_matches("IRS", "FIRST NATIONAL"))

    def test_first_matching_rule_wins(self):
        rules = [{"keyword": "AMZN WEB", "category": "Cloud Hosting"},
                 {"keyword": "AMZN", "category": "Office Supplies"}]
        self.assertEqual(cat.find_category("AMZN WEB SERVICES", rules), "Cloud Hosting")
        self.assertEqual(cat.find_category("AMZN MKTP US", rules), "Office Supplies")
        self.assertEqual(cat.find_category("WALMART", rules), cat.UNCATEGORIZED)

    def test_matching_transactions(self):
        found = cat.matching_transactions("CHECK", [transaction("CHECK 1047"),
                                                    transaction("MOBILE CHECK DEPOSIT"),
                                                    transaction("PAYCHECK ADVANCE")])
        self.assertEqual([t["description"] for t in found], ["CHECK 1047", "MOBILE CHECK DEPOSIT"])

    def test_categorize_only_fills_uncategorized(self):
        rules = [{"keyword": "SYSCO", "category": "Ingredients & Supplies"}]
        chosen = transaction("SYSCO FOODS", category="Coffee Beans")   # the owner's choice
        new = transaction("SYSCO FOODS")
        unknown = transaction("WALMART")
        self.assertEqual(cat.categorize([chosen, new, unknown], rules), 1)
        self.assertEqual(chosen["category"], "Coffee Beans")            # never overwritten
        self.assertEqual(new["category"], "Ingredients & Supplies")
        self.assertEqual(unknown["category"], cat.UNCATEGORIZED)


class TestCategoriesAndKeywords(unittest.TestCase):

    def setUp(self):
        self.template = prof.load_template("coffee_shop")

    def test_every_template_has_the_uncategorized_category(self):
        for info in prof.list_templates():
            with self.subTest(template=info["template_id"]):
                types = cat.category_types(prof.load_template(info["template_id"]))
                self.assertEqual(types[cat.UNCATEGORIZED], "uncategorized")

    def test_pickable_categories_leave_out_uncategorized(self):
        names = [c["name"] for c in cat.pickable_categories(self.template)]
        self.assertNotIn(cat.UNCATEGORIZED, names)
        self.assertEqual(len(names), len(self.template["categories"]) - 1)

    def test_check_category(self):
        cat.check_category("Rent", self.template)                      # no error
        for bad in ("Space Lasers", cat.UNCATEGORIZED):
            with self.subTest(category=bad):
                with self.assertRaises(cat.RuleError):
                    cat.check_category(bad, self.template)

    def test_keywords_are_cleaned_and_checked(self):
        self.assertEqual(cat.clean_keyword("  amzn   mktp "), "AMZN MKTP")
        self.assertIsNone(cat.keyword_problem("PG&E"))
        self.assertIn("at least 2", cat.keyword_problem("A"))
        self.assertIn("start with a letter", cat.keyword_problem("*AMZN"))
        self.assertIn("50 characters", cat.keyword_problem("X" * 51))

    def test_group_key(self):
        examples = {
            "AMZN MKTP US*2K41L0": "AMZN MKTP",
            "CHECK 1047": "CHECK",
            "VENMO PAYMENT 1029384756": "VENMO PAYMENT",
            "MOBILE CHECK DEPOSIT": "MOBILE CHECK DEPOSIT",
            "square deposit": "SQUARE DEPOSIT",
            "ONE TWO THREE FOUR": "ONE TWO THREE",
            "#1047 PAYMENT": "#1047 PAYMENT",
        }
        for description, key in examples.items():
            with self.subTest(description=description):
                self.assertEqual(cat.group_key(description), key)


class TestSampleData(unittest.TestCase):
    """The template rules put every sample row in the category the generator intended."""

    @classmethod
    def setUpClass(cls):
        cls.expected = json.loads(EXPECTED_TOTALS_FILE.read_text(encoding="utf-8"))
        cls.categorized = {}
        for slug, (file_name, template_id) in SAMPLE_FILES.items():
            report = importer.check_file(storage.SAMPLE_DATA_DIR / file_name, [])
            transactions = report["transactions"]
            cat.categorize(transactions, prof.load_template(template_id)["rules"])
            cls.categorized[slug] = transactions

    def test_category_totals_match_the_answer_key(self):
        for slug, transactions in self.categorized.items():
            with self.subTest(sample=slug):
                expected = {}
                for month in self.expected[slug]["months"].values():
                    for category, amount in month["by_category"].items():
                        expected[category] = expected.get(category, 0) + amount
                actual = {}
                for t in transactions:
                    actual[t["category"]] = actual.get(t["category"], 0) + t["amount"]
                self.assertEqual(sorted(actual), sorted(expected))
                for category, amount in expected.items():
                    self.assertAlmostEqual(actual[category], amount, places=2, msg=category)

    def test_only_riverbends_planted_rows_are_uncategorized(self):
        self.assertEqual(len(uncategorized(self.categorized["riverbend_coffee"])), 6)
        self.assertEqual(uncategorized(self.categorized["nimbus_labs"]), [])
        self.assertEqual(uncategorized(self.categorized["brightpath_agency"]), [])

    def test_riverbend_uncategorized_groups(self):
        groups = cat.group_uncategorized(self.categorized["riverbend_coffee"])
        self.assertEqual([g["key"] for g in groups],
                         ["MOBILE CHECK DEPOSIT", "CHECK", "AMZN MKTP", "VENMO PAYMENT"])
        amazon = groups[2]
        self.assertEqual(len(amazon["transactions"]), 3)
        self.assertAlmostEqual(amazon["money_out"], 293.50, places=2)
        self.assertEqual((amazon["first_date"], amazon["last_date"]), ("2026-09-08", "2026-11-18"))
        self.assertAlmostEqual(groups[0]["money_in"], 480.00, places=2)


class SavedBusinessTestCase(unittest.TestCase):
    """
    A temporary business folder holding Riverbend's transactions, all marked
    Uncategorized, the way Step 4 saved them.
    """

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.folder = self.tmp / "riverbend_coffee"
        self.folder.mkdir()
        self.template = prof.load_template("coffee_shop")
        report = importer.check_file(RIVERBEND_FILE, [])
        storage.save_transactions(self.folder, report["transactions"])

    def saved(self):
        return storage.load_transactions(self.folder)

    def audit_actions(self):
        return [entry["action"] for entry in storage.read_audit_log(self.folder)]


class TestApplyRulesToSaved(SavedBusinessTestCase):

    def test_saved_uncategorized_transactions_are_categorized_once(self):
        self.assertEqual(cat.apply_rules_to_saved(self.folder, self.template), 1309)
        self.assertEqual(len(uncategorized(self.saved())), 6)
        log = storage.read_audit_log(self.folder)
        self.assertEqual(self.audit_actions(), ["category_assigned"])
        self.assertIn("1,309", log[0]["details"])

        self.assertEqual(cat.apply_rules_to_saved(self.folder, self.template), 0)
        self.assertEqual(len(storage.read_audit_log(self.folder)), 1)   # nothing new to log


class TestCustomRules(SavedBusinessTestCase):

    def setUp(self):
        super().setUp()
        cat.apply_rules_to_saved(self.folder, self.template)   # leaves the 6 planted rows

    def test_no_rules_file_yet(self):
        self.assertEqual(cat.load_custom_rules(self.folder), [])

    def test_new_rule_categorizes_matching_rows_and_is_saved(self):
        count = cat.create_rule(self.folder, " amzn  mktp ", "Packaging & Disposables",
                                self.template)
        self.assertEqual(count, 3)
        rules_file = storage.read_json(self.folder / "rules.json")
        self.assertEqual(rules_file, {"rules": [{"keyword": "AMZN MKTP",
                                                 "category": "Packaging & Disposables"}]})
        amazon = [t for t in self.saved() if t["description"].startswith("AMZN")]
        self.assertEqual({t["category"] for t in amazon}, {"Packaging & Disposables"})
        self.assertEqual(len(uncategorized(self.saved())), 3)
        last = storage.read_audit_log(self.folder)[-1]
        self.assertEqual(last["action"], "rule_created")
        self.assertIn("'AMZN MKTP' -> Packaging & Disposables", last["details"])
        self.assertIn("categorized 3", last["details"])

    def test_rule_is_used_on_the_next_import(self):
        cat.create_rule(self.folder, "VENMO", "Marketing", self.template)
        next_file = self.tmp / "december.csv"
        next_file.write_text("date,description,amount\n2026-12-03,VENMO PAYMENT 555,-40\n",
                             encoding="utf-8")
        report = importer.check_file(next_file, self.saved())
        cat.categorize(report["transactions"], cat.all_rules(self.folder, self.template))
        self.assertEqual(report["transactions"][0]["category"], "Marketing")

    def test_own_rules_come_first_newest_first(self):
        self.assertEqual(cat.create_rule(self.folder, "SYSCO", "Coffee Beans", self.template), 0)
        cat.create_rule(self.folder, "SYSCO FOODS", "Packaging & Disposables", self.template)
        rules = cat.all_rules(self.folder, self.template)
        self.assertEqual([r["keyword"] for r in rules[:2]], ["SYSCO FOODS", "SYSCO"])
        self.assertEqual(cat.find_category("SYSCO FOODS INV 1", rules), "Packaging & Disposables")
        self.assertEqual(cat.find_category("SYSCO 22", rules), "Coffee Beans")
        # Saved SYSCO payments already had a category, so the new rules didn't change them.
        sysco = [t for t in self.saved() if t["description"].startswith("SYSCO")]
        self.assertEqual({t["category"] for t in sysco}, {"Ingredients & Supplies"})

    def test_same_keyword_replaces_the_old_rule(self):
        cat.create_rule(self.folder, "VENMO", "Marketing", self.template)
        cat.create_rule(self.folder, "venmo", "Owner Draws", self.template)
        self.assertEqual(cat.load_custom_rules(self.folder),
                         [{"keyword": "VENMO", "category": "Owner Draws"}])
        last = storage.read_audit_log(self.folder)[-1]
        self.assertIn("replaces 'VENMO' -> Marketing", last["details"])

    def test_bad_rules_are_rejected_and_nothing_is_saved(self):
        for keyword, category in (("A", "Rent"), ("*AMZN", "Rent"),
                                  ("AMZN", "Space Lasers"), ("AMZN", cat.UNCATEGORIZED)):
            with self.subTest(keyword=keyword, category=category):
                with self.assertRaises(cat.RuleError):
                    cat.create_rule(self.folder, keyword, category, self.template)
        self.assertFalse((self.folder / "rules.json").exists())
        self.assertEqual(self.audit_actions(), ["category_assigned"])

    def test_damaged_rules_file(self):
        for content in ([], {"rules": [{"keyword": 5, "category": "Rent"}]}):
            with self.subTest(content=content):
                storage.write_json(self.folder / "rules.json", content)
                with self.assertRaises(storage.StorageError):
                    cat.load_custom_rules(self.folder)
        storage.write_json(self.folder / "rules.json",
                           {"rules": [{"keyword": "AMZN", "category": "Space Lasers"}]})
        with self.assertRaises(storage.StorageError) as context:
            cat.all_rules(self.folder, self.template)
        self.assertIn("Space Lasers", str(context.exception))


class TestAssignGroup(SavedBusinessTestCase):

    def setUp(self):
        super().setUp()
        cat.apply_rules_to_saved(self.folder, self.template)   # leaves the 6 planted rows

    def test_only_that_group_changes_and_no_rule_is_saved(self):
        count = cat.assign_group(self.folder, "CHECK", "Repairs & Maintenance", self.template)
        self.assertEqual(count, 1)          # "MOBILE CHECK DEPOSIT" is a different group
        check = next(t for t in self.saved() if t["description"] == "CHECK 1047")
        self.assertEqual(check["category"], "Repairs & Maintenance")
        self.assertEqual(len(uncategorized(self.saved())), 5)
        self.assertFalse((self.folder / "rules.json").exists())
        last = storage.read_audit_log(self.folder)[-1]
        self.assertEqual(last["action"], "category_assigned")
        self.assertIn("like 'CHECK' to Repairs & Maintenance (no rule saved)", last["details"])

    def test_group_with_nothing_left_changes_nothing(self):
        self.assertEqual(cat.assign_group(self.folder, "NOT A GROUP", "Rent", self.template), 0)
        self.assertEqual(self.audit_actions(), ["category_assigned"])

    def test_invalid_category_is_rejected(self):
        with self.assertRaises(cat.RuleError):
            cat.assign_group(self.folder, "CHECK", cat.UNCATEGORIZED, self.template)



class TestTypeLabels(unittest.TestCase):

    def test_every_type_has_plain_words(self):
        self.assertEqual(set(cat.TYPE_LABELS), set(cat.CATEGORY_TYPES))

    def test_same_words_as_the_terminal_version(self):
        import main            # the terminal version keeps its own copy for its menus
        for type_name, words in main.TYPE_LABELS.items():
            self.assertEqual(cat.TYPE_LABELS[type_name], words)


class TestKeywordReach(unittest.TestCase):
    """What a new rule would match, before it's saved."""

    def setUp(self):
        self.amazon = [transaction("AMZN MKTP US*111", date="2026-11-01"),
                       transaction("AMZN MKTP US*222", date="2026-11-02")]
        self.others = [transaction("AMZN WEB SERVICES", date="2026-11-03"),
                       transaction("AMZN PRIME", category="Software & Subscriptions",
                                   date="2026-11-04"),
                       transaction("SYSCO", category="Ingredients & Supplies")]
        self.everything = self.amazon + self.others

    def test_a_keyword_that_fits_exactly(self):
        reach = cat.keyword_reach("AMZN MKTP", self.amazon, self.everything)
        self.assertEqual(reach, {"chosen": 2, "matched": 2, "others": [], "already": 0,
                                 "exact": True})

    def test_a_keyword_that_reaches_further(self):
        reach = cat.keyword_reach("amzn", self.amazon, self.everything)
        self.assertEqual((reach["matched"], reach["already"], reach["exact"]), (2, 1, False))
        self.assertEqual([t["description"] for t in reach["others"]], ["AMZN WEB SERVICES"])

    def test_a_keyword_that_misses_some(self):
        reach = cat.keyword_reach("AMZN MKTP US*111", self.amazon, self.everything)
        self.assertEqual((reach["matched"], reach["others"], reach["exact"]), (1, [], False))

    def test_transaction_key(self):
        self.assertEqual(cat.transaction_key(transaction("RENT", amount=-1500.004)),
                         ("2026-11-02", "RENT", -1500.0))


class TestChangeCategory(SavedBusinessTestCase):
    """The owner changes the category of any transaction, even one already sorted."""

    def setUp(self):
        super().setUp()
        cat.apply_rules_to_saved(self.folder, self.template)   # leaves the 6 planted rows
        self.sysco = [t for t in self.saved() if t["description"].startswith("SYSCO")]

    def test_change_one_sorted_transaction(self):
        first = self.sysco[0]
        self.assertEqual(first["category"], "Ingredients & Supplies")
        count = cat.change_category(self.folder, [cat.transaction_key(first)], "Coffee Beans",
                                    self.template)
        self.assertEqual(count, 1)
        changed = [t for t in self.saved() if cat.transaction_key(t) == cat.transaction_key(first)]
        self.assertEqual(changed[0]["category"], "Coffee Beans")
        others = [t["category"] for t in self.saved() if t["description"].startswith("SYSCO")]
        self.assertEqual(others.count("Coffee Beans"), 1)          # only the one chosen
        last = storage.read_audit_log(self.folder)[-1]
        self.assertEqual(last["action"], "category_assigned")
        sign = "-" if first["amount"] < 0 else ""
        self.assertEqual(last["details"],
                         f"Changed 1 transaction(s) to Coffee Beans: {first['date']} "
                         f"{first['description']} ({sign}${abs(first['amount']):,.2f}) from "
                         "Ingredients & Supplies")

    def test_rules_never_change_it_back(self):
        key = cat.transaction_key(self.sysco[0])
        cat.change_category(self.folder, [key], "Coffee Beans", self.template)
        cat.apply_rules_to_saved(self.folder, self.template)
        self.assertEqual([t["category"] for t in self.saved() if cat.transaction_key(t) == key],
                         ["Coffee Beans"])

    def test_many_at_once_and_unchanged_ones_not_counted(self):
        keys = [cat.transaction_key(t) for t in self.sysco[:5]]
        self.assertEqual(cat.change_category(self.folder, keys, "Coffee Beans", self.template), 5)
        details = storage.read_audit_log(self.folder)[-1]["details"]
        self.assertTrue(details.startswith("Changed 5 transaction(s) to Coffee Beans: "))
        self.assertTrue(details.endswith("; and 2 more"))
        # Again: they're already Coffee Beans, so nothing changes and nothing is logged.
        entries = len(storage.read_audit_log(self.folder))
        self.assertEqual(cat.change_category(self.folder, keys, "Coffee Beans", self.template), 0)
        self.assertEqual(len(storage.read_audit_log(self.folder)), entries)

    def test_an_uncategorized_transaction_and_a_missing_key(self):
        check = next(t for t in self.saved() if t["description"] == "CHECK 1047")
        keys = [cat.transaction_key(check), ("2026-01-01", "NOT SAVED", -1.0)]
        self.assertEqual(cat.change_category(self.folder, keys, "Repairs & Maintenance",
                                             self.template), 1)
        self.assertEqual(len(uncategorized(self.saved())), 5)

    def test_categories_that_cant_be_chosen(self):
        key = cat.transaction_key(self.sysco[0])
        entries = len(storage.read_audit_log(self.folder))
        for category in (cat.UNCATEGORIZED, "Spaceship Fuel"):
            with self.subTest(category=category):
                with self.assertRaises(cat.RuleError):
                    cat.change_category(self.folder, [key], category, self.template)
        still = [t["category"] for t in self.saved() if cat.transaction_key(t) == key]
        self.assertEqual(still, ["Ingredients & Supplies"])            # nothing changed
        self.assertEqual(len(storage.read_audit_log(self.folder)), entries)

if __name__ == "__main__":
    unittest.main()

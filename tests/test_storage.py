"""
Tests for cashpilot/storage.py: JSON files, business folders, saved
transactions, and the audit log.

Every test works inside a temporary folder that is deleted afterwards, so the
real businesses/ folder is never touched.

Run all tests with:   python -m unittest discover tests
"""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from cashpilot import storage


class StorageTestCase(unittest.TestCase):
    """Gives each test a fresh temporary folder in self.tmp."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)    # delete the folder when the test ends
        self.tmp = Path(temp.name)


class TestJsonFiles(StorageTestCase):

    def test_write_then_read_gives_back_the_same_data(self):
        data = {"name": "Test Co", "amounts": [1.5, -2.25], "nested": {"ok": True}}
        path = self.tmp / "sub" / "data.json"
        storage.write_json(path, data)
        self.assertEqual(storage.read_json(path), data)
        self.assertFalse((self.tmp / "sub" / "data.json.tmp").exists())

    def test_missing_file_returns_the_default(self):
        self.assertIsNone(storage.read_json(self.tmp / "nope.json"))
        self.assertEqual(storage.read_json(self.tmp / "nope.json", default=[]), [])

    def test_damaged_file_raises_a_friendly_error(self):
        path = self.tmp / "profile.json"
        path.write_text('{"business_name": "Oops",', encoding="utf-8")
        with self.assertRaises(storage.StorageError) as context:
            storage.read_json(path)
        self.assertIn("profile.json is damaged", str(context.exception))

    def test_real_config_loads(self):
        config = storage.load_config()
        self.assertEqual(config["forecast_lookback_months"], 3)
        self.assertEqual(config["large_payment_threshold"], 5000)

    def test_missing_config_raises_a_friendly_error(self):
        with self.assertRaises(storage.StorageError):
            storage.load_config(self.tmp / "config.json")


class TestBusinessFolders(StorageTestCase):

    def test_slugify(self):
        self.assertEqual(storage.slugify("Riverbend Coffee Co."), "riverbend_coffee_co")
        self.assertEqual(storage.slugify("  Bob's   Bikes & Repair!! "), "bob_s_bikes_repair")
        self.assertEqual(storage.slugify("Cafe 42"), "cafe_42")
        self.assertEqual(storage.slugify("!!!"), "")

    def test_list_businesses_sorted_by_name(self):
        storage.write_json(self.tmp / "zeta" / "profile.json", {"business_name": "Zeta LLC"})
        storage.write_json(self.tmp / "acme" / "profile.json",
                           {"business_name": "Acme Inc", "is_sample": True})
        (self.tmp / "empty_folder").mkdir()                  # no profile: not listed
        businesses = storage.list_businesses(self.tmp)
        self.assertEqual([b["business_name"] for b in businesses], ["Acme Inc", "Zeta LLC"])
        self.assertTrue(businesses[0]["is_sample"])

    def test_damaged_profile_is_listed_as_unreadable(self):
        folder = self.tmp / "broken"
        folder.mkdir()
        (folder / "profile.json").write_text("not json", encoding="utf-8")
        businesses = storage.list_businesses(self.tmp)
        self.assertEqual(len(businesses), 1)
        self.assertFalse(businesses[0]["readable"])

    def test_list_businesses_when_folder_does_not_exist(self):
        self.assertEqual(storage.list_businesses(self.tmp / "missing"), [])

    def test_delete_only_inside_businesses_folder(self):
        businesses_dir = self.tmp / "businesses"
        target = businesses_dir / "old_business"
        storage.write_json(target / "profile.json", {"business_name": "Old"})
        storage.delete_business_folder(target, businesses_dir)
        self.assertFalse(target.exists())

        outside = self.tmp / "not_a_business"
        outside.mkdir()
        with self.assertRaises(storage.StorageError):
            storage.delete_business_folder(outside, businesses_dir)
        self.assertTrue(outside.exists())


class TestTransactionsFile(StorageTestCase):

    def make_transactions(self):
        return [
            {"date": "2026-11-02", "description": "SQUARE DEPOSIT", "amount": 1523.4,
             "counterparty": "", "account": "Checking", "category": "Uncategorized"},
            {"date": "2026-11-13", "description": "GUSTO PAYROLL", "amount": -8150.25,
             "counterparty": "Gusto, Inc.", "account": "Checking", "category": "Uncategorized"},
        ]

    def test_save_then_load_gives_back_the_same_transactions(self):
        transactions = self.make_transactions()
        storage.save_transactions(self.tmp, transactions)
        self.assertEqual(storage.load_transactions(self.tmp), transactions)
        self.assertFalse((self.tmp / "transactions.csv.tmp").exists())
        text = (self.tmp / "transactions.csv").read_text(encoding="utf-8")
        self.assertIn("2026-11-02,SQUARE DEPOSIT,1523.40,", text)     # amounts keep 2 decimals
        self.assertIn('"Gusto, Inc."', text)                          # commas are quoted safely

    def test_no_file_yet_returns_empty_list(self):
        self.assertEqual(storage.load_transactions(self.tmp), [])

    def test_damaged_file_raises_a_friendly_error(self):
        header = ",".join(storage.TRANSACTION_COLUMNS) + "\n"
        for text, message in ((header + "2026-11-02,RENT,lots,,,Uncategorized\n", "row 2"),
                              (header + "Nov 2,RENT,-100,,,Uncategorized\n", "row 2"),
                              ("date,description\n2026-11-02,RENT\n", "no amount, counterparty")):
            with self.subTest(text=text):
                (self.tmp / "transactions.csv").write_text(text, encoding="utf-8")
                with self.assertRaises(storage.StorageError) as context:
                    storage.load_transactions(self.tmp)
                self.assertIn(message, str(context.exception))


class TestAuditLog(StorageTestCase):

    def test_append_and_read_in_order(self):
        first = datetime(2026, 12, 1, 9, 30, 0)
        second = datetime(2026, 12, 1, 9, 45, 5)
        storage.append_audit(self.tmp, "business_created", "Created 'Test Co'", now=first)
        storage.append_audit(self.tmp, "settings_changed",
                             'Target: 65 -> 60, note "quoted", with commas', now=second)
        rows = storage.read_audit_log(self.tmp)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], {"timestamp": "2026-12-01 09:30:00",
                                   "action": "business_created", "details": "Created 'Test Co'"})
        self.assertEqual(rows[1]["details"], 'Target: 65 -> 60, note "quoted", with commas')

    def test_header_written_once(self):
        storage.append_audit(self.tmp, "import", "first")
        storage.append_audit(self.tmp, "import", "second")
        lines = (self.tmp / "audit_log.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "timestamp,action,details")
        self.assertEqual(len(lines), 3)

    def test_unknown_action_is_rejected(self):
        with self.assertRaises(ValueError):
            storage.append_audit(self.tmp, "made_up_action", "x")

    def test_no_log_yet_returns_empty_list(self):
        self.assertEqual(storage.read_audit_log(self.tmp), [])


if __name__ == "__main__":
    unittest.main()

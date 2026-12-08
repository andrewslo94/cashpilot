"""
Tests for cashpilot/importer.py: reading bank CSV files, checking every row,
skipping duplicates, categorizing with the business's rules, and saving. Also
checks that loading a sample business imports and categorizes every one of
its transactions.

The expected results for sample_data/malformed_transactions.csv come from
sample_data/PLANTED_ISSUES.md (section 4). Small test files are written into
a temporary folder, so the real businesses/ folder is never touched.

Run all tests with:   python -m unittest discover tests
"""

import json
import tempfile
import unittest
from pathlib import Path

from cashpilot import categorizer, importer, storage
from cashpilot import profile as prof

MALFORMED_FILE = storage.SAMPLE_DATA_DIR / "malformed_transactions.csv"
EXPECTED_TOTALS_FILE = storage.SAMPLE_DATA_DIR / "expected_totals.json"
HEADER = "date,description,amount,counterparty\n"

# Rows no template rule matches (Riverbend's planted rows, see PLANTED_ISSUES.md).
EXPECTED_UNCATEGORIZED = {"riverbend_coffee": 6, "nimbus_labs": 0, "brightpath_agency": 0}


class ImporterTestCase(unittest.TestCase):
    """Gives each test a temporary folder (self.tmp) and an empty business folder."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.folder = self.tmp / "test_cafe"
        self.folder.mkdir()

    def write_file(self, text, name="bank.csv"):
        """Write a small CSV file into the temporary folder and return its path."""
        path = self.tmp / name
        path.write_bytes(text.encode("utf-8"))
        return path

    def check_text(self, text, existing=(), rules=None):
        """Check CSV text as if it were a bank file. Returns the import report."""
        return importer.check_file(self.write_file(text), list(existing), rules)


class TestSmallHelpers(unittest.TestCase):

    def test_parse_amount(self):
        self.assertEqual(importer.parse_amount("1523.40"), 1523.40)
        self.assertEqual(importer.parse_amount("-8,150.25"), -8150.25)
        self.assertEqual(importer.parse_amount(" $1,234.56 "), 1234.56)
        self.assertEqual(importer.parse_amount("-$45"), -45.0)
        self.assertEqual(importer.parse_amount("(1,200.00)"), -1200.0)   # accounting style
        self.assertEqual(importer.parse_amount("1.239"), 1.24)            # rounded to cents
        for bad in ("abc", "", "1.234,56", "12,34", "nan", "inf", "$"):
            with self.subTest(amount=bad):
                self.assertIsNone(importer.parse_amount(bad))

    def test_column_names_ignore_capitals_and_spaces(self):
        self.assertEqual(importer.clean_column_name(" AMOUNT "), "amount")
        self.assertEqual(importer.clean_column_name("Date"), "date")

    def test_path_from_text_handles_dragged_in_files(self):
        expected = Path("/Users/me/My Files/bank.csv")
        for typed in ("'/Users/me/My Files/bank.csv'", '"/Users/me/My Files/bank.csv"',
                      "/Users/me/My\\ Files/bank.csv ", "/Users/me/My Files/bank.csv"):
            with self.subTest(typed=typed):
                self.assertEqual(importer.path_from_text(typed), expected)
        self.assertEqual(importer.path_from_text("~/bank.csv"), Path.home() / "bank.csv")


class TestMalformedSampleFile(unittest.TestCase):
    """The planted problem file: 11 rows read, 5 imported, 6 skipped."""

    @classmethod
    def setUpClass(cls):
        cls.report = importer.check_file(MALFORMED_FILE, [])

    def test_counts(self):
        self.assertEqual(self.report["rows_read"], 11)
        self.assertEqual(len(self.report["transactions"]), 5)
        self.assertEqual(self.report["skipped"], 6)
        self.assertEqual(self.report["duplicates"], 1)        # row 9 repeats row 2

    def test_each_bad_row_is_listed_with_its_problem(self):
        found = {item["row"]: item["problems"] for item in self.report["problem_rows"]}
        self.assertEqual(found, {
            3: ["missing amount"],
            4: ["amount is not a number"],
            5: ["invalid date"],
            6: ["blank description"],
            7: ["zero amount"],
        })
        self.assertEqual(self.report["problem_counts"], {
            "missing amount": 1, "amount is not a number": 1, "invalid date": 1,
            "blank description": 1, "zero amount": 1})

    def test_original_values_are_kept_for_the_report(self):
        row_4 = next(item for item in self.report["problem_rows"] if item["row"] == 4)
        self.assertEqual(row_4["values"]["description"], "GUSTO PAYROLL")
        self.assertEqual(row_4["values"]["amount"], "abc")

    def test_messy_header_and_us_date_are_understood(self):
        dates = [t["date"] for t in self.report["transactions"]]
        self.assertEqual(dates, ["2026-11-02", "2026-11-08", "2026-11-10",
                                 "2026-11-12", "2026-11-13"])     # 11/08/2026 -> 2026-11-08
        cash_deposit = self.report["transactions"][1]
        self.assertEqual(cash_deposit["description"], "CASH DEPOSIT")
        self.assertEqual(cash_deposit["amount"], 980.0)

    def test_summary_matches_planted_issues(self):
        self.assertEqual(self.report["first_date"], "2026-11-02")
        self.assertEqual(self.report["last_date"], "2026-11-13")
        self.assertAlmostEqual(self.report["total_in"], 2503.40, places=2)
        self.assertAlmostEqual(self.report["total_out"], 14160.25, places=2)

    def test_optional_columns_and_category(self):
        payroll = self.report["transactions"][-1]
        self.assertEqual(payroll["counterparty"], "Gusto")
        self.assertEqual(payroll["account"], "")          # the file has no account column
        # No rules were given, so nothing is categorized.
        self.assertEqual({t["category"] for t in self.report["transactions"]}, {"Uncategorized"})
        self.assertEqual((self.report["categorized"], self.report["uncategorized"]), (0, 5))

    def test_rules_categorize_the_new_transactions(self):
        rules = prof.load_template("coffee_shop")["rules"]
        report = importer.check_file(MALFORMED_FILE, [], rules)
        self.assertEqual([t["category"] for t in report["transactions"]],
                         ["Card Sales", "Cash Deposits", "Coffee Beans", "Rent", "Payroll"])
        self.assertEqual((report["categorized"], report["uncategorized"]), (5, 0))


class TestFileProblems(ImporterTestCase):
    """Problems with the whole file stop the import with a clear message."""

    def assert_file_error(self, path, *expected_text):
        with self.assertRaises(importer.ImportFileError) as context:
            importer.check_file(path, [])
        for text in expected_text:
            self.assertIn(text, str(context.exception))

    def test_missing_file(self):
        self.assert_file_error(self.tmp / "nope.csv", "File not found")

    def test_folder_instead_of_file(self):
        (self.tmp / "statements.csv").mkdir()
        self.assert_file_error(self.tmp / "statements.csv", "is a folder")

    def test_not_a_csv_file(self):
        self.assert_file_error(self.write_file(HEADER, "bank.xlsx"), "not a .csv file")

    def test_empty_files(self):
        for text in ("", "\n \n", ",,,\n,,,\n"):
            with self.subTest(text=text):
                self.assert_file_error(self.write_file(text), "is empty")

    def test_header_but_no_rows(self):
        self.assert_file_error(self.write_file(HEADER), "no transactions")

    def test_missing_column_is_named(self):
        # "Reference" isn't a name CashPilot knows for the description ("Memo" is, since Step 15).
        path = self.write_file("Date,Reference,Amount\n2026-11-02,Coffee,4.50\n")
        self.assert_file_error(path, "missing the required column(s): description",
                               "it has: Date, Reference, Amount",
                               "you can choose which column holds what")

    def test_file_without_a_header_row(self):
        path = self.write_file("2026-11-02,SQUARE DEPOSIT,1523.40\n")
        self.assert_file_error(path, "date, description, amount")

    def test_same_column_twice(self):
        path = self.write_file("date,description,amount, Amount\n2026-11-02,RENT,-100,-100\n")
        self.assert_file_error(path, "more than one 'amount' column")

    def test_non_text_file(self):
        path = self.tmp / "bank.csv"
        path.write_bytes(b"PK\x03\x04\x00\x81\x8d\x8f\x90\x9d")    # like a zipped Excel file
        self.assert_file_error(path, "doesn't look like a text CSV file")


class TestRows(ImporterTestCase):
    """How individual rows are read, cleaned, or skipped."""

    def test_several_problems_in_one_row_are_all_listed(self):
        report = self.check_text(HEADER + "yesterday,,abc,\n")
        self.assertEqual(report["problem_rows"][0]["problems"],
                         ["invalid date", "blank description", "amount is not a number"])
        self.assertEqual(report["skipped"], 1)

    def test_missing_date_and_short_row(self):
        report = self.check_text(HEADER + ",RENT,-100,\n2026-11-02,RENT\n")
        problems = [item["problems"] for item in report["problem_rows"]]
        self.assertEqual(problems, [["missing date"], ["missing amount"]])

    def test_blank_rows_are_ignored(self):
        report = self.check_text(HEADER + "\n,,,\n2026-11-02,RENT,-100,\n")
        self.assertEqual(report["rows_read"], 1)
        self.assertEqual(len(report["transactions"]), 1)

    def test_amount_styles_and_trimming(self):
        report = self.check_text(HEADER + '2026-11-02,  RENT  ,"-$1,200.00", Landlord \n'
                                          "2026-11-03,REFUND,(45.50),\n")
        rent, refund = report["transactions"]
        self.assertEqual((rent["description"], rent["amount"], rent["counterparty"]),
                         ("RENT", -1200.0, "Landlord"))
        self.assertEqual(refund["amount"], -45.5)

    def test_extra_columns_are_ignored_and_reported(self):
        report = self.check_text("Date,Description,Amount,Balance,Memo\n"
                                 "2026-11-02,RENT,-100,900,paid\n")
        self.assertEqual(report["ignored_columns"], ["Balance", "Memo"])
        self.assertEqual(report["transactions"][0]["counterparty"], "")

    def test_excel_and_older_windows_files(self):
        text = "date,description,amount\r\n2026-11-02,CAFÉ SUPPLY,-20\r\n"
        excel = self.tmp / "excel.csv"
        excel.write_bytes(text.encode("utf-8-sig"))          # with Excel's invisible marker
        windows = self.tmp / "windows.csv"
        windows.write_bytes(text.encode("cp1252"))           # older Windows encoding
        for path in (excel, windows):
            with self.subTest(file=path.name):
                report = importer.check_file(path, [])
                self.assertEqual(report["transactions"][0]["description"], "CAFÉ SUPPLY")


class TestColumnMatching(ImporterTestCase):
    """Real bank files use other column names, or separate money in / money out columns."""

    def test_the_lists_of_names_are_clean_and_never_overlap(self):
        seen = {}
        for field, names in importer.COLUMN_NAMES.items():
            self.assertIn(field, importer.FIELDS)
            for name in names:
                self.assertEqual(importer.clean_column_name(name), name)
                self.assertNotIn(name, seen, f"'{name}' is listed for {seen.get(name)} too")
                seen[name] = field
        self.assertEqual(set(importer.FIELD_LABELS), set(importer.FIELDS))

    def test_punctuation_in_names_is_ignored(self):
        self.assertEqual(importer.clean_column_name("Trans. Date"), "trans date")
        self.assertEqual(importer.clean_column_name(" Amount ($) "), "amount")
        self.assertEqual(importer.clean_column_name("Memo/Description"), "memo description")

    def test_common_bank_names(self):
        report = self.check_text("Transaction Date,Memo,Amount ($),Payee,Account Number\n"
                                 "11/02/2026,OFFICE DEPOT,-45.10,Office Depot,Checking 1234\n")
        transaction = report["transactions"][0]
        self.assertEqual((transaction["date"], transaction["description"], transaction["amount"],
                          transaction["counterparty"], transaction["account"]),
                         ("2026-11-02", "OFFICE DEPOT", -45.1, "Office Depot", "Checking 1234"))
        self.assertEqual(report["columns"], {"date": "Transaction Date", "description": "Memo",
                                             "amount": "Amount ($)", "counterparty": "Payee",
                                             "account": "Account Number"})
        self.assertFalse(report["columns_chosen"])

    def test_the_more_likely_name_wins(self):
        # Both are dates; "Transaction Date" comes first in the list, so the other is ignored.
        report = self.check_text("Posted Date,Transaction Date,Description,Amount\n"
                                 "2026-11-03,2026-11-02,RENT,-100\n")
        self.assertEqual(report["transactions"][0]["date"], "2026-11-02")
        self.assertEqual(report["ignored_columns"], ["Posted Date"])

    def test_money_in_and_money_out_columns(self):
        report = self.check_text("Date,Description,Debit,Credit\n"
                                 "2026-11-02,RENT,1200.00,\n"
                                 "2026-11-03,CARD SALES,,\"$1,500.25\"\n"
                                 "2026-11-04,BANK FEE,-5.00,0.00\n"        # a minus sign is ignored
                                 "2026-11-05,NOTHING HERE,,\n"
                                 "2026-11-06,TYPO,abc,\n"
                                 "2026-11-07,EVENS OUT,10,10\n")
        amounts = [transaction["amount"] for transaction in report["transactions"]]
        self.assertEqual(amounts, [-1200.0, 1500.25, -5.0])
        problems = [(item["row"], item["problems"], item["values"]["amount"])
                    for item in report["problem_rows"]]
        self.assertEqual(problems, [
            (5, ["missing amount"], "in (blank), out (blank)"),
            (6, ["amount is not a number"], "in (blank), out abc"),
            (7, ["zero amount"], "in 10, out 10"),
        ])
        self.assertEqual((report["total_in"], report["total_out"]), (1500.25, 1205.0))

    def test_withdrawals_and_deposits_with_only_one_side(self):
        report = self.check_text("Posting Date,Memo,Withdrawals\n2026-11-02,RENT,800\n")
        self.assertEqual(report["transactions"][0]["amount"], -800.0)

    def test_an_amount_column_wins_over_debit_and_credit(self):
        report = self.check_text("Date,Description,Amount,Debit,Credit\n"
                                 "2026-11-02,RENT,-100,100,\n")
        self.assertEqual(report["transactions"][0]["amount"], -100.0)
        self.assertEqual(report["ignored_columns"], ["Debit", "Credit"])

    def test_guess_columns(self):
        positions, repeated = importer.guess_columns(
            ["Posting Date", "Details", "Memo", "Withdrawals", "Deposits", "Balance"])
        self.assertEqual(positions, {"date": 0, "description": 2, "money_out": 3, "money_in": 4})
        self.assertEqual(repeated, {})
        positions, repeated = importer.guess_columns(["Date", "Amount", "amount"])
        self.assertEqual((positions, repeated), ({"date": 0, "amount": 1}, {"amount": "amount"}))

    def test_columns_chosen_by_hand(self):
        path = self.write_file("When,What,How much,Who,Notes\n"
                               "2026-11-02,RENT,-1500,Oak Street,paid\n")
        with self.assertRaises(importer.ImportFileError):
            importer.check_file(path, [])                     # nothing matches by name
        report = importer.check_file(path, [], columns={"date": 0, "description": 1,
                                                        "amount": 2, "counterparty": 3})
        transaction = report["transactions"][0]
        self.assertEqual((transaction["amount"], transaction["counterparty"]),
                         (-1500.0, "Oak Street"))
        self.assertEqual(report["ignored_columns"], ["Notes"])
        self.assertTrue(report["columns_chosen"])
        self.assertIn("; columns chosen: date = When, description = What, amount = How much, "
                      "counterparty = Who", importer.describe_import(report))

    def test_problems_with_chosen_columns(self):
        cases = [
            ({"amount": 2}, ["Choose the column that holds the date.",
                             "Choose the column that holds the description."]),
            ({"date": 0, "description": 1},
             ["Choose an Amount column, or Money in and Money out columns."]),
            ({"date": 0, "description": 1, "amount": 2, "money_out": 3},
             ["Choose either one Amount column or Money in and Money out columns, not both."]),
            ({"date": 0, "description": 0, "amount": 2}, ["Each column can only be used once."]),
            ({"date": 0, "description": 1, "amount": 9}, ["A chosen column isn't in this file."]),
        ]
        for columns, problems in cases:
            with self.subTest(columns=columns):
                self.assertEqual(importer.column_problems(columns, 5), problems)
        path = self.write_file("a,b,c,d,e\n2026-11-02,RENT,-1,x,y\n")
        with self.assertRaises(importer.ImportFileError) as caught:
            importer.check_file(path, [], columns={"amount": 2})
        self.assertIn("Choose the column that holds the date.", str(caught.exception))

    def test_money_out_shown_as_positive(self):
        # A credit card file: purchases are positive, a payment to the card is negative.
        path = self.write_file("Date,Description,Amount\n"
                               "2026-11-02,OFFICE DEPOT,45.00\n"
                               "2026-11-03,PAYMENT THANK YOU,-100.00\n")
        report = importer.check_file(path, [], money_out_positive=True)
        self.assertEqual([t["amount"] for t in report["transactions"]], [-45.0, 100.0])
        self.assertIn("money out was shown as positive", importer.describe_import(report))

    def test_preview(self):
        path = self.write_file(" Date ,Memo,Amount\n2026-11-02,RENT,-1\n\n2026-11-03,FEE,-2\n"
                               "2026-11-04,X,-3\n2026-11-05,Y,-4\n")
        header, rows = importer.read_preview(path)
        self.assertEqual(header, ["Date", "Memo", "Amount"])
        self.assertEqual(rows, [["2026-11-02", "RENT", "-1"], ["2026-11-03", "FEE", "-2"],
                                ["2026-11-04", "X", "-3"]])


class TestExampleFile(ImporterTestCase):
    """The example of a good file that the windowed app shows and can save."""

    def test_example_rows_come_from_the_sample_coffee_shop(self):
        header, rows = importer.example_rows()
        self.assertEqual(header, ["date", "description", "amount", "counterparty"])
        self.assertEqual(len(rows), importer.EXAMPLE_ROW_COUNT)
        # The first two rows of sample_data/riverbend_coffee_transactions.csv.
        self.assertEqual(rows[0], ["2025-06-01", "SQUARE DEPOSIT", "1540.65", ""])
        self.assertEqual(rows[1], ["2025-06-01", "RENT - MILLRACE PROPERTIES LLC", "-4800.00",
                                   "Millrace Properties LLC"])
        # It shows both money in (positive) and money out (negative).
        amounts = [float(row[2]) for row in rows]
        self.assertTrue(any(amount > 0 for amount in amounts))
        self.assertTrue(any(amount < 0 for amount in amounts))

    def test_saved_example_file_imports_cleanly(self):
        destination = self.tmp / "CashPilot example.csv"
        self.assertEqual(importer.write_example_file(destination), importer.EXAMPLE_ROW_COUNT)
        # The csv module ends lines with \r\n, as Excel does.
        self.assertTrue(destination.read_bytes().startswith(
            b"date,description,amount,counterparty\r\n2025-06-01,SQUARE DEPOSIT,1540.65,\r\n"))
        report = importer.check_file(destination, [])
        self.assertEqual((report["rows_read"], len(report["transactions"]), report["skipped"],
                          report["duplicates"]), (importer.EXAMPLE_ROW_COUNT,
                                                  importer.EXAMPLE_ROW_COUNT, 0, 0))
        self.assertEqual(report["ignored_columns"], [])
        self.assertEqual(report["transactions"][1]["counterparty"], "Millrace Properties LLC")

    def test_a_missing_or_different_sample_file(self):
        with self.assertRaises(importer.ImportFileError) as context:
            importer.example_rows(self.tmp / "missing.csv")
        self.assertIn("File not found", str(context.exception))
        no_names = self.write_file("date,description,amount\n2026-11-02,RENT,-100\n")
        with self.assertRaises(importer.ImportFileError) as context:
            importer.write_example_file(self.tmp / "example.csv", source=no_names)
        self.assertEqual(str(context.exception), "bank.csv has no 'counterparty' column.")
        self.assertFalse((self.tmp / "example.csv").exists())     # nothing half-written


class TestDuplicatesAndSaving(ImporterTestCase):

    def test_same_transaction_in_either_date_format_is_a_duplicate(self):
        report = self.check_text(HEADER + "2026-11-02,RENT,-100,\n11/02/2026,RENT,-100.00,\n")
        self.assertEqual(len(report["transactions"]), 1)
        self.assertEqual(report["duplicates"], 1)

    def test_different_amount_or_date_is_not_a_duplicate(self):
        report = self.check_text(HEADER + "2026-11-02,RENT,-100,\n2026-11-02,RENT,-101,\n"
                                          "2026-11-03,RENT,-100,\n")
        self.assertEqual(len(report["transactions"]), 3)
        self.assertEqual(report["duplicates"], 0)

    def test_importing_the_same_file_twice_adds_nothing(self):
        first = importer.check_file(MALFORMED_FILE, storage.load_transactions(self.folder))
        self.assertEqual(importer.save_import(self.folder, first), 5)

        again = importer.check_file(MALFORMED_FILE, storage.load_transactions(self.folder))
        self.assertEqual(again["transactions"], [])
        self.assertEqual(again["duplicates"], 6)      # the 5 saved rows + the repeated row 9
        self.assertEqual(importer.save_import(self.folder, again), 0)
        self.assertEqual(len(storage.load_transactions(self.folder)), 5)

        log = storage.read_audit_log(self.folder)     # only the real import is logged
        self.assertEqual([entry["action"] for entry in log], ["import"])
        self.assertIn("Imported 5 of 11 rows from malformed_transactions.csv", log[0]["details"])
        self.assertIn("with problems: 5, duplicates: 1", log[0]["details"])

    def test_saved_transactions_stay_in_date_order(self):
        importer.save_import(self.folder, self.check_text(HEADER + "2026-11-20,RENT,-100,\n"))
        older = self.check_text(HEADER + "2026-10-20,RENT,-100,\n",
                                existing=storage.load_transactions(self.folder))
        importer.save_import(self.folder, older)
        dates = [t["date"] for t in storage.load_transactions(self.folder)]
        self.assertEqual(dates, ["2026-10-20", "2026-11-20"])

    def test_saved_values_load_back_the_same(self):
        report = importer.check_file(MALFORMED_FILE, [])
        importer.save_import(self.folder, report)
        self.assertEqual(storage.load_transactions(self.folder), report["transactions"])


class TestImportWithOwnRules(ImporterTestCase):

    def test_saved_rule_is_used_on_the_next_import(self):
        template = prof.load_template("coffee_shop")
        categorizer.create_rule(self.folder, "VENMO", "Marketing", template)
        report = self.check_text(HEADER + "2026-12-03,VENMO PAYMENT 555,-40,\n"
                                          "2026-12-04,SYSCO FOODS,-200,\n"
                                          "2026-12-05,MYSTERY SHOP,-5,\n",
                                 rules=categorizer.all_rules(self.folder, template))
        self.assertEqual([t["category"] for t in report["transactions"]],
                         ["Marketing", "Ingredients & Supplies", "Uncategorized"])
        self.assertEqual((report["categorized"], report["uncategorized"]), (2, 1))


class TestSampleBusinesses(ImporterTestCase):
    """Loading a sample business imports its whole transactions file."""

    def test_every_sample_loads_all_its_transactions(self):
        expected_totals = json.loads(EXPECTED_TOTALS_FILE.read_text(encoding="utf-8"))
        businesses_dir = self.tmp / "businesses"
        for slug in prof.SAMPLE_SLUGS:
            with self.subTest(sample=slug):
                expected = expected_totals[slug]
                folder = prof.load_sample_business(slug, businesses_dir)
                transactions = storage.load_transactions(folder)
                amounts = [t["amount"] for t in transactions]

                self.assertEqual(len(transactions), expected["rows"])
                self.assertEqual(transactions[0]["date"], expected["first_date"])
                self.assertEqual(transactions[-1]["date"], expected["last_date"])
                self.assertAlmostEqual(sum(a for a in amounts if a > 0), expected["total_in"], 2)
                self.assertAlmostEqual(sum(a for a in amounts if a < 0), expected["total_out"], 2)
                # Opening cash plus every transaction gives the generator's ending cash.
                opening_cash = prof.load_profile(folder)["opening_cash"]
                self.assertAlmostEqual(opening_cash + sum(amounts), expected["ending_cash"], 2)

                left = [t for t in transactions if t["category"] == categorizer.UNCATEGORIZED]
                self.assertEqual(len(left), EXPECTED_UNCATEGORIZED[slug])

                log = storage.read_audit_log(folder)
                self.assertEqual(len(log), 1)
                self.assertIn(f"{expected['rows']:,} transactions", log[0]["details"])

    def test_damaged_sample_file_leaves_nothing_half_loaded(self):
        businesses_dir = self.tmp / "businesses"
        missing_dir = self.tmp / "no_sample_files"
        missing_dir.mkdir()
        bad_dir = self.tmp / "bad_sample_files"
        bad_dir.mkdir()
        (bad_dir / "nimbus_labs_transactions.csv").write_text(HEADER + "2026-11-02,RENT,abc,\n",
                                                               encoding="utf-8")
        for data_dir, message in ((missing_dir, "File not found"),
                                  (bad_dir, "1 row(s) in the file had problems")):
            with self.subTest(problem=message):
                with self.assertRaises(prof.ProfileError) as context:
                    prof.load_sample_business("nimbus_labs", businesses_dir,
                                              sample_data_dir=data_dir)
                self.assertIn(message, str(context.exception))
                self.assertFalse(prof.sample_is_loaded("nimbus_labs", businesses_dir))


if __name__ == "__main__":
    unittest.main()

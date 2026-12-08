"""
Tests for the windowed app (app.py and the gui/ package): the start screen,
the 3-question setup, samples, the home screen, the menu, and error handling.

The tests build the real windows but keep them hidden, click buttons with
.invoke(), and read the text on screen. Pop-up messages are replaced with
lists that record what would have been shown. Every test uses a temporary
businesses folder, so your own businesses are never touched.

If the computer has no screen (for example, a server), these tests are skipped.

Run all tests with:   python -m unittest discover tests
"""

import json
import subprocess
import sys
import tempfile
import tkinter as tk
import unittest
from datetime import date
from pathlib import Path
from tkinter import ttk
from unittest import mock

import app
from cashpilot import (categorizer, decisions, forecast, glossary, importer, insights, profile,
                       risk, scenarios, statements, storage)
from cashpilot.profile import ProfileError
from cashpilot.storage import StorageError
from gui import (activity_page, afford_page, attention_page, cash_page, check_in_page,
                 decision_lab, home_page, import_page, performance_page, settings_page,
                 share_page, start_page, transactions_page, what_if_page, widgets)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ANSWER_KEY = json.loads((PROJECT_ROOT / "sample_data" / "expected_totals.json").read_text())


def setUpModule():
    """Skip every test here if a window can't be made (no screen)."""
    try:
        tk.Tk().destroy()
    except tk.TclError as error:
        raise unittest.SkipTest(f"No screen for windows here: {error}")


def all_widgets(widget):
    """A widget and everything inside it."""
    found = [widget]
    for child in widget.winfo_children():
        found += all_widgets(child)
    return found


def texts(widget):
    """Every piece of text shown inside a widget (labels and buttons)."""
    shown = []
    for item in all_widgets(widget):
        try:
            text = item.cget("text")
        except tk.TclError:          # frames and canvases have no text
            continue
        if text:
            shown.append(str(text))
    return shown


def buttons(widget, text):
    """Every button inside a widget with exactly this text."""
    return [item for item in all_widgets(widget)
            if isinstance(item, (ttk.Button, tk.Button)) and item.cget("text") == text]


class WindowTest(unittest.TestCase):
    """Builds a hidden CashPilot window with a temporary businesses folder."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.businesses = Path(temp.name)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.app = app.CashPilotApp(self.root, self.businesses)
        self.errors, self.infos = [], []
        self.answer = None
        self.app.show_error = lambda heading, message: self.errors.append((heading, message))
        self.app.show_info = lambda heading, message: self.infos.append((heading, message))
        self.app.ask_choice = lambda heading, message, options: self.answer

    def shown(self):
        return texts(self.root)

    def click(self, text, index=0):
        buttons(self.root, text)[index].invoke()

    def start(self):
        """The start screen's page object (to fill in the setup form)."""
        return self.app.frame.winfo_children()[0]


class TestStartScreen(WindowTest):

    def test_purpose_user_and_disclaimer(self):
        shown = self.shown()
        for text in (start_page.PURPOSE, start_page.INTENDED_USER, app.DISCLAIMER):
            self.assertIn(text, shown)
        for sample in ("Riverbend Coffee Co.", "Nimbus Labs", "Brightpath Agency"):
            self.assertEqual(len(buttons(self.root, sample)), 1)
        self.assertTrue(any(text.startswith("No businesses saved yet.") for text in shown))

    def test_setup_examples(self):
        shown = self.shown()
        for text in ("1. Business name", start_page.NAME_EXAMPLE, "3. Today's bank balance",
                     start_page.BALANCE_NOTE):
            self.assertIn(text, shown)
        # Both ways of typing the balance in the example are accepted.
        for typed in ("12500", "$12,500.00"):
            new = start_page.build_new_profile("Corner Cafe", "coffee_shop", typed,
                                               date(2026, 12, 8), self.businesses)
            self.assertEqual(new["opening_cash"], 12500.0)

    def test_disclaimer_matches_the_reports(self):
        from cashpilot import reports      # imported here: the chart libraries load slowly
        self.assertEqual(app.DISCLAIMER, reports.DISCLAIMER)

    def test_three_answers_make_a_profile(self):
        new = start_page.build_new_profile(" Corner Bakery ", "coffee_shop", "$12,500.50",
                                           date(2026, 12, 3), self.businesses)
        targets = profile.load_template("coffee_shop")["default_targets"]
        self.assertEqual(new["business_name"], "Corner Bakery")
        self.assertEqual((new["opening_cash"], new["opening_cash_date"]), (12500.5, "2026-12-03"))
        self.assertEqual(new["target_gross_margin_pct"], targets["target_gross_margin_pct"])
        self.assertEqual(new["target_net_margin_pct"], targets["target_net_margin_pct"])
        self.assertEqual((new["loans"], new["settings"], new["is_sample"]), ([], {}, False))

    def test_every_problem_is_listed_at_once(self):
        cases = [
            ("", "abc", ["Business name can't be blank.",
                         "Today's bank balance must be a number, like 12500 or $12,500.00."]),
            ("Corner Bakery", "  ", ["Enter today's bank balance (0 if the account is empty)."]),
            ("Corner Bakery", "-5", ["Today's bank balance can't be below $0."]),
        ]
        for name, balance, problems in cases:
            with self.subTest(name=name, balance=balance):
                with self.assertRaises(ProfileError) as caught:
                    start_page.build_new_profile(name, "coffee_shop", balance, date(2026, 12, 3),
                                                 self.businesses)
                self.assertEqual(caught.exception.problems, problems)

    def test_create_a_business_from_the_form(self):
        form = self.start()
        form.name.set("Corner Bakery")
        form.template_name.set("Service business / agency")
        form.balance.set("12500")
        self.click("Create my business")

        folder = storage.business_folder("corner_bakery", self.businesses)
        saved = profile.load_profile(folder)
        self.assertEqual((saved["template_id"], saved["opening_cash"]), ("service_agency", 12500))
        self.assertEqual(saved["opening_cash_date"], date.today().isoformat())
        self.assertEqual([row["action"] for row in storage.read_audit_log(folder)],
                         ["business_created"])
        self.assertEqual((self.app.current_page, self.root.title()),
                         ("home", "CashPilot - Corner Bakery"))
        shown = self.shown()
        self.assertIn("$12,500 in the bank.", shown)
        self.assertEqual(shown.count("Not enough data yet."), 3)
        self.assertTrue(any(text.startswith("Import your bank transactions") for text in shown))
        self.assertEqual(self.errors, [])

    def test_form_problems_are_shown_and_nothing_is_saved(self):
        form = self.start()
        form.name.set("")
        form.balance.set("-5")
        self.click("Create my business")
        self.assertEqual(self.errors, [("Please check your answers",
                                        "Business name can't be blank.\n"
                                        "Today's bank balance can't be below $0.")])
        self.assertEqual(list(self.businesses.iterdir()), [])
        self.assertEqual(self.app.current_page, "start")

    def test_a_name_already_in_use(self):
        profile.create_business(profile.new_profile("Corner Bakery", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.show_start()
        form = self.start()
        form.name.set("corner bakery")
        form.balance.set("100")
        self.click("Create my business")
        self.assertIn("already exists", self.errors[0][1])

    def test_open_a_saved_business(self):
        profile.create_business(profile.new_profile("Corner Bakery", "coffee_shop", 2500,
                                                    "2026-12-01"), self.businesses)
        self.app.show_start()
        self.assertIn("Corner Bakery", self.start().saved_list.get(0, "end"))
        self.click("Open")
        self.assertEqual(self.app.current_page, "home")
        self.assertIn("$2,500 in the bank.", self.shown())

    def test_a_damaged_profile_gets_a_message(self):
        folder = self.businesses / "broken"
        folder.mkdir()
        (folder / storage.PROFILE_FILE).write_text("{ not json")
        self.app.show_start()
        self.assertIn("broken (can't read profile)", self.start().saved_list.get(0, "end"))
        self.click("Open")
        self.assertEqual(self.errors[0][0], "File problem")
        self.assertIn("profile.json is damaged", self.errors[0][1])
        self.assertEqual(self.app.current_page, "start")


class TestSamplesAndHome(WindowTest):

    def test_load_a_sample_and_see_its_home_screen(self):
        self.click("Nimbus Labs")
        self.assertEqual((self.app.current_page, self.root.title()),
                         ("home", "CashPilot - Nimbus Labs"))
        shown = self.shown()
        self.assertIn("SIMULATED SAMPLE DATA", shown)
        self.assertIn("1. Low runway: about 5.0 months of cash left", shown)
        # Every card's answer is on screen, exactly as insights.py worded it.
        data = app.load_business_data(self.app.folder)
        for card in insights.health_cards(data["profile"], data["transactions"], data["types"],
                                          data["budget"], data["settings"], data["open_flags"]):
            self.assertIn(card["title"], shown)
            self.assertIn(card["headline"], shown)
            self.assertIn(card["detail"], shown)
            self.assertIn(widgets.LEVELS[card["level"]][0], shown)    # the level as a word

    def test_data_range_line(self):
        self.click("Riverbend Coffee Co.")
        key = ANSWER_KEY["riverbend_coffee"]
        self.assertIn(f"{key['rows']:,} transactions from {key['first_date']} to "
                      f"{key['last_date']}. Figures are for Nov 2026, the latest complete month.",
                      self.shown())
        self.assertEqual(home_page.data_range_text({"transactions": []}), "No transactions yet.")

    def test_a_sample_that_is_already_loaded(self):
        self.click("Riverbend Coffee Co.")
        folder = self.app.folder
        storage.append_audit(folder, "settings_changed", "a change to the sample")
        for answer, page, changes_kept in ((None, "start", 2), ("open", "home", 2),
                                           ("reset", "home", 1)):
            with self.subTest(answer=answer):
                if self.app.folder is not None:          # back to the start screen first
                    self.click("Switch business")
                self.answer = answer
                self.click("Riverbend Coffee Co.")
                self.assertEqual(self.app.current_page, page)
                self.assertEqual(len(storage.read_audit_log(folder)), changes_kept)

    def test_the_menu_has_every_core_feature(self):
        """The owner's condition: every core feature has a page in the window."""
        self.click("Brightpath Agency")
        keys = [key for key, _label, _page_class in app.PAGES]
        for feature_page in ("import", "transactions", "performance", "cash", "attention",
                             "afford", "what_if", "share", "activity", "settings", "check_in"):
            self.assertIn(feature_page, keys)
        for _key, label, _page_class in app.PAGES:
            self.assertEqual(len(buttons(self.root, label)), 1, label)

    def test_every_page_opens(self):
        """Every menu item opens its own page for a sample (no "File problem", no error)."""
        self.click("Brightpath Agency")
        for key, label, page_class in app.PAGES:
            with self.subTest(page=key):
                self.click(label)
                self.assertEqual(self.app.current_page, key)
                self.assertIsInstance(self.app.content.winfo_children()[0], page_class)
                self.assertEqual(self.app.menu_buttons[key].cget("style"),
                                 "Current.Sidebar.TButton")
        self.assertEqual(self.errors, [])
        self.click("Home")
        self.assertEqual(self.app.current_page, "home")

    def test_home_buttons_open_their_pages(self):
        self.click("Nimbus Labs")
        for button_text, page in (("See the cash forecast", "cash"),
                                  ("See how you're doing", "performance"),
                                  ("See the budget", "performance"),    # the budget is there
                                  ("See the list", "attention"),
                                  ("Look now", "attention"),
                                  ("Make a report", "share")):
            with self.subTest(button=button_text):
                self.click("Home")
                self.click(button_text)
                self.assertEqual(self.app.current_page, page)

    def test_whats_this_explains_the_terms(self):
        self.click("Nimbus Labs")
        self.click("What's this?")           # the first card: Will I run out of cash?
        heading, message = self.infos[0]
        self.assertEqual(heading, "What's this?")
        for key in home_page.CARD_TERMS["cash"]:
            self.assertIn(glossary.explain(key), message)
        self.assertTrue(message.startswith("Runway\n"))

    def test_switch_business(self):
        self.click("Nimbus Labs")
        self.click("Switch business")
        self.assertEqual((self.app.current_page, self.app.folder), ("start", None))
        self.assertIn("Nimbus Labs  (sample)", self.start().saved_list.get(0, "end"))


class TestOpeningAndErrors(WindowTest):

    def test_opening_runs_the_rules_on_uncategorized_transactions(self):
        folder = profile.create_business(profile.new_profile("Corner Bakery", "coffee_shop", 0,
                                                             "2026-10-31"), self.businesses)
        storage.save_transactions(folder, [{
            "date": "2026-11-02", "description": "SYSCO FOOD SERVICES", "amount": -250.0,
            "counterparty": "", "account": "", "category": "Uncategorized"}])
        self.app.open_business(folder)
        self.assertEqual(storage.load_transactions(folder)[0]["category"],
                         "Ingredients & Supplies")
        self.assertIn("category_assigned",
                      [row["action"] for row in storage.read_audit_log(folder)])

    def test_a_damaged_file_is_explained_on_the_page(self):
        self.click("Nimbus Labs")
        (self.app.folder / storage.BUDGET_FILE).write_text("{ not json")
        self.click("Home")
        shown = self.shown()
        self.assertIn("File problem", shown)
        self.assertIn("budget.json is damaged and can't be read (problem on line 1).", shown)
        self.click("Switch business")           # the rest of the app still works
        self.assertEqual(self.app.current_page, "start")

    def test_friendly_messages(self):
        self.assertEqual(app.friendly_message(ProfileError(["First.", "Second."])),
                         ("That couldn't be saved", "First.\nSecond."))
        self.assertEqual(app.friendly_message(StorageError("x.json is damaged.")),
                         ("File problem", "x.json is damaged."))
        self.assertIsNone(app.friendly_message(ValueError("a bug")))

    def test_errors_after_a_click_never_crash(self):
        def save_something():
            raise ProfileError("Opening cash must be $0 or more.")
        ttk.Button(self.root, text="Try it", command=save_something).invoke()
        self.assertEqual(self.errors, [("That couldn't be saved",
                                        "Opening cash must be $0 or more.")])

    def test_unexpected_errors_are_logged(self):
        ttk.Button(self.root, text="Try it", command=lambda: 1 / 0).invoke()
        heading, message = self.errors[0]
        self.assertEqual(heading, "Something went wrong")
        self.assertIn("Your saved data wasn't changed by it.", message)
        log = (self.businesses / app.ERROR_LOG_NAME).read_text()
        self.assertIn("(windowed app)", log)
        self.assertIn("ZeroDivisionError", log)


BANK_FILE = ("Posting Date,Memo,Withdrawals,Deposits,Balance\n"
             "11/02/2026,SQUARE DEPOSIT,,1523.40,5000\n"
             "11/03/2026,SYSCO FOOD SERVICES,412.18,,4588\n"
             "11/04/2026,MYSTERY CHARGE,25.00,,4563\n"
             "11/05/2026,BROKEN ROW,abc,,4500\n")


class TestImportPage(WindowTest):
    """Import a bank file in the window: choose it, match columns, check, save."""

    def setUp(self):
        super().setUp()
        self.folder = profile.create_business(
            profile.new_profile("Corner Cafe", "coffee_shop", 1000, "2026-10-31"),
            self.businesses)
        self.app.open_business(self.folder)
        self.click("Import a bank file")

    def choose(self, name, text):
        """Pick a file (written into the temporary folder) with the file picker."""
        path = self.businesses / name
        path.write_text(text)
        self.app.ask_open_file = lambda: str(path)
        self.click("Choose a CSV file...")
        return self.app.content.winfo_children()[0]          # the Import page

    def test_a_bank_style_file(self):
        page = self.choose("bank_export.csv", BANK_FILE)
        self.assertEqual({field: choice.get() for field, choice in page.choices.items()}, {
            "date": "Posting Date", "description": "Memo", "amount": import_page.NOT_USED,
            "money_in": "Deposits", "money_out": "Withdrawals",
            "counterparty": import_page.NOT_USED, "account": import_page.NOT_USED})
        self.assertEqual(page.examples["money_out"].cget("text"), "e.g. 412.18")
        self.click("Check the file")
        shown = self.shown()
        for line in ("Ready to import: 3", "Money in: $1,523.40", "Money out: $437.18",
                     "Categorized by your rules: 2. Left to sort: 1.",
                     "    1 row: amount is not a number", "Columns not used: Balance",
                     'Row 5: amount is not a number. In the file: date "11/05/2026", '
                     'description "BROKEN ROW", money in (blank), out abc.'):
            self.assertIn(line, shown)
        self.assertEqual(storage.load_transactions(self.folder), [])     # nothing saved yet

        self.click("Import 3 new transactions")
        saved = [(t["date"], t["amount"], t["category"])
                 for t in storage.load_transactions(self.folder)]
        self.assertEqual(saved, [("2026-11-02", 1523.4, "Card Sales"),
                                 ("2026-11-03", -412.18, "Ingredients & Supplies"),
                                 ("2026-11-04", -25.0, "Uncategorized")])
        log = storage.read_audit_log(self.folder)[-1]
        self.assertEqual(log["action"], "import")
        self.assertIn("columns chosen: date = Posting Date, description = Memo", log["details"])
        self.assertIn("Saved 3 transactions from bank_export.csv.", self.shown())
        self.click("Sort them now")
        self.assertEqual(self.app.current_page, "transactions")

    def test_columns_chosen_by_hand(self):
        page = self.choose("odd_names.csv", "When,What,How much\n2026-11-02,RENT,-1500\n")
        self.assertEqual(page.choices["date"].get(), import_page.NOT_USED)
        self.click("Check the file")
        self.assertEqual(self.errors, [("Please check the columns",
                                        "Choose the column that holds the date.\n"
                                        "Choose the column that holds the description.\n"
                                        "Choose an Amount column, or Money in and Money out "
                                        "columns.")])
        self.assertIsNone(page.report)
        page.choices["date"].set("When")
        page.choices["description"].set("What")
        page.choices["amount"].set("How much")
        self.assertEqual(page.examples["amount"].cget("text"), "e.g. -1500")
        self.click("Check the file")
        self.click("Import 1 new transaction")
        self.assertEqual(storage.load_transactions(self.folder)[0]["amount"], -1500.0)

    def test_money_out_shown_as_positive(self):
        page = self.choose("card.csv", "Date,Description,Amount\n2026-11-02,OFFICE DEPOT,45\n")
        page.money_out_positive.set(True)
        self.click("Check the file")
        self.assertEqual(page.report["transactions"][0]["amount"], -45.0)

    def test_importing_the_same_file_again_adds_nothing(self):
        self.choose("bank_export.csv", BANK_FILE)
        self.click("Check the file")
        self.click("Import 3 new transactions")
        self.choose("bank_export.csv", BANK_FILE)
        self.click("Check the file")
        shown = self.shown()
        self.assertIn("    3 already saved, or repeated in this file", shown)
        self.assertIn("Nothing new to import, so there's nothing to save.", shown)
        self.assertEqual(buttons(self.root, "Import 0 new transactions"), [])
        self.assertEqual(len(storage.load_transactions(self.folder)), 3)

    def test_the_malformed_sample_file(self):
        self.app.ask_open_file = lambda: str(storage.SAMPLE_DATA_DIR /
                                             "malformed_transactions.csv")
        self.click("Choose a CSV file...")
        self.click("Check the file")
        shown = self.shown()
        self.assertIn("Ready to import: 5", shown)
        self.assertTrue(any(text.startswith("Row 4: amount is not a number.")
                            and 'description "GUSTO PAYROLL", amount "abc".' in text
                            for text in shown))

    def test_cancelled_picker_and_a_file_that_isnt_csv(self):
        page = self.app.content.winfo_children()[0]
        self.app.ask_open_file = lambda: ""
        self.click("Choose a CSV file...")
        self.assertEqual((page.path, self.errors), (None, []))
        notes = self.businesses / "notes.txt"
        notes.write_text("hello")
        self.app.ask_open_file = lambda: str(notes)
        self.click("Choose a CSV file...")
        self.assertEqual(self.errors[0][0], "That file couldn't be imported")
        self.assertIn("notes.txt is not a .csv file", self.errors[0][1])

    def page(self):
        return self.app.content.winfo_children()[0]

    def test_the_example_for_a_new_business(self):
        page = self.page()
        self.assertTrue(page.example_shown)           # no transactions yet, so it's open
        shown = self.shown()
        for text in [import_page.EXAMPLE_HEADING, import_page.EXAMPLE_INTRO, "Hide example",
                     "Save an example file...", import_page.EXAMPLE_SAVE_NOTE]:
            self.assertIn(text, shown)
        for rule in import_page.EXAMPLE_RULES:
            self.assertIn(f"•  {rule}", shown)
        # The table: row numbers, the column names in row 1, then the sample's first rows.
        cells = texts(page.example_table)
        self.assertEqual(cells[:5], ["1", "date", "description", "amount", "counterparty"])
        # (texts() leaves out blank cells, like the deposit's empty counterparty.)
        self.assertEqual(cells[5:15], ["2", "2025-06-01", "SQUARE DEPOSIT", "1540.65",
                                       "3", "2025-06-01", "RENT - MILLRACE PROPERTIES LLC",
                                       "-4800.00", "Millrace Properties LLC", "4"])
        self.assertIn(str(importer.EXAMPLE_ROW_COUNT + 1), cells)       # the last row number
        self.assertNotIn(str(importer.EXAMPLE_ROW_COUNT + 2), cells)
        self.click("Hide example")
        self.assertEqual((page.example_shown, page.example_body.winfo_manager()), (False, ""))
        self.click("Show example")
        self.assertEqual(page.example_body.winfo_manager(), "pack")

    def test_choosing_a_file_closes_the_example(self):
        page = self.choose("bank_export.csv", BANK_FILE)
        self.assertFalse(page.example_shown)
        self.assertEqual(len(buttons(self.root, "Show example")), 1)

    def test_closed_once_there_are_transactions(self):
        self.answer = "open"
        self.app.show_start()
        self.app.open_sample("riverbend_coffee")
        self.click("Import a bank file")
        page = self.page()
        self.assertEqual((page.example_shown, page.example_body.winfo_manager()), (False, ""))
        self.click("Show example")
        self.assertEqual((page.example_shown, page.example_body.winfo_manager()), (True, "pack"))

    def test_saving_the_example_file_then_importing_it(self):
        page = self.page()
        page.ask_save_file = lambda: ""                # the owner closed the save dialog
        self.click("Save an example file...")
        self.assertEqual(self.errors, [])
        destination = self.businesses / "My example.csv"
        page.ask_save_file = lambda: str(destination)
        self.click("Save an example file...")
        self.assertIn(f"Saved My example.csv (8 example rows) in {self.businesses}.",
                      self.shown())
        self.choose("My example.csv", destination.read_text(encoding="utf-8"))
        self.click("Check the file")
        self.assertIn("Ready to import: 8", self.shown())
        self.assertIn("Skipped: 0", self.shown())

    def test_example_file_problems(self):
        page = self.page()
        page.ask_save_file = lambda: str(self.businesses / "no such folder" / "example.csv")
        self.click("Save an example file...")
        self.assertEqual(self.errors, [("The example file couldn't be saved",
                                        "example.csv: No such file or directory.")])
        with mock.patch.object(import_page.importer, "example_rows",
                               side_effect=import_page.ImportFileError("x.csv is empty.")):
            self.click("Home")
            self.click("Import a bank file")
        self.assertIn("The example couldn't be shown: x.csv is empty. See the README's section "
                      "on bank files.", self.shown())
        self.assertEqual(buttons(self.root, "Save an example file..."), [])

    def test_home_buttons_lead_here(self):
        for button_text in ("Import", "Import a bank file"):
            with self.subTest(button=button_text):
                self.click("Home")
                self.click(button_text)
                self.assertEqual(self.app.current_page, "import")
                self.assertEqual(len(buttons(self.root, "Choose a CSV file...")), 1)


class TestTransactionsPage(WindowTest):
    """Sort uncategorized transactions and change any category (Riverbend has 6 planted ones)."""

    def setUp(self):
        super().setUp()
        self.click("Riverbend Coffee Co.")
        self.click("Transactions")

    def page(self):
        return self.app.content.winfo_children()[0]

    def saved(self):
        return storage.load_transactions(self.app.folder)

    def category_of(self, description):
        return [t["category"] for t in self.saved() if t["description"] == description]

    def label(self, name):
        """The drop-down text for a category, e.g. "Rent (operating expense)"."""
        return next(text for text in self.page().labels if text.startswith(name + " ("))

    def uncategorized_count(self):
        return len([t for t in self.saved() if t["category"] == categorizer.UNCATEGORIZED])

    def test_the_tabs_and_groups(self):
        page = self.page()
        self.assertEqual([page.notebook.tab(i, "text") for i in range(2)],
                         ["To sort (6)", "All transactions (1,315)"])
        self.assertEqual(page.group_list.get(0, "end"),
                         ("MOBILE CHECK DEPOSIT (1)", "CHECK (1)", "AMZN MKTP (3)",
                          "VENMO PAYMENT (1)"))
        page.select_group(2)
        self.assertEqual(page.rule_keyword.get(), "AMZN MKTP")
        self.assertIn("3 transactions, out $293.50, 2026-09-08 to 2026-11-18", self.shown())
        self.assertEqual(len(buttons(self.root, "Sort 3 transactions")), 1)

    def test_sort_a_group_and_save_a_rule(self):
        self.page().select_group(2)
        self.page().sort_category.set(self.label("Packaging & Disposables"))
        self.click("Sort 3 transactions")
        amazon = [t["category"] for t in self.saved() if t["description"].startswith("AMZN")]
        self.assertEqual(amazon, ["Packaging & Disposables"] * 3)
        self.assertEqual(categorizer.load_custom_rules(self.app.folder),
                         [{"keyword": "AMZN MKTP", "category": "Packaging & Disposables"}])
        self.assertEqual(storage.read_audit_log(self.app.folder)[-1]["action"], "rule_created")
        shown = self.shown()
        self.assertIn("DONE", shown)
        self.assertIn('Sorted 3 transactions into Packaging & Disposables. Rule saved: future '
                      'transactions with "AMZN MKTP" get this category too.', shown)
        self.assertEqual(self.page().notebook.tab(0, "text"), "To sort (3)")

    def test_sort_without_a_rule(self):
        self.page().sort_category.set(self.label("Cash Deposits"))
        self.page().save_rule.set(False)
        self.click("Sort 1 transaction")
        self.assertEqual(self.uncategorized_count(), 5)
        self.assertEqual(categorizer.load_custom_rules(self.app.folder), [])
        self.assertIn("Sorted 1 transaction into Cash Deposits. No rule was saved.", self.shown())

    def sort_check_group(self, answer):
        """
        Sort the "CHECK 1047" group with the keyword "check", which would also
        sort "MOBILE CHECK DEPOSIT", so the owner is asked first; `answer` is
        their choice (None = Cancel).
        """
        self.page().select_group([g["key"] for g in self.page().groups].index("CHECK"))
        self.page().sort_category.set(self.label("Repairs & Maintenance"))
        self.page().rule_keyword.set("check")
        self.answer = answer
        self.click("Sort 1 transaction")

    def test_a_rule_that_reaches_further_is_checked_first(self):
        self.sort_check_group(None)                          # Cancel: nothing changes
        self.assertEqual(self.uncategorized_count(), 6)
        self.sort_check_group("rule")                        # both are sorted, rule saved
        self.assertEqual(self.uncategorized_count(), 4)
        self.assertEqual(self.category_of("MOBILE CHECK DEPOSIT"), ["Repairs & Maintenance"])
        self.assertEqual(categorizer.load_custom_rules(self.app.folder),
                         [{"keyword": "CHECK", "category": "Repairs & Maintenance"}])

    def test_or_go_on_without_the_rule(self):
        self.sort_check_group("no_rule")                     # only this group, no rule
        self.assertEqual(self.uncategorized_count(), 5)
        self.assertEqual(self.category_of("CHECK 1047"), ["Repairs & Maintenance"])
        self.assertEqual(self.category_of("MOBILE CHECK DEPOSIT"), [categorizer.UNCATEGORIZED])
        self.assertEqual(categorizer.load_custom_rules(self.app.folder), [])

    def test_the_reach_message(self):
        page = self.page()
        group = page.groups[[g["key"] for g in page.groups].index("CHECK")]
        reach = categorizer.keyword_reach("CHECK", group["transactions"], self.saved())
        text = transactions_page.reach_text("CHECK", reach)
        self.assertTrue(text.startswith('"CHECK" matches the transaction you chose.'))
        self.assertIn("It would also sort 1 other uncategorized transaction into this "
                      "category, such as: MOBILE CHECK DEPOSIT", text)
        self.assertTrue(text.endswith("Save the rule anyway?"))

    def test_problems_are_explained_and_nothing_is_saved(self):
        self.click("Sort 1 transaction")
        self.assertEqual(self.errors[-1][0], "Choose a category")
        self.page().sort_category.set(self.label("Cash Deposits"))
        self.page().rule_keyword.set("x")
        self.click("Sort 1 transaction")
        self.assertEqual(self.errors[-1], ("Please check the keyword",
                                           "A keyword needs at least 2 characters."))
        self.assertEqual(self.uncategorized_count(), 6)

    def test_search_filter_and_change_a_sorted_transaction(self):
        page = self.page()
        page.notebook.select(1)
        page.search.set("sysco")
        sysco = [t for t in self.saved() if "SYSCO" in t["description"].upper()
                 or "SYSCO" in t["counterparty"].upper()]
        self.assertEqual(page.showing.cget("text"), f"Showing {len(sysco):,} of 1,315")
        page.filter_category.set("Coffee Beans")
        self.assertEqual(page.table.get_children(), ())          # no SYSCO coffee beans yet
        page.filter_category.set(transactions_page.ALL_CATEGORIES)
        newest = page.table.get_children()[0]
        values = page.table.item(newest, "values")
        self.assertEqual(values[0], max(t["date"] for t in sysco))   # newest first
        page.table.selection_set(newest)
        page.suggest_keyword()
        self.assertEqual(page.change_keyword.get(), categorizer.group_key(values[1]))
        page.new_category.set(self.label("Coffee Beans"))
        self.click("Change category")
        self.assertEqual(self.category_of(values[1]), ["Coffee Beans"])
        self.assertIn("Changed 1 transaction to Coffee Beans.", self.shown())
        self.assertEqual(self.page().search.get(), "sysco")          # the search is kept
        details = storage.read_audit_log(self.app.folder)[-1]["details"]
        self.assertTrue(details.startswith("Changed 1 transaction(s) to Coffee Beans: "))

    def test_change_with_a_rule_that_sorts_others_too(self):
        page = self.page()
        page.notebook.select(1)
        page.search.set("CHECK 1047")
        page.table.selection_set(page.table.get_children()[0])
        page.suggest_keyword()                                    # "CHECK"
        page.new_category.set(self.label("Repairs & Maintenance"))
        page.change_rule.set(True)
        self.answer = "rule"
        self.click("Change category")
        self.assertEqual(self.category_of("CHECK 1047"), ["Repairs & Maintenance"])
        self.assertEqual(self.category_of("MOBILE CHECK DEPOSIT"), ["Repairs & Maintenance"])
        self.assertIn('Changed 1 transaction to Repairs & Maintenance. Rule saved for "CHECK"; '
                      'it also sorted 1 uncategorized transaction.', self.shown())

    def test_change_needs_a_selection_and_a_category(self):
        self.page().notebook.select(1)
        self.click("Change category")
        self.assertEqual(self.errors[-1][0], "Select transactions first")
        page = self.page()
        page.table.selection_set(page.table.get_children()[0])
        self.click("Change category")
        self.assertEqual(self.errors[-1][0], "Choose a category")

    def test_whats_this(self):
        self.click("What's this?")                     # next to the page title
        self.assertIn(glossary.explain("rule"), self.infos[-1][1])
        self.page().sort_category.set(self.label("Packaging & Disposables"))
        self.page().category_help(self.page().sort_category.get())
        self.assertIn(glossary.explain("cogs"), self.infos[-1][1])

    def test_nothing_to_sort(self):
        self.click("Switch business")
        self.click("Brightpath Agency")
        self.click("Transactions")
        self.assertIn("Every transaction has a category. Nothing to sort.", self.shown())
        self.assertEqual(self.page().notebook.index("current"), 1)   # opens on All transactions

    def test_no_transactions_yet(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.click("Switch business")
        self.start().saved_list.selection_clear(0, "end")
        self.start().saved_list.selection_set(
            list(self.start().saved_list.get(0, "end")).index("Corner Cafe"))
        self.click("Open")
        self.click("Transactions")
        self.assertIn("No transactions yet. Import a bank file first.", self.shown())
        self.click("Import a bank file", index=-1)          # the button on this page
        self.assertEqual(self.app.current_page, "import")

    def test_home_leads_here(self):
        self.click("Home")
        self.click("Sort them")
        self.assertEqual(self.app.current_page, "transactions")


class TestPerformancePage(WindowTest):
    """How am I doing? Riverbend's Nov 2026 has the planted margin dip and Repairs overrun."""

    def setUp(self):
        super().setUp()
        self.click("Riverbend Coffee Co.")
        self.click("How am I doing?")

    def page(self):
        return self.app.content.winfo_children()[0]

    def test_the_summary_comes_first(self):
        shown = self.shown()
        # The numbers from TESTING.md scenario 1 (sample_data/expected_totals.json).
        for line in ("Nov 2026 in short", "(the latest complete month)",
                     "Revenue: $41,138 (-29.9% vs Oct 2026)",
                     "Net cash income: -$6,828 (net margin -16.6%)",
                     "Gross margin 57.7% is below your 65% target.",
                     "Net margin -16.6% is below your 8% target.",
                     "1 category over budget and revenue below its budget.",
                     "Uncategorized transactions aren't counted above until you sort them."):
            self.assertIn(line, shown)
        self.click("Sort them")
        self.assertEqual(self.app.current_page, "transactions")

    def test_the_profit_and_loss_tab(self):
        data = app.load_business_data(self.app.folder)
        pl = statements.monthly_pl(data["transactions"], data["types"], "2026-11")
        before = statements.monthly_pl(data["transactions"], data["types"], "2026-10")
        rows = performance_page.pl_rows(pl, before)
        months = ANSWER_KEY["riverbend_coffee"]["months"]
        november = months["2026-11"]["by_type"]["revenue"]
        october = months["2026-10"]["by_type"]["revenue"]
        self.assertEqual(rows[0], (["Revenue", f"${november:,.0f}", f"${october:,.0f}",
                                    f"-${october - november:,.0f}",
                                    f"{(november - october) / october * 100:.1f}%"], "bold"))
        labels = [cells[0] for cells, _style in rows]
        for label in ("Cost of goods sold", "Gross profit", "Gross margin", "Operating expenses",
                      "Operating income", "Loan payments (debt service)", "Net cash income",
                      "Net margin"):
            self.assertIn(label, labels)
        gross_margin = rows[labels.index("Gross margin")][0]
        self.assertEqual(gross_margin[1], "57.7%")
        shown = self.shown()
        for text in ("Memo: cash that moved but isn't part of operating profit",
                     "Equipment purchases", "Owner draws", "Repairs & Maintenance"):
            self.assertIn(text, shown)

    def test_pick_another_month(self):
        self.page().month_choice.set("Oct 2026")
        self.assertEqual(self.page().month, "2026-10")
        self.assertIn("Oct 2026 in short", self.shown())
        self.assertIn("(a complete month)", self.shown())

    def test_the_budget_tab_and_its_chart(self):
        page = self.page()
        page.notebook.select(1)
        page.draw_chart()
        shown = self.shown()
        self.assertIn("Repairs & Maintenance", shown)
        self.assertIn("Over budget", shown)
        self.assertIn("Under target", shown)
        self.assertIn("budget", page.drawn)
        images = [item for item in all_widgets(self.root)
                  if isinstance(item, tk.Label) and item.cget("image")]
        self.assertEqual(len(images), 1)
        self.assertLessEqual(images[0].image.width(), self.app.chart_width())

    def test_edit_and_save_the_budget(self):
        self.page().notebook.select(1)
        self.click("Edit budget")
        page = self.page()
        self.assertEqual(page.current_tab(), "budget")
        old_rent = statements.load_budget(self.app.folder, page.types)["Rent"]
        self.assertEqual(page.budget_boxes["Rent"].get(), performance_page.amount_text(old_rent))
        page.budget_boxes["Rent"].set("$4,000")
        page.budget_boxes["Marketing"].set("")                     # removes that budget
        self.click("Save budget")
        saved = statements.load_budget(self.app.folder, page.types)
        self.assertEqual(saved["Rent"], 4000)
        self.assertNotIn("Marketing", saved)
        log = storage.read_audit_log(self.app.folder)[-1]
        self.assertEqual(log["action"], "budget_saved")
        self.assertIn(f"Rent: ${old_rent:,.2f} -> $4,000.00", log["details"])
        self.assertIn("Budget saved.", self.shown())

    def test_budget_problems_and_no_change(self):
        self.page().open_editor()
        self.page().budget_boxes["Rent"].set("abc")
        self.page().budget_boxes["Utilities"].set("-5")
        self.click("Save budget")
        self.assertEqual(self.errors[-1], ("Please check the budget",
                                           "Rent: \"abc\" isn't a number.\n"
                                           "Utilities: a budget can't be below $0."))
        self.click("Cancel")
        self.page().open_editor()
        entries = len(storage.read_audit_log(self.app.folder))
        self.click("Save budget")
        self.assertIn("No changes to save: your budget is the same.", self.shown())
        self.assertEqual(len(storage.read_audit_log(self.app.folder)), entries)

    def test_suggestions_and_percent_changes(self):
        self.page().open_editor()
        page = self.page()
        self.click("Fill in suggestions from your recent months")
        data = app.load_business_data(self.app.folder)
        recent = statements.complete_months(data["transactions"])[-3:]
        suggested = statements.suggest_budget(data["transactions"], data["types"], recent)
        self.assertEqual(page.budget_boxes["Card Sales"].get(),
                         performance_page.amount_text(suggested["Card Sales"]))
        self.assertEqual(page.budget_boxes["Equipment Purchases"].get(), "")   # one-time: no
        page.revenue_pct.set("10")
        page.spending_pct.set("-5")
        self.click("Apply")
        self.assertEqual(page.budget_boxes["Card Sales"].get(),
                         performance_page.amount_text(round(suggested["Card Sales"] * 1.1)))
        self.assertEqual(page.budget_boxes["Rent"].get(),
                         performance_page.amount_text(round(suggested["Rent"] * 0.95)))
        page.revenue_pct.set("lots")
        self.click("Apply")
        self.assertEqual(self.errors[-1][1], "Revenue % must be a number from -100 to 1000.")

    def test_no_budget_yet(self):
        (self.app.folder / storage.BUDGET_FILE).unlink()
        self.click("Home")
        self.click("Set a budget")                            # the home screen's next step
        self.assertEqual((self.app.current_page, self.page().current_tab()),
                         ("performance", "budget"))
        self.assertIn("No budget yet.", self.shown())
        self.click("Set up my budget")
        self.assertTrue(self.page().budget_boxes["Card Sales"].get())   # filled in for you
        self.click("Save budget")
        self.assertTrue(statements.load_budget(self.app.folder, self.page().types))

    def test_trend_and_kpis(self):
        page = self.page()
        page.notebook.select(2)
        shown = self.shown()
        self.assertIn("Average", shown)
        self.assertIn("Dec 2025", shown)                     # 12 months up to Nov 2026...
        self.assertNotIn("Nov 2025", shown)                  # ...so not the 13th month back
        page.notebook.select(3)
        data = app.load_business_data(self.app.folder)
        for kpi in data["template"]["kpis"]:
            self.assertTrue(any(text.startswith(kpi["label"] + ": ") for text in self.shown()))

    def test_no_transactions_yet(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.open_business(storage.business_folder("corner_cafe", self.businesses))
        self.click("How am I doing?")
        self.assertIn("No transactions yet. Import a bank file first.", self.shown())

    def test_helpers(self):
        self.assertEqual(performance_page.signed_money(1234), "+$1,234")
        self.assertEqual(performance_page.signed_money(-50), "-$50")
        self.assertEqual(performance_page.amount_text(1500.5), "1,500.50")
        self.assertEqual(performance_page.budget_changes_text(
            {"Rent": 1500.0, "Marketing": 300.0}, {"Rent": 1600.0, "Utilities": 250.0}),
            "Budget edited: Rent: $1,500.00 -> $1,600.00; Marketing: $300.00 -> no budget; "
            "Utilities: no budget -> $250.00")


class TestCashPage(WindowTest):
    """Will I run out of cash? Nimbus is burning cash with about 5 months left."""

    def setUp(self):
        super().setUp()
        self.click("Nimbus Labs")
        self.click("Will I run out of cash?")

    def page(self):
        return self.app.content.winfo_children()[0]

    def test_the_answer_numbers_and_assumptions(self):
        shown = self.shown()
        for text in ("WARNING", "$314,201 in the bank: about 5.0 months at your current pace.",
                     "Runway", "5.0 months (under your 6-month warning level)",
                     "Burn rate (cash used a month)", "$62,326", "Falls below the cushion",
                     "Feb 2027", "Runs out of cash", "May 2027"):
            self.assertIn(text, shown)
        data = app.load_business_data(self.app.folder)
        result = forecast.build_forecast(data["profile"], data["transactions"], data["types"],
                                         data["settings"])
        for line in result["assumptions"]:
            self.assertIn("- " + line, shown)

    def test_the_chart(self):
        self.assertIn("Drawing the chart...", self.shown())
        self.page().draw_chart()
        self.assertNotIn("Drawing the chart...", self.shown())
        images = [item for item in all_widgets(self.root)
                  if isinstance(item, tk.Label) and item.cget("image")]
        self.assertEqual(len(images), 1)

    def test_month_by_month(self):
        self.click("Show month by month")
        shown = self.shown()
        self.assertEqual(shown.count("below cushion") + shown.count("below $0"), 10)
        self.assertIn("Dec 2026", shown)
        self.click("Hide month by month")
        self.assertNotIn("below cushion", self.shown())

    def test_cash_flow_positive(self):
        self.click("Switch business")
        self.click("Brightpath Agency")
        self.click("Will I run out of cash?")
        shown = self.shown()
        self.assertIn("GOOD", shown)
        self.assertIn("No limit: more comes in than goes out", shown)
        self.assertIn("Not in the next 12 months", shown)

    def test_no_complete_month_yet(self):
        folder = profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                             "2026-11-09"), self.businesses)
        storage.save_transactions(folder, [{
            "date": "2026-11-10", "description": "CARD SALES", "amount": 100.0,
            "counterparty": "", "account": "", "category": "Card Sales"}])
        self.app.open_business(folder)
        self.click("Will I run out of cash?")
        self.assertIn("CashPilot needs at least one complete month of transactions to make a "
                      "forecast.", self.shown())

    def test_runway_text(self):
        settings = storage.load_config()
        result = {"runway_months": 2.04}
        self.assertEqual(cash_page.runway_text(result, settings),
                         "2.0 months (under your 3-month critical level)")
        self.assertEqual(cash_page.runway_text({"runway_months": 9.0}, settings), "9.0 months")


class TestAttentionPage(WindowTest):
    """What needs my attention? Riverbend's planted issues, and the owner's reviews."""

    def setUp(self):
        super().setUp()
        self.click("Riverbend Coffee Co.")
        self.click("What needs my attention?")

    def page(self):
        return self.app.content.winfo_children()[0]

    def flags(self):
        return app.load_business_data(self.app.folder)["open_flags"]

    def test_every_open_flag_most_serious_first(self):
        shown = self.shown()
        self.assertIn("Open flags: 5 warnings, 1 info.", shown)
        titles = [flag["title"] for flag in self.flags()]
        self.assertEqual(len(titles), 6)
        positions = [shown.index(title) for title in titles]
        self.assertEqual(positions, sorted(positions))          # in the same order
        self.assertEqual(len(buttons(self.root, "Open")), 6)

    def test_open_a_flag(self):
        first = self.flags()[0]
        self.click("Open")
        shown = self.shown()
        for text in ("What was found", first["found"], "Why it matters", first["why"],
                     "What to consider", first["safeguard"], "Your review"):
            self.assertIn(text, shown)
        self.assertEqual(len(buttons(self.root, "Close")), 1)
        self.click("Close")
        self.assertNotIn(first["found"], self.shown())

    def test_reviewed_ok_hides_it_and_keeps_the_note(self):
        first = self.flags()[0]
        self.click("Open")
        self.page().notes[first["id"]].set("Checked with the supplier")
        self.click("Reviewed - OK (hide it)")
        shown = self.shown()
        self.assertIn(f'Saved: Reviewed - OK for "{first["title"]}".', shown)
        self.assertIn("Open flags: 4 warnings, 1 info. 1 reviewed flag is hidden; a reviewed "
                      "flag comes back if its numbers change.", shown)
        self.assertNotIn(first["id"], [flag["id"] for flag in self.flags()])
        log = storage.read_audit_log(self.app.folder)[-1]
        self.assertEqual(log["action"], "flag_reviewed")
        self.assertIn("Note: Checked with the supplier", log["details"])

    def test_needs_action_keeps_it(self):
        first = self.flags()[0]
        self.click("Open")
        self.click("Needs action (keep it on the list)")
        self.assertIn(first["title"] + "  (Needs action)", self.shown())
        self.click("Open")
        today = date.today().isoformat()
        self.assertIn(f'You marked this "Needs action" on {today}.', self.shown())

    def test_dismiss_and_a_note_too_long(self):
        first = self.flags()[0]
        self.click("Open")
        self.page().notes[first["id"]].set("x" * 201)
        self.click("Dismiss (hide it)")
        self.assertEqual(self.errors[-1][0], "Please shorten the note")
        self.assertEqual(len(self.flags()), 6)                   # nothing was saved
        self.page().notes[first["id"]].set("")
        self.click("Dismiss (hide it)")
        self.assertEqual(len(self.flags()), 5)

    def test_checks_that_couldnt_run(self):
        self.click("Switch business")
        self.click("Nimbus Labs")
        self.click("What needs my attention?")
        shown = self.shown()
        self.assertIn("Couldn't check", shown)
        self.assertIn("- Customer concentration: needs customer names (the counterparty column) "
                      "on revenue.", shown)

    def test_no_complete_month_yet(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.open_business(storage.business_folder("corner_cafe", self.businesses))
        self.click("What needs my attention?")
        self.assertIn(risk.NEED_DATA_NOTE, self.shown())

    def test_home_leads_here(self):
        self.click("Home")
        self.click("See the list")
        self.assertEqual(self.app.current_page, "attention")


class TestSharePage(WindowTest):
    """Make the stakeholder reports and open them in the browser."""

    def setUp(self):
        super().setUp()
        self.opened = []
        self.app.open_in_browser = self.opened.append
        self.click("Nimbus Labs")
        self.click("Share a report")

    def reports_folder(self):
        return self.app.folder / storage.REPORTS_FOLDER

    def test_names_match_the_reports(self):
        from cashpilot import reports        # imported here: the chart libraries load slowly
        self.assertEqual(share_page.AUDIENCES, reports.AUDIENCES)

    def test_make_all_three_and_open_one(self):
        self.click("Make all three")
        today = date.today().isoformat()
        names = sorted(path.name for path in self.reports_folder().glob("*.html"))
        self.assertEqual(names, [f"{today}_investor.html", f"{today}_lender.html",
                                 f"{today}_owner.html"])
        self.assertIn("Saved the owner report, lender report, investor / board report.",
                      self.shown())
        actions = [row["action"] for row in storage.read_audit_log(self.app.folder)]
        self.assertEqual(actions.count("report_generated"), 3)
        self.click("Open")                               # the first new report: the owner's
        self.assertEqual(self.opened, [self.reports_folder() / f"{today}_owner.html"])
        self.assertIn("SIMULATED SAMPLE DATA", self.opened[0].read_text(encoding="utf-8"))

    def test_reports_already_made_are_listed(self):
        self.click("Make this report", index=1)          # the lender report
        self.click("Share a report")                     # open the page again
        today = date.today().isoformat()
        self.assertIn(f"Lender report, {today}", self.shown())
        self.click("Open")
        self.assertEqual(self.opened, [self.reports_folder() / f"{today}_lender.html"])

    def test_a_report_that_cant_be_made(self):
        from cashpilot import reports
        with mock.patch.object(reports, "generate_report",
                               side_effect=reports.ReportError("Not enough data.")):
            self.click("Make this report")
        self.assertEqual(self.errors[-1], ("That report couldn't be made", "Not enough data."))

    def test_no_complete_month_yet(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.open_business(storage.business_folder("corner_cafe", self.businesses))
        self.click("Share a report")
        self.assertIn("A report needs at least one complete month of transactions.",
                      self.shown())
        self.assertEqual(buttons(self.root, "Make this report"), [])


class TestActivityPage(WindowTest):
    """Activity history: newest first, with a filter."""

    def setUp(self):
        super().setUp()
        self.click("Brightpath Agency")

    def test_names_match_the_terminal_version(self):
        import main
        self.assertEqual(activity_page.ACTION_LABELS, main.ACTION_LABELS)

    def test_newest_first_and_the_filter(self):
        folder = self.app.folder
        storage.append_audit(folder, "budget_saved", "Budget edited: Rent")
        storage.append_audit(folder, "settings_changed", "Cushion: 2 -> 3 months")
        self.click("Activity history")
        shown = self.shown()
        self.assertIn("3 entries", shown)
        positions = [shown.index(text) for text in ("Cushion: 2 -> 3 months",
                                                    "Budget edited: Rent")]
        self.assertEqual(positions, sorted(positions))           # newest first
        page = self.app.content.winfo_children()[0]
        page.kind.set("Budget saved")
        shown = self.shown()
        self.assertIn("1 entry", shown)
        self.assertNotIn("Cushion: 2 -> 3 months", shown)

    def test_older_entries_on_request(self):
        for number in range(45):
            storage.append_audit(self.app.folder, "import", f"Import number {number}")
        self.click("Activity history")
        self.assertNotIn("Import number 0", self.shown())        # the oldest one is hidden
        self.click("Show 6 older entries")
        self.assertIn("Import number 0", self.shown())

    def test_nothing_yet(self):
        (self.app.folder / storage.AUDIT_LOG_FILE).unlink()
        self.click("Activity history")
        self.assertIn("No activity recorded yet.", self.shown())


class TestAffordPage(WindowTest):
    """Can I afford it? The quick check, and the full Decision lab under Advanced."""

    def open(self, sample):
        self.click(sample)
        self.click("Can I afford it?")
        return self.app.content.winfo_children()[0]

    def page(self):
        return self.app.content.winfo_children()[0]

    def fill(self, boxes, **values):
        for key, value in values.items():
            boxes[key].set(value)

    def test_the_plain_answer(self):
        start = {"cushion": 100.0}
        cash_row = {"label": "Keeps cash above your cushion", "passed": True, "detail": "-"}
        npv_rows = [{"label": "NPV", "passed": True, "detail": "-"}] * 2
        not_applicable = {"label": "DSCR", "passed": None, "detail": "Not applicable"}
        paid_from_cash = {"lowest_cash": 150.0, "criteria": npv_rows + [cash_row, not_applicable]}
        self.assertEqual(afford_page.quick_answer(paid_from_cash, start),
                         ("good", "Yes, you can afford it: your cash stays above your safety "
                                  "cushion."))
        loan_ok = dict(paid_from_cash, criteria=npv_rows + [cash_row, dict(
            not_applicable, passed=True), dict(not_applicable, passed=True)])
        self.assertEqual(afford_page.quick_answer(loan_ok, start)[1],
                         "Yes, you can afford it: your cash stays above your safety cushion, "
                         "and the loan payments fit your limits.")
        too_low = dict(paid_from_cash, lowest_cash=80.0)
        self.assertEqual(afford_page.quick_answer(too_low, start),
                         ("warning", "Not comfortably: your cash would drop to $80, below your "
                                     "safety cushion of $100."))
        weak_debt = dict(loan_ok, criteria=npv_rows + [cash_row, dict(
            not_applicable, passed=False, detail="DSCR would be 0.90 (your minimum is 1.25)")])
        self.assertEqual(afford_page.quick_answer(weak_debt, start)[1],
                         "Not comfortably: DSCR would be 0.90 (your minimum is 1.25).")
        self.assertEqual(afford_page.quick_answer(dict(paid_from_cash, lowest_cash=-5.0), start),
                         ("critical", "No: at your current pace, your cash would fall to -$5 "
                                      "within 12 months."))

    def test_a_quick_check_you_can_afford(self):
        page = self.open("Riverbend Coffee Co.")
        self.fill(page.quick, name="Espresso machine", cost="12,000", monthly_in="1500",
                  monthly_cost="300", life="36")
        self.click("Can I afford it?", index=-1)           # the button, not the menu
        shown = self.shown()
        data = app.load_business_data(self.app.folder)
        start = decisions.starting_point(data["profile"], data["transactions"], data["types"],
                                         data["settings"])
        for text in ("GOOD", "Yes, you can afford it: your cash stays above your safety cushion.",
                     "Cash right after paying", f"${start['cash'] - 12000:,.0f}",
                     "Assumptions", "This is decision support, not advice."):
            self.assertIn(text, shown)
        self.assertTrue(any(text.startswith("It pays for itself in 10 months.")
                            for text in shown))

    def test_a_purchase_that_isnt_comfortable(self):
        page = self.open("Riverbend Coffee Co.")
        self.fill(page.quick, cost="100000", life="60")
        self.click("Can I afford it?", index=-1)
        result = page.quick_result
        self.assertLess(result["lowest_cash"], page.start["cushion"])
        self.assertIn(f"Not comfortably: your cash would drop to "
                      f"${result['lowest_cash']:,.0f}, below your safety cushion of "
                      f"${page.start['cushion']:,.0f}.", self.shown())
        self.assertIn("It doesn't bring in more than it costs each month, so it won't pay for "
                      "itself. That can still be fine for something you simply need.",
                      self.shown())

    def test_a_business_running_out_of_cash(self):
        page = self.open("Nimbus Labs")
        self.fill(page.quick, cost="5000", life="36")
        self.click("Can I afford it?", index=-1)
        self.assertEqual(afford_page.quick_answer(page.quick_result, page.start)[0], "critical")
        self.assertIn("CRITICAL", self.shown())

    def test_quick_check_problems(self):
        page = self.open("Riverbend Coffee Co.")
        self.fill(page.quick, cost="", life="three years")
        self.click("Can I afford it?", index=-1)
        self.assertEqual(self.errors[-1], ("Please check your answers",
                                           "Cost: please enter a number.\n"
                                           "Months it will be useful: \"three years\" isn't a "
                                           "number."))
        self.fill(page.quick, cost="1000", life="12", loan_rate="150", loan_months="24")
        page.pay_with.set("loan")
        self.click("Can I afford it?", index=-1)             # checked by decisions.py
        self.assertEqual(self.errors[-1][0], "That couldn't be calculated")
        self.assertIn("interest rate", self.errors[-1][1])

    def test_save_a_quick_check(self):
        page = self.open("Riverbend Coffee Co.")
        self.fill(page.quick, name="Espresso machine", cost="12000", monthly_in="1500",
                  life="36")
        self.click("Can I afford it?", index=-1)
        self.click("Save this check (for your reports)")
        self.assertEqual(self.page().notebook.index("current"), 3)        # Saved decisions
        saved = decisions.load_decisions(self.app.folder)
        self.assertEqual([record["title"] for record in saved], ["Compared: Espresso machine"])
        self.assertIn('Saved "Compared: Espresso machine". It\'s in your reports too.',
                      self.shown())
        self.assertEqual(storage.read_audit_log(self.app.folder)[-1]["action"], "decision_saved")

    def test_compare_uses_of_money(self):
        page = self.open("Riverbend Coffee Co.")
        compare = page.compare
        self.fill(compare.answers, name="Second espresso machine", upfront="12000",
                  monthly_in="1500", monthly_cost="300", life="36", salvage="1000")
        self.click("Add this option")
        compare.kind.set("New hire")
        self.fill(compare.answers, name="Weekend barista", salary="3200", benefit="4500",
                  months="24", start="2", hiring_cost="500")
        self.click("Add this option")
        compare.kind.set("Pay down a loan")
        self.fill(compare.answers, extra="10000")
        self.click("Add this option")
        self.assertEqual([option["name"] for option in compare.options],
                         ["Second espresso machine", "Weekend barista",
                          "Pay down Espresso equipment loan"])
        self.click("Compare 3 options")
        # The same answer the logic gives directly (and the sample report shows).
        settings = page.data["settings"]
        expected = decisions.compare_options(compare.options, page.start, settings)
        shown = self.shown()
        for rank, result in enumerate(expected, start=1):
            self.assertIn(f"#{rank}  {result['name']} "
                          f"({decisions.KIND_LABELS[result['kind']]})", shown)
            self.assertIn(f"${result['npv']:,.0f}".replace("$-", "-$"), shown)
        self.assertIn(decisions.RANKING_NOTE, shown)
        self.assertIn("MET", shown)
        self.click("Save this comparison (for your reports)")
        self.assertEqual(decisions.load_decisions(self.app.folder)[0]["title"],
                         "Compared: " + ", ".join(result["name"] for result in expected))

    def test_adding_and_removing_options(self):
        page = self.open("Riverbend Coffee Co.")
        compare = page.compare
        self.assertEqual(compare.compare_button.instate(["disabled"]), True)   # nothing yet
        compare.kind.set("New hire")
        self.click("Add this option")
        self.assertEqual(self.errors[-1][0], "Please check your answers")
        self.assertIn("Monthly salary: please enter a number.", self.errors[-1][1])
        for number in range(4):
            compare.kind.set("New hire")
            self.fill(compare.answers, name=f"Hire {number}", salary="3000")
            self.click("Add this option")
        self.assertTrue(compare.add_button.instate(["disabled"]))          # 4 is the most
        self.click("Remove", index=0)
        self.assertEqual([option["name"] for option in compare.options],
                         ["Hire 1", "Hire 2", "Hire 3"])
        self.assertFalse(compare.add_button.instate(["disabled"]))

    def test_no_loans_no_paydown(self):
        page = self.open("Nimbus Labs")
        combo = [item for item in all_widgets(page.compare) if isinstance(item, ttk.Combobox)][0]
        self.assertNotIn("Pay down a loan", combo.cget("values"))

    def test_ways_to_raise_money_scenario_2(self):
        page = self.open("Nimbus Labs")
        money = page.raise_money
        self.fill(money.answers, amount="250,000", loan_rate="9", loan_months="60",
                  pre_money="$2,000,000")
        money.include["credit"].set(False)
        self.click("Compare", index=-1)                    # the Raise money tab's button
        shown = self.shown()
        # TESTING.md scenario 2.
        for text in ("$5,190", "-12.01", "8.4 mo", "88.9%", "9.1 mo",
                     "Does not meet your criteria because: DSCR would be -12.01 (your minimum "
                     "is 1.25).", decision_lab.NOT_ADVICE):
            self.assertTrue(any(text in item for item in shown), text)
        self.click("Save this comparison (for your reports)")
        record = decisions.load_decisions(self.app.folder)[0]
        self.assertEqual(record["title"], "Funding $250,000: bank loan vs equity")
        self.assertEqual(record["proposed_loan"]["months"], 60)
        self.assertIn("Funding $250,000: bank loan vs equity", self.shown())   # the Saved tab

    def test_raise_money_problems(self):
        page = self.open("Nimbus Labs")
        money = page.raise_money
        for key in money.include:
            money.include[key].set(False)
        self.fill(money.answers, amount="1000")
        self.click("Compare", index=-1)
        self.assertEqual(self.errors[-1], ("That couldn't be calculated",
                                           "Choose at least one way to raise the money."))

    def test_no_complete_month_yet(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.open_business(storage.business_folder("corner_cafe", self.businesses))
        self.click("Can I afford it?")
        self.assertIn("CashPilot needs at least one complete month of transactions before it "
                      "can check a decision.", self.shown())
        self.assertEqual(self.page().notebook.index("end"), 1)       # only Saved decisions
        self.assertIn("No saved decisions yet. Save a check or a comparison to see it here and "
                      "in your reports.", self.shown())

    def test_helpers(self):
        self.assertEqual(decision_lab.format_irr(None), "N/A")
        self.assertEqual(decision_lab.format_irr(0.1234), "12.3%")
        self.assertEqual(decision_lab.format_irr(25), "over 1,000%")
        self.assertEqual(decision_lab.format_runway(None), "no limit")
        problems = []
        box = tk.StringVar(master=self.root, value="2.5")
        self.assertIsNone(decision_lab.read_number(box, "Months", problems, whole=True))
        self.assertEqual(problems, ["Months must be a whole number."])


class TestWhatIfPage(WindowTest):
    """What if...? The presets, your own scenario, and saved scenarios."""

    def open(self, sample):
        self.click(sample)
        self.click("What if...?")
        return self.app.content.winfo_children()[0]

    def page(self):
        return self.app.content.winfo_children()[0]

    def test_largest_customer_leaves(self):
        self.open("Brightpath Agency")
        self.click("Largest customer leaves")
        shown = self.shown()
        # TESTING.md scenario 2 (Brightpath).
        for text in ("Largest customer leaves (Lumen Health Partners)", "+$7,723", "-$19,277",
                     "no limit", "8.9 mo", "Mar 2027", "Aug 2027", "CRITICAL"):
            self.assertIn(text, shown)
        self.click("Save this scenario (for your reports)")
        self.assertEqual(self.page().notebook.index("current"), 2)          # Saved scenarios
        saved = scenarios.load_scenarios(self.app.folder)
        self.assertEqual(saved[0]["name"], "Largest customer leaves (Lumen Health Partners)")
        self.assertEqual(storage.read_audit_log(self.app.folder)[-1]["action"], "scenario_saved")
        self.assertTrue(any(text.startswith("Largest customer leaves (Lumen Health Partners): "
                                            "average net cash flow would go from $7,723 to "
                                            "-$19,277 a month.") for text in self.shown()))

    def test_a_preset_that_cant_run_here(self):
        self.open("Nimbus Labs")                    # Stripe deposits have no customer names
        self.click("Largest customer leaves")
        heading, message = self.errors[-1]
        self.assertEqual(heading, "That scenario can't run")
        self.assertTrue(message.startswith("This scenario isn't available: it needs customer "
                                           "names"))

    def test_the_emergency_needs_an_amount(self):
        page = self.open("Nimbus Labs")
        self.click("One-time emergency expense")
        self.assertEqual(self.errors[-1][0], "Please check your answers")
        page.emergency_amount.set("$50,000")
        self.click("One-time emergency expense")
        self.assertIn("One-time emergency expense of $50,000", self.shown())

    def test_higher_rates_with_no_loans(self):
        self.open("Brightpath Agency")
        self.click("Interest rates +2 points")
        self.assertIn("You have no loans and there's no saved proposed loan, so higher interest "
                      "rates wouldn't change anything.", self.shown())

    def test_the_level_matches_the_terminal_version(self):
        import main
        for sample in ("Riverbend Coffee Co.", "Nimbus Labs", "Brightpath Agency"):
            with self.subTest(sample=sample):
                if self.app.folder is not None:
                    self.click("Switch business")
                page = self.open(sample)
                self.click("Revenue -30%")
                metrics, settings = page.result["scenario"], page.data["settings"]
                terminal = main.scenario_level(metrics, settings)
                self.assertEqual(what_if_page.scenario_level(metrics, settings),
                                 "good" if terminal == "ok" else terminal)

    def test_build_your_own(self):
        page = self.open("Nimbus Labs")
        page.notebook.select(1)
        page.custom["name"].set("Tough quarter")
        page.custom["revenue_pct"].set("-15")
        cloud = next(label for label in page.cost_labels if label.startswith("Cloud Hosting"))
        page.cost_rows[0][0].set(cloud)
        page.cost_rows[0][1].set("20")
        page.custom["monthly"].set("1,000")
        self.click("Run my scenario")
        shown = self.shown()
        self.assertIn("Tough quarter", shown)
        self.assertTrue(any(text.startswith("- Revenue -15%") for text in shown))
        self.assertTrue(any(text.startswith("- Cloud Hosting +20%") for text in shown))
        self.assertIn("- New cost of $1,000 every month.", shown)

    def test_examples_and_one_preset_per_line(self):
        page = self.open("Riverbend Coffee Co.")
        shown = self.shown()
        self.assertTrue(any("type its amount in the box first (e.g. 10000)" in text
                            for text in shown))
        cells = [buttons(self.root, label)[0].master for label in scenarios.PRESETS.values()]
        self.assertEqual([cell.grid_info()["column"] for cell in cells], [0] * len(cells))
        for _key, label, hint in what_if_page.CUSTOM_QUESTIONS:
            self.assertIn(label, shown)
            self.assertIn(hint, shown)
        self.assertIn(what_if_page.CATEGORY_HINT, shown)
        # Typing the examples works, and -10 means less revenue.
        page.notebook.select(1)
        for key, value in (("name", "Slow winter"), ("revenue_pct", "-10"),
                           ("one_time", "8000"), ("monthly", "1200")):
            page.custom[key].set(value)
        rent = next(label for label in page.cost_labels if label.startswith("Rent"))
        page.cost_rows[0][0].set(rent)
        page.cost_rows[0][1].set("15")
        self.click("Run my scenario")
        self.assertEqual(self.errors, [])
        shown = self.shown()
        self.assertTrue(any(text.startswith("- Revenue -10%: -$") for text in shown))
        self.assertTrue(any(text.startswith("- Rent +15%: $") for text in shown))
        self.assertIn("- One-time cost of $8,000 paid now.", shown)
        self.assertIn("- New cost of $1,200 every month.", shown)

    def test_build_your_own_problems(self):
        page = self.open("Nimbus Labs")
        page.cost_rows[0][1].set("20")                    # a % without a category
        self.click("Run my scenario")
        self.assertEqual(self.errors[-1], ("Please check your answers",
                                           "Choose the category for the 20% change."))
        page.cost_rows[0][1].set("")
        page.custom["revenue_pct"].set("2000")            # checked by scenarios.custom
        self.click("Run my scenario")
        self.assertEqual(self.errors[-1], ("That scenario can't run",
                                           "Revenue change must be from -100% to +1,000%."))

    def test_no_complete_month_yet(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.open_business(storage.business_folder("corner_cafe", self.businesses))
        self.click("What if...?")
        self.assertIn("CashPilot needs at least one complete month of transactions before it "
                      "can run scenarios.", self.shown())
        self.assertEqual(self.page().notebook.index("end"), 1)          # only Saved scenarios


class TestSettingsPage(WindowTest):
    """Settings: the business profile, alerts and assumptions, loans, and the budget link."""

    def setUp(self):
        super().setUp()
        self.click("Riverbend Coffee Co.")
        self.click("Settings")

    def page(self):
        return self.app.content.winfo_children()[0]

    def saved_profile(self):
        return profile.load_profile(self.app.folder)

    def test_change_a_target(self):
        self.page().fields["target_net_margin_pct"].set("5")
        self.click("Save changes")
        self.assertEqual(self.saved_profile()["target_net_margin_pct"], 5)
        self.assertIn("Saved your business profile.", self.shown())
        log = storage.read_audit_log(self.app.folder)[-1]
        self.assertEqual(log["action"], "settings_changed")
        self.assertIn("Target net margin (%): 8 -> 5", log["details"])

    def test_rename_the_business(self):
        folder = self.app.folder
        self.page().fields["business_name"].set("Riverbend Roasters")
        self.click("Save changes")
        self.assertEqual(self.app.folder, folder)                     # the folder stays
        self.assertEqual(self.root.title(), "CashPilot - Riverbend Roasters")
        self.assertIn("Riverbend Roasters", self.shown())             # in the menu too
        self.assertEqual(self.app.current_page, "settings")

    def test_profile_problems(self):
        page = self.page()
        page.fields["business_name"].set("")
        page.fields["opening_cash_date"].set("2026-13-45")
        self.click("Save changes")
        self.assertEqual(self.errors[-1], ("Please check your answers",
                                           "Business name can't be blank.\n"
                                           "Opening cash date: \"2026-13-45\" isn't a date "
                                           "(use YYYY-MM-DD)."))
        page.fields["business_name"].set("Riverbend Coffee Co.")
        page.fields["opening_cash_date"].set(self.saved_profile()["opening_cash_date"])
        page.fields["target_gross_margin_pct"].set("150")            # checked by profile.py
        self.click("Save changes")
        self.assertEqual(self.errors[-1][0], "That couldn't be saved")
        self.assertEqual(self.saved_profile()["target_gross_margin_pct"], 65)

    def test_alerts_your_own_value_and_back_to_standard(self):
        self.page().notebook.select(1)
        self.page().setting_boxes["min_cash_cushion_months"].set("3")
        self.click("Save changes", index=1)                           # the Alerts tab's button
        self.assertEqual(self.saved_profile()["settings"]["min_cash_cushion_months"], 3)
        self.assertIn("Saved 1 setting.", self.shown())
        self.assertIn("Your own value (standard: 2)", self.shown())
        self.page().use_standard("min_cash_cushion_months")
        self.assertNotIn("min_cash_cushion_months", self.saved_profile()["settings"])
        self.assertIn("Minimum cash cushion (months of expenses): back to the standard value.",
                      self.shown())

    def test_alert_problems(self):
        page = self.page()
        page.setting_boxes["forecast_lookback_months"].set("2.5")
        self.click("Save changes", index=1)
        self.assertEqual(self.errors[-1], ("Please check your answers",
                                           "Forecast lookback (months) must be a whole number."))
        page.setting_boxes["forecast_lookback_months"].set("3")
        page.setting_boxes["runway_warning_months"].set("1")           # below critical (3)
        self.click("Save changes", index=1)
        self.assertEqual(self.errors[-1], ("That couldn't be saved",
                                           "Runway warning level must be at least the critical "
                                           "level."))
        self.assertNotIn("runway_warning_months", self.saved_profile()["settings"])

    def test_add_and_remove_a_loan(self):
        before = len(self.saved_profile()["loans"])
        page = self.page()
        for key, value in (("name", "Van loan"), ("balance", "20,000"), ("rate", "8"),
                           ("payment", "625"), ("months", "36")):
            page.loan_boxes[key].set(value)
        self.click("Add loan")
        loans = self.saved_profile()["loans"]
        self.assertEqual(len(loans), before + 1)
        self.assertEqual(loans[-1]["name"], "Van loan")
        self.assertIn('Added the loan "Van loan".', self.shown())
        index = len(loans) - 1
        self.answer = None                                             # Cancel
        self.page().remove_loan(index)
        self.assertEqual(len(self.saved_profile()["loans"]), before + 1)
        self.answer = "remove"
        self.page().remove_loan(index)
        self.assertEqual(len(self.saved_profile()["loans"]), before)
        self.assertIn('Removed the loan "Van loan".', self.shown())

    def test_examples_for_the_profile_and_loans(self):
        shown = self.shown()
        for text in ("$, e.g. 12500", "YYYY-MM-DD, e.g. 2026-11-30", "e.g. 65 means 65%",
                     "e.g. 8 means 8%"):
            self.assertIn(text, shown)
        for _key, label, hint in settings_page.LOAN_QUESTIONS:
            self.assertIn(label, shown)
            self.assertIn(hint, shown)
        # Typing the examples (the sample coffee shop's loan) saves that loan.
        page = self.page()
        for key, value in (("name", "Equipment loan"), ("balance", "27746.25"), ("rate", "7.5"),
                           ("payment", "1202.28"), ("months", "25")):
            page.loan_boxes[key].set(value)
        self.click("Add loan")
        loan = self.saved_profile()["loans"][-1]
        self.assertEqual((loan["balance"], loan["annual_rate_pct"], loan["monthly_payment"],
                          loan["remaining_months"]), (27746.25, 7.5, 1202.28, 25))

    def test_a_loan_with_problems(self):
        page = self.page()
        page.loan_boxes["name"].set("Bad loan")
        self.click("Add loan")
        self.assertEqual(self.errors[-1][0], "Please check your answers")
        for key, value in (("balance", "-5"), ("rate", "8"), ("payment", "100"),
                           ("months", "12")):
            page.loan_boxes[key].set(value)
        self.click("Add loan")                                         # checked by profile.py
        self.assertEqual(self.errors[-1][0], "That couldn't be saved")

    def test_the_budget_link(self):
        self.click("Edit my budget")
        page = self.page()
        self.assertEqual((self.app.current_page, page.current_tab(), page.editing),
                         ("performance", "budget", True))

    def test_loan_text(self):
        loan = profile.new_loan("Van loan", 20000, 8, 625, 36, True)
        self.assertEqual(settings_page.loan_text(loan),
                         "Van loan: $20,000 at 8.0%, $625.00/month, 36 months left, "
                         "variable rate")


class TestCheckInPage(WindowTest):
    """The Monthly check-in: the routine as a checklist with a button for each step."""

    def test_riverbend(self):
        self.click("Riverbend Coffee Co.")
        self.click("Monthly check-in")
        shown = self.shown()
        # Done: import (sample data). To do: sort the 6 planted rows, the 5 warnings.
        self.assertIn("1 of 3 steps done.", shown)
        for word in ("DONE", "TO DO", "LOOK", "OPTIONAL"):
            self.assertIn(word, shown)
        for number, title in enumerate(("Bring in your latest bank transactions",
                                        "Sort any uncategorized transactions",
                                        "See how Nov 2026 went", "Compare with your budget",
                                        "Check how long your cash will last",
                                        "Deal with what needs your attention",
                                        "Share a report, if someone needs one"), start=1):
            self.assertIn(f"{number}. {title}", shown)
        self.assertIn("6 transactions to sort, so they count in your numbers.", shown)

    def test_each_step_opens_its_page(self):
        self.click("Riverbend Coffee Co.")
        for button_text, page in (("Import", "import"), ("Sort", "transactions"),
                                  ("See the month", "performance"),
                                  ("See the budget", "performance"),
                                  ("See the forecast", "cash"), ("See the list", "attention"),
                                  ("Make a report", "share")):
            with self.subTest(button=button_text):
                self.click("Monthly check-in")
                self.click(button_text)
                self.assertEqual(self.app.current_page, page)

    def test_up_to_date(self):
        self.click("Brightpath Agency")
        folder = self.app.folder
        data = app.load_business_data(folder)
        for flag in data["open_flags"]:                  # review the customer concentration
            risk.review_flag(folder, flag, "reviewed_ok")
        self.click("Monthly check-in")
        self.assertIn("You're up to date for this month.", self.shown())
        self.assertIn("Nothing urgent is open.", self.shown())
        self.assertIn("Make one when your bank, investors, or advisors need it.", self.shown())

    def test_a_new_business(self):
        profile.create_business(profile.new_profile("Corner Cafe", "coffee_shop", 0,
                                                    "2026-12-01"), self.businesses)
        self.app.open_business(storage.business_folder("corner_cafe", self.businesses))
        self.click("Monthly check-in")
        shown = self.shown()
        self.assertIn("0 of 1 steps done.", shown)
        self.assertEqual(shown.count("LATER"), 6)
        self.assertEqual(check_in_page.progress_text([]), "0 of 0 steps done.")


def measure_layout(businesses_dir):
    """
    Open the window at its smallest allowed size (invisible: fully transparent),
    then print, as JSON, any text that's cut off on each screen. TestLayout runs
    this in a separate Python process: on a Mac, showing a window from a second
    Tk session in the same program can freeze, and the other tests here have
    already made several. The real app only ever makes one.
    """
    root = tk.Tk()
    root.attributes("-alpha", 0.0)
    window = app.CashPilotApp(root, Path(businesses_dir))
    window.show_error = window.show_info = lambda heading, message: None
    width, height = root.minsize()
    root.geometry(f"{width}x{height}")

    def cut_off():
        for _ in range(3):
            root.update()
        squeezed = [item.cget("text") or "(a chart)" for item in all_widgets(root)
                    if isinstance(item, (tk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton))
                    and item.winfo_ismapped() and (item.cget("text") or item.cget("image"))
                    and (item.winfo_reqwidth() > item.winfo_width() + 2
                         or item.winfo_reqheight() > item.winfo_height() + 2)]
        return squeezed + past_an_edge()

    def past_an_edge():
        """
        Anything that sticks out past the right edge of a box it's in. A row
        that's too wide is cut off at its box's edge, while each widget keeps
        its full size, so the check above can't see it.
        """
        found = []
        for item in all_widgets(root):
            if not (isinstance(item, (tk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton,
                                      ttk.Entry, ttk.Combobox)) and item.winfo_ismapped()):
                continue
            right = item.winfo_rootx() + item.winfo_width()
            box = item.master
            while box is not root and not isinstance(box, tk.Canvas):
                if right > box.winfo_rootx() + box.winfo_width() + 2:
                    found.append("(past the edge) " + (str(item.cget("text")) if isinstance(
                        item, (tk.Label, ttk.Button, ttk.Checkbutton, ttk.Radiobutton))
                        else type(item).__name__))
                    break
                box = box.master
        return found

    results = {"start screen": cut_off()}
    for slug in profile.SAMPLE_SLUGS:
        window.show_start()
        window.open_sample(slug)
        results[slug] = cut_off()
    window.show_page("cash")
    results["a page that isn't built yet"] = cut_off()
    bank_file = Path(businesses_dir) / "bank.csv"
    bank_file.write_text(BANK_FILE)
    window.ask_open_file = lambda: str(bank_file)
    window.show_page("import")
    page = window.content.winfo_children()[0]
    page.choose_file()
    page.check_file()
    results["import: columns and summary"] = cut_off()
    window.open_business(profile.create_business(
        profile.new_profile("Corner Cafe", "coffee_shop", 1000, "2026-10-31"),
        Path(businesses_dir)))
    window.show_page("import")
    cut = cut_off()
    table = window.content.winfo_children()[0].example_table
    if table.winfo_reqwidth() > table.winfo_width() + 2:
        cut.append("(the example file's table is wider than the page)")
    results["import: the example, for a new business"] = cut
    window.ask_choice = lambda heading, message, options: "open"
    window.show_start()
    window.open_sample("riverbend_coffee")
    window.show_page("transactions")
    results["transactions: to sort"] = cut_off()
    window.content.winfo_children()[0].notebook.select(1)
    results["transactions: all"] = cut_off()
    window.show_page("performance")
    page = window.content.winfo_children()[0]
    for number, (key, _label) in enumerate(performance_page.TABS):
        page.notebook.select(number)
        results[f"how am I doing: {key}"] = cut_off()
    page.open_editor()
    results["how am I doing: budget editor"] = cut_off()
    for slug in ("riverbend_coffee", "nimbus_labs"):
        window.show_start()
        window.open_sample(slug)
        window.show_page("cash")
        window.content.winfo_children()[0].toggle_months()
        results[f"cash: {slug}"] = cut_off()
    window.open_in_browser = lambda path: None
    window.show_page("attention")
    open_buttons = [item for item in all_widgets(window.content)
                    if isinstance(item, ttk.Button) and item.cget("text") == "Open"]
    open_buttons[0].invoke()
    results["attention: a flag open"] = cut_off()
    window.show_page("share")
    window.content.winfo_children()[0].make(["owner"])
    results["share: after making a report"] = cut_off()
    window.show_page("activity")
    results["activity history"] = cut_off()
    window.show_page("afford")
    page = window.content.winfo_children()[0]
    for key, value in (("cost", "12000"), ("monthly_in", "1500"), ("life", "36")):
        page.quick[key].set(value)
    page.check()
    results["can I afford it: quick check"] = cut_off()
    page.notebook.select(1)
    for key, value in (("name", "Machine"), ("upfront", "12000"), ("monthly_in", "1500"),
                       ("life", "36")):
        page.compare.answers[key].set(value)
    page.compare.add()
    page.compare.compare()
    results["can I afford it: compare options"] = cut_off()
    page.notebook.select(2)
    for key, value in (("amount", "50000"), ("loan_rate", "9"), ("credit_rate", "12"),
                       ("pre_money", "1000000")):
        page.raise_money.answers[key].set(value)
    page.raise_money.compare()
    results["can I afford it: raise money"] = cut_off()
    window.show_start()
    window.open_sample("brightpath_agency")
    window.show_page("what_if")
    window.content.winfo_children()[0].run_preset("top_customer")
    results["what if: a preset's result"] = cut_off()
    window.content.winfo_children()[0].notebook.select(1)
    results["what if: build your own"] = cut_off()
    window.show_page("settings")
    page = window.content.winfo_children()[0]
    for number in range(len(settings_page.TABS)):
        page.notebook.select(number)
        results[f"settings: {settings_page.TABS[number][0]}"] = cut_off()
    window.show_start()
    window.open_sample("riverbend_coffee")
    window.show_page("check_in")
    results["monthly check-in"] = cut_off()
    root.destroy()
    print(json.dumps(results))


class TestLayout(unittest.TestCase):
    """Nothing is cut off, even in the smallest window CashPilot allows."""

    def test_nothing_is_cut_off_at_the_smallest_size(self):
        with tempfile.TemporaryDirectory() as businesses:
            command = [sys.executable, "-c",
                       "import sys; from tests.test_gui import measure_layout; "
                       "measure_layout(sys.argv[1])", businesses]
            try:
                finished = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True,
                                          text=True, timeout=120)
            except subprocess.TimeoutExpired:
                self.fail("The layout check didn't finish within 2 minutes.")
        self.assertEqual(finished.returncode, 0, finished.stderr)
        results = json.loads(finished.stdout.strip().splitlines()[-1])
        self.assertEqual(len(results), 29)
        for screen, cut in results.items():
            self.assertEqual(cut, [], screen)


if __name__ == "__main__":
    unittest.main()

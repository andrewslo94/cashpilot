"""
CashPilot - A Virtual CFO for Small Businesses.

This is the program's entry point. Run it with:   python main.py

main.py only shows menus, asks questions, and displays results. All rules and
calculations live in the cashpilot/ package, so they can be tested on their
own, separate from the menus.

The menus follow the owner's monthly routine (spec section 2.3): set up ->
import -> budget & performance -> cash forecast -> risk check -> decision lab
-> stress test -> stakeholder reports. Every screen runs through run_safely(),
so a mistake or a damaged file shows a friendly message instead of a crash.
"""

import re
import sys
import traceback
import webbrowser
from datetime import date, datetime

from cashpilot import (categorizer, decisions, forecast, importer, insights, profile, risk,
                       scenarios, statements, storage)
from cashpilot import ui_helpers as ui
from cashpilot.categorizer import RuleError
from cashpilot.decisions import DecisionError
from cashpilot.scenarios import ScenarioError
from cashpilot.importer import ImportFileError
from cashpilot.profile import ProfileError
from cashpilot.storage import StorageError
from cashpilot.ui_helpers import Cancelled

# ---------------------------------------------------------------------------
# Text shown on the welcome screen
# ---------------------------------------------------------------------------

APP_TITLE = "CashPilot - A virtual CFO for small businesses"

PURPOSE = (
    "Turns your bank transactions into budgets, cash forecasts, risk warnings, "
    "decision comparisons, and reports for lenders and investors."
)

INTENDED_USER = (
    "Who it's for: owners of small businesses (about 1-50 employees) who have "
    "bank data but no finance staff."
)

# The same wording as reports.DISCLAIMER (a test checks they match).
DISCLAIMER = (
    "DISCLAIMER: CashPilot provides decision support based on your data and "
    "stated assumptions. It is not financial, legal, or tax advice. Consult a "
    "qualified professional before major decisions."
)

# ---------------------------------------------------------------------------
# Menu definitions
# Each item is (key the user types, label, None). The third value was a build
# step number while CashPilot was being built (ui.print_menu labels a number
# "(not built yet)"); every feature is built now, so it is always None.
# ---------------------------------------------------------------------------

BUSINESS_MENU = [
    ("1", "Open a business", None),
    ("2", "Create a new business", None),
    ("3", "Load a sample business (Riverbend Coffee / Nimbus Labs / Brightpath Agency)", None),
    ("0", "Exit", None),
]

MAIN_MENU = [
    ("1", "Dashboard - 3 things to know", None),
    ("2", "Import transactions", None),
    ("3", "Review uncategorized transactions", None),
    ("4", "Budget & performance (P&L, budget vs actual)", None),
    ("5", "Cash forecast & runway", None),
    ("6", "Risk & controls check", None),
    ("7", "Decision lab (capital allocation & funding)", None),
    ("8", "What-if stress test", None),
    ("9", "Generate stakeholder report", None),
    ("10", "Activity history (audit log)", None),
    ("11", "Settings (profile, budget, thresholds)", None),
    ("12", "Switch business", None),
    ("0", "Exit", None),
]

SETTINGS_MENU = [
    ("1", "Business profile (name, opening cash, margin targets)", None),
    ("2", "Alert thresholds and assumptions", None),
    ("3", "Loans", None),
    ("4", "Budget", None),
    ("0", "Back", None),
]

DECISION_MENU = [
    ("1", "Compare uses of money (investment, new hire, paying down a loan)", None),
    ("2", "Compare ways to raise money (loan, line of credit, equity)", None),
    ("3", "View saved decisions", None),
    ("0", "Back", None),
]

# The stress-test menu: the 8 preset scenarios, then custom and saved ones.
STRESS_MENU = ([(str(number), label, None)
                for number, label in enumerate(scenarios.PRESETS.values(), start=1)]
               + [("9", "Custom scenario (combine several changes)", None),
                  ("10", "View saved scenarios", None),
                  ("0", "Back", None)])
PRESET_KEYS = {str(number): key for number, key in enumerate(scenarios.PRESETS, start=1)}

REPORT_MENU = [
    ("1", "Owner report: 3 things to know, P&L, budget, cash, risks, saved decisions", None),
    ("2", "Lender report: debt coverage, cash cushion, stress tests, a proposed loan", None),
    ("3", "Investor / board report: growth, margins, burn and runway, metrics, risks", None),
    ("4", "All three", None),
    ("0", "Back", None),
]
REPORT_AUDIENCES = {"1": ["owner"], "2": ["lender"], "3": ["investor"],
                    "4": ["owner", "lender", "investor"]}

PERFORMANCE_MENU = [
    ("1", "Monthly P&L (profit and loss)", None),
    ("2", "Budget vs actual", None),
    ("3", "Margin targets and industry KPIs", None),
    ("4", "Trend (last 12 months)", None),
    ("5", "Choose a different month", None),
    ("0", "Back", None),
]

BUDGET_MENU = [
    ("1", "Suggest a budget from your last 3 months (replaces the whole budget)", None),
    ("2", "Change one category's budget", None),
    ("3", "Raise or lower the whole budget by a percentage", None),
    ("0", "Back", None),
]

# One-line descriptions of the sample businesses (details in sample_data/PLANTED_ISSUES.md).
SAMPLE_DESCRIPTIONS = {
    "riverbend_coffee": "coffee shop, 18 months, healthy but seasonal",
    "nimbus_labs": "SaaS startup, 12 months, burning cash",
    "brightpath_agency": "marketing agency, 12 months, relies on one big client",
}

# Friendly names for audit log actions.
ACTION_LABELS = {
    "business_created": "Business created",
    "import": "Import",
    "rule_created": "Rule created",
    "category_assigned": "Categorized",
    "budget_saved": "Budget saved",
    "flag_reviewed": "Flag reviewed",
    "decision_saved": "Decision saved",
    "scenario_saved": "Scenario saved",
    "report_generated": "Report generated",
    "settings_changed": "Settings changed",
}

# Plain-English meaning of each category type, shown when the owner picks a category.
TYPE_LABELS = {
    "revenue": "sales income",
    "cogs": "cost of goods sold",
    "operating_expense": "operating expense",
    "payroll": "payroll",
    "tax": "tax",
    "debt_service": "loan payment",
    "capital_expenditure": "equipment or other big purchase",
    "owner_draw": "money the owner takes out",
    "financing": "investment or loan money received",
    "transfer": "move between your own accounts",
}

HISTORY_PAGE_SIZE = 15
PROBLEM_ROWS_SHOWN = 25     # rows with problems listed after an import (the rest are counted)
GROUPS_SHOWN = 20           # uncategorized groups listed at once, biggest first
GROUP_ROWS_SHOWN = 10       # transactions shown when one group is opened
TREND_MONTHS = 12           # months shown on the trend screen

# Plain-text markers for how serious something is (Windows-safe; CLAUDE.md 15.1 #7).
LEVEL_MARKERS = {"critical": "[CRITICAL]", "warning": "[WARNING]", "info": "[INFO]",
                 "ok": "[OK]", "good": "[OK]"}
PL_LABEL_WIDTH = 30         # width of the label column in the P&L table
ERROR_LOG = storage.BUSINESSES_DIR / "error_log.txt"


# ---------------------------------------------------------------------------
# Running screens safely
# ---------------------------------------------------------------------------

def menu_keys(items):
    """Return the keys of a menu, e.g. ["1", "2", "0"]."""
    return [key for key, _label, _step in items]


def log_unexpected_error():
    """Save the technical details of an unexpected error and show a short message."""
    try:
        ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(ERROR_LOG, "a", encoding="utf-8") as file:
            file.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n")
            file.write(traceback.format_exc())
        where = f"Technical details were saved to {ERROR_LOG}"
    except OSError:
        where = "The technical details couldn't be saved."
    print("\n  Sorry, something unexpected went wrong, so CashPilot stopped this action.")
    ui.print_wrapped(where)


def run_safely(screen, *args):
    """
    Run one screen. If the user cancels or something goes wrong, show a short
    message instead of an error dump and go back to the menu.
    Returns the screen's result, or None if it didn't finish.
    """
    try:
        return screen(*args)
    except Cancelled:
        print("\n  Cancelled. Nothing was changed.")
    except ProfileError as error:
        print("\n  That couldn't be saved:")
        ui.print_problems(error.problems)
    except StorageError as error:
        print("\n  File problem:")
        ui.print_wrapped(str(error), indent="    ")
    except ImportFileError as error:
        print("\n  That file couldn't be imported:")
        ui.print_wrapped(str(error), indent="    ")
    except RuleError as error:
        print("\n  That couldn't be saved:")
        ui.print_wrapped(str(error), indent="    ")
    except DecisionError as error:
        print("\n  That couldn't be calculated:")
        ui.print_problems(error.problems)
    except ScenarioError as error:
        print("\n  That scenario can't run:")
        ui.print_problems(error.problems)
    except Exception:  # last-resort safety net: never show a traceback to the user
        log_unexpected_error()
    ui.pause()
    return None


def plural(count, word, many=None):
    """
    Write a count with a word: 1 transaction, 5 transactions. For words that
    don't just add "s", give the plural too: plural(2, "category", "categories").
    """
    if count == 1:
        return f"{count:,} {word}"
    return f"{count:,} {many or word + 's'}"


# ---------------------------------------------------------------------------
# Welcome screen and business menu
# ---------------------------------------------------------------------------

def show_welcome():
    """Show the app name, purpose, intended user, and disclaimer."""
    ui.print_header(APP_TITLE)
    ui.print_wrapped(PURPOSE)
    print()
    ui.print_wrapped(INTENDED_USER)
    print()
    ui.print_wrapped(DISCLAIMER)
    print()
    ui.print_wrapped("New here? Choose 3 below to load a sample business and try every "
                     "feature with simulated data. Type q at any question to go back.")
    ui.print_rule("=")


def open_business(folder):
    """
    Load a business's profile and check its settings. Also runs the category
    rules on any saved transactions that are still Uncategorized (for example,
    ones imported before a rule existed). Returns the open business.
    """
    loaded = profile.load_profile(folder)
    profile.effective_settings(loaded, storage.load_config())
    try:
        template = profile.load_template(loaded["template_id"])
        count = categorizer.apply_rules_to_saved(folder, template)
    except StorageError:
        count = 0    # a damaged file is explained in the header and on the screens that use it
    if count:
        print(f"\n  Your category rules sorted {plural(count, 'transaction')} that were "
              f"{categorizer.UNCATEGORIZED}.")
    return {"folder": folder, "profile": loaded}


def open_business_screen():
    """Let the user pick a saved business."""
    ui.print_header("Open a business")
    businesses = storage.list_businesses()
    if not businesses:
        print("  No businesses saved yet. Create one (option 2) or load a sample (option 3).")
        ui.pause()
        return None
    labels = [b["business_name"] + ("  (sample)" if b["is_sample"] else "") for b in businesses]
    index = ui.ask_choice("Which business? (q to go back)", labels)
    return open_business(storage.business_folder(businesses[index]["slug"]))


def ask_business_name(current=None, own_slug=None):
    """Ask for a business name until it's usable (not blank, not already taken)."""
    while True:
        name = ui.ask_text("Business name", default=current)
        problem = profile.name_problem(name, own_slug=own_slug)
        if problem is None:
            return name
        ui.print_wrapped(problem)


def ask_setting(key, current):
    """Ask for a new value of one setting, using its label and allowed range."""
    label, kind, lowest, highest = profile.SETTING_RULES[key]
    if kind == "int":
        return ui.ask_int(label, lowest, highest, default=current)
    return ui.ask_float(label, lowest, highest, default=current)


def ask_loan():
    """Ask for one loan's details, asking again if they don't add up."""
    while True:
        print()
        name = ui.ask_text("Loan name (e.g. Equipment loan)")
        balance = ui.ask_float("Current balance, $", minimum=0.01)
        rate = ui.ask_float("Annual interest rate, %", 0, 100)
        payment = ui.ask_float("Monthly payment, $", minimum=0.01)
        months = ui.ask_int("Months left to pay", 1, 600)
        variable = ui.ask_yes_no("Can the interest rate change (variable rate)?", default=False)
        try:
            return profile.new_loan(name, balance, rate, payment, months, variable)
        except ProfileError as error:
            ui.print_problems(error.problems)
            print("  Let's enter this loan again (or type q to cancel).")


def create_business_screen():
    """Ask for a new business's details, confirm, and create it."""
    ui.print_header("Create a new business")
    ui.print_wrapped("Answer a few questions. Press Enter to accept a suggested value in "
                     "[brackets]. Type q at any question to cancel.")
    print()
    name = ask_business_name()

    templates = profile.list_templates()
    print("\n  Which industry template fits best?")
    choice = ui.ask_choice("Template", [template["name"] for template in templates])
    template_id = templates[choice]["template_id"]
    template = profile.load_template(template_id)
    ui.print_wrapped(template["description"], indent="    ")
    targets = template["default_targets"]
    config = storage.load_config()

    print("\n  Cash: CashPilot adds transactions dated after this date to this balance.")
    opening_cash = ui.ask_float("Current bank balance (all business accounts), $", minimum=0)
    opening_date = ui.ask_date("Balance as of (YYYY-MM-DD or MM/DD/YYYY)",
                               default=date.today().isoformat())

    print("\n  Targets and safety limits (suggested values come from the template):")
    gross = ui.ask_float("Target gross margin, %", 0, 100,
                         default=targets["target_gross_margin_pct"])
    net = ui.ask_float("Target net margin, %", 0, 100, default=targets["target_net_margin_pct"])
    settings = {key: ask_setting(key, config[key])
                for key in ("min_cash_cushion_months", "default_discount_rate",
                            "large_payment_threshold")}

    loans = []
    print()
    while ui.ask_yes_no("Add an existing business loan?" if not loans else "Add another loan?",
                        default=False):
        loans.append(ask_loan())

    new = profile.new_profile(name, template_id, opening_cash, opening_date,
                              gross, net, settings=settings, loans=loans)
    ui.print_header("Please check")
    print(f"  Business:        {new['business_name']}")
    print(f"  Template:        {template['name']}")
    print(f"  Bank balance:    {ui.format_money(opening_cash)} as of {opening_date}")
    print(f"  Margin targets:  gross {ui.format_pct(gross)}, net {ui.format_pct(net)}")
    print(f"  Cash cushion:    {ui.format_value(settings['min_cash_cushion_months'])} months")
    print(f"  Loans:           {len(loans)}")
    print()
    if not ui.ask_yes_no("Create this business?", default=True):
        print("  Not created. Nothing was saved.")
        ui.pause()
        return None
    folder = profile.create_business(new)
    print(f"\n  Created {new['business_name']}. You can change these values later in Settings.")
    ui.pause()
    return open_business(folder)


def load_sample_screen():
    """Load (or reopen, or reset) one of the sample businesses."""
    ui.print_header("Load a sample business")
    ui.print_wrapped("Sample businesses use SIMULATED data so you can try every feature "
                     "without your own bank file.")
    print()
    samples = profile.list_sample_businesses()
    labels = [f"{s['business_name']} - {SAMPLE_DESCRIPTIONS.get(s['slug'], '')}" for s in samples]
    slug = samples[ui.ask_choice("Which sample? (q to go back)", labels)]["slug"]

    if not profile.sample_is_loaded(slug):
        folder = profile.load_sample_business(slug)
        count = len(storage.load_transactions(folder))
        print(f"\n  Loaded. Its profile, budget, and {plural(count, 'transaction')} are ready.")
    else:
        print("\n  This sample is already loaded.")
        action = ui.ask_choice("What would you like to do?",
                               ["Open it as it is (keeps your changes)",
                                "Reset it to the original sample (erases your changes to it)"])
        if action == 1 and ui.ask_yes_no("Erase all changes to this sample?", default=False):
            profile.load_sample_business(slug, reset=True)
            print("  Reset to the original sample.")
    ui.pause()
    return open_business(storage.business_folder(slug))


def run_business_menu():
    """Show the business menu until the user exits."""
    while True:
        ui.print_header("Business menu")
        ui.print_menu(BUSINESS_MENU)
        choice = ui.ask_menu_key(menu_keys(BUSINESS_MENU))
        if choice == "0":
            return
        screens = {"1": open_business_screen, "2": create_business_screen,
                   "3": load_sample_screen}
        business = run_safely(screens[choice])
        if business is not None and run_main_menu(business) == "exit":
            return


# ---------------------------------------------------------------------------
# Main menu (a business is open)
# ---------------------------------------------------------------------------

def describe_transactions(transactions):
    """One line about the business's saved transactions, for the header."""
    if not transactions:
        return "none yet (choose 2 to import a bank file)"
    dates = [transaction["date"] for transaction in transactions]
    text = f"{len(transactions):,}, from {min(dates)} to {max(dates)}"
    waiting = len([t for t in transactions if t["category"] == categorizer.UNCATEGORIZED])
    if waiting:
        text += f" ({waiting:,} uncategorized)"
    return text


def print_business_header(business):
    """Show which business is open and the key facts available so far."""
    current = business["profile"]
    ui.print_header(f"{current['business_name']}")
    if current.get("is_sample"):
        print("  ** SIMULATED SAMPLE DATA **")
    template = profile.load_template(current["template_id"])
    print(f"  Template:      {template['name']}")
    try:
        transactions = storage.load_transactions(business["folder"])
    except StorageError as error:
        ui.print_wrapped(f"can't be read. {error}", indent=" " * 17,
                         first_indent="  Transactions:  ")
        ui.print_rule("-")
        return
    cash = statements.current_cash(current, transactions, categorizer.category_types(template))
    print(f"  Current cash:  {ui.format_money(cash)}")
    ui.print_wrapped(describe_transactions(transactions), indent=" " * 17,
                     first_indent="  Transactions:  ")
    if transactions:
        ui.print_wrapped(describe_status(business), indent=" " * 17,
                         first_indent="  Status:        ")
    ui.print_rule("-")


def describe_status(business):
    """The header's one-line status from the risk checks, e.g. "[WARNING] 5 warnings, 1 info"."""
    try:
        check, open_flags, _hidden = check_business(business, load_money_data(business))
    except (StorageError, ProfileError):
        return "the risk checks can't run (a file is damaged)"
    if check["month"] is None:
        return "the risk checks need one complete month of data"
    counts = insights.flag_counts(open_flags)
    level = "ok"
    for severity in risk.SEVERITY_ORDER:          # the most serious level that has a flag
        if counts[severity]:
            level = severity
            break
    return f"{LEVEL_MARKERS[level]} {insights.status_text(counts)} (see option 6)"


def run_main_menu(business):
    """
    Show the main menu for an open business until the user leaves.
    Returns "switch" to pick another business, or "exit" to quit.
    """
    while True:
        print_business_header(business)
        ui.print_menu(MAIN_MENU)
        choice = ui.ask_menu_key(menu_keys(MAIN_MENU))
        if choice == "0":
            return "exit"
        if choice == "12":
            return "switch"
        if choice == "1":
            run_safely(dashboard_screen, business)
        elif choice == "2":
            run_safely(import_screen, business)
        elif choice == "3":
            run_safely(review_screen, business)
        elif choice == "4":
            run_safely(performance_screen, business)
        elif choice == "5":
            run_safely(forecast_screen, business)
        elif choice == "6":
            run_safely(risk_screen, business)
        elif choice == "7":
            run_safely(decision_lab_screen, business)
        elif choice == "8":
            run_safely(stress_test_screen, business)
        elif choice == "9":
            run_safely(report_screen, business)
        elif choice == "10":
            run_safely(activity_history_screen, business)
        elif choice == "11":
            run_safely(settings_screen, business)


# ---------------------------------------------------------------------------
# Import transactions
# ---------------------------------------------------------------------------

def import_screen(business):
    """Import a bank CSV: check every row, show the report, and save if the owner agrees."""
    ui.print_header("Import transactions")
    ui.print_wrapped("Import a CSV file exported from your bank. It needs the columns date, "
                     "description, and amount (money in is positive, money out is negative). "
                     "The columns counterparty and account are optional.")
    print()
    ui.print_wrapped("Type the file's location, or drag the file into this window, then press "
                     "Enter. Example: sample_data/malformed_transactions.csv")
    path = importer.path_from_text(ui.ask_text("CSV file (q to cancel)", max_length=1000))
    template = profile.load_template(business["profile"]["template_id"])
    report = importer.check_file(path, storage.load_transactions(business["folder"]),
                                 categorizer.all_rules(business["folder"], template))
    print_import_summary(report)

    if report["problem_rows"]:
        print()
        if ui.ask_yes_no(f"Show the {plural(len(report['problem_rows']), 'row')} "
                         "with problems?", default=True):
            print_problem_rows(report["problem_rows"])

    new_count = len(report["transactions"])
    print()
    if new_count == 0:
        print("  Nothing new to import, so nothing was saved.")
    elif ui.ask_yes_no(f"Save {plural(new_count, 'new transaction')}?", default=True):
        importer.save_import(business["folder"], report)
        print(f"  Saved {plural(new_count, 'transaction')}.")
        if report["uncategorized"]:
            ui.print_wrapped(f"{plural(report['uncategorized'], 'transaction')} didn't match "
                             "any rule and can be sorted with option 3 (Review uncategorized).")
    else:
        print("  Not imported. Nothing was saved.")
    ui.pause()


def print_import_summary(report):
    """Show the import report's summary: what's ready to import and what was skipped."""
    new_count = len(report["transactions"])
    print()
    ui.print_wrapped(f"Import summary for {report['file_name']}")
    ui.print_rule("-")
    print(f"  Rows read:        {report['rows_read']:,}")
    print(f"  Ready to import:  {new_count:,}")
    if new_count:
        print(f"  Dates:            {report['first_date']} to {report['last_date']}")
        print(f"  Money in:         {ui.format_money(report['total_in'], cents=True)}")
        print(f"  Money out:        {ui.format_money(report['total_out'], cents=True)}")
        print(f"  Categorized:      {report['categorized']:,} by your rules, "
              f"{report['uncategorized']:,} left to review")
    print(f"  Skipped:          {report['skipped']:,}")
    for problem, count in report["problem_counts"].items():
        print(f"    {count:>6,}  {problem}")
    if report["duplicates"]:
        print(f"    {report['duplicates']:>6,}  duplicate "
              "(already saved, or repeated in this file)")
    if sum(report["problem_counts"].values()) > len(report["problem_rows"]):
        print("    (Some rows had more than one problem.)")
    if report["ignored_columns"]:
        ui.print_wrapped("Columns CashPilot doesn't use (ignored): "
                         + ", ".join(report["ignored_columns"]))


def show_value(text):
    """Show an original value from the file in quotes, or (blank)."""
    return f'"{text.strip()}"' if text.strip() else "(blank)"


def print_problem_rows(problem_rows):
    """List skipped rows: row number, what's wrong, and what the file says."""
    print("\n  Row numbers count the header as row 1, as in a spreadsheet.\n")
    for item in problem_rows[:PROBLEM_ROWS_SHOWN]:
        values = item["values"]
        text = (f"{'; '.join(item['problems'])}. In the file: date {show_value(values['date'])}, "
                f"description {show_value(values['description'])}, "
                f"amount {show_value(values['amount'])}")
        prefix = f"  Row {item['row']:>4}: "
        ui.print_wrapped(text, indent=" " * len(prefix), first_indent=prefix)
    hidden = len(problem_rows) - PROBLEM_ROWS_SHOWN
    if hidden > 0:
        print(f"  ...and {plural(hidden, 'more row')} with problems.")


# ---------------------------------------------------------------------------
# Review uncategorized transactions
# ---------------------------------------------------------------------------

def describe_group_amount(group):
    """A group's money in and out, e.g. "out $294" or "in $480, out $12"."""
    parts = []
    if group["money_in"]:
        parts.append(f"in {ui.format_money(group['money_in'])}")
    if group["money_out"]:
        parts.append(f"out {ui.format_money(group['money_out'])}")
    return ", ".join(parts)


def review_screen(business):
    """List the Uncategorized transactions in groups, biggest first, and sort the one picked."""
    template = profile.load_template(business["profile"]["template_id"])
    while True:
        transactions = storage.load_transactions(business["folder"])
        groups = categorizer.group_uncategorized(transactions)
        ui.print_header("Review uncategorized transactions")
        if not groups:
            print("  Every transaction has a category. Nothing to review.")
            ui.pause()
            return
        waiting = sum(len(group["transactions"]) for group in groups)
        ui.print_wrapped(f"{plural(waiting, 'transaction')} in {plural(len(groups), 'group')} "
                         "need a category. Similar descriptions are grouped together, biggest "
                         "amounts first.")
        print()
        shown = groups[:GROUPS_SHOWN]
        for number, group in enumerate(shown, start=1):
            print(f"  {number:>2}) {group['key'][:30]:<30} "
                  f"{plural(len(group['transactions']), 'transaction'):<16} "
                  f"{describe_group_amount(group)}")
        if len(groups) > GROUPS_SHOWN:
            print(f"      ...and {plural(len(groups) - GROUPS_SHOWN, 'smaller group')}, "
                  "shown as you sort these.")
        print("   0) Back")
        choice = ui.ask_menu_key([str(number) for number in range(len(shown) + 1)])
        if choice == "0":
            return
        run_safely(review_group_screen, business, template, shown[int(choice) - 1], transactions)


def print_transaction_row(transaction):
    """One transaction on one line: date, description, amount, and who (if known)."""
    who = f"  {transaction['counterparty'][:14]}" if transaction["counterparty"] else ""
    print(f"  {transaction['date']}  {transaction['description'][:36]:<36} "
          f"{ui.format_money(transaction['amount'], cents=True):>12}{who}")


def review_group_screen(business, template, group, transactions):
    """Show one group, ask for its category, and offer to save a rule for the future."""
    ui.print_header(f"Group: {group['key']}")
    for transaction in group["transactions"][:GROUP_ROWS_SHOWN]:
        print_transaction_row(transaction)
    hidden = len(group["transactions"]) - GROUP_ROWS_SHOWN
    if hidden > 0:
        print(f"  ...and {plural(hidden, 'more transaction')}")

    print("\n  Which category fits these transactions?")
    categories = categorizer.pickable_categories(template)
    labels = [f"{category['name']} - {TYPE_LABELS[category['type']]}" for category in categories]
    category = categories[ui.ask_choice("Category (q to cancel)", labels)]["name"]

    print()
    ui.print_wrapped("A rule remembers this choice: future transactions whose description "
                     "contains the rule's keyword get this category automatically.")
    folder = business["folder"]
    keyword = None
    if ui.ask_yes_no("Save a rule?", default=True):
        keyword = ask_rule_keyword(group, transactions)
    if keyword:
        count = categorizer.create_rule(folder, keyword, category, template)
        # If the keyword doesn't match every transaction in the group, set the rest too.
        count += categorizer.assign_group(folder, group["key"], category, template)
        print(f"\n  Rule saved. {plural(count, 'transaction')} now in {category}.")
    else:
        count = categorizer.assign_group(folder, group["key"], category, template)
        print(f"\n  {plural(count, 'transaction')} now in {category}. No rule was saved.")
    ui.pause()


def ask_rule_keyword(group, transactions):
    """
    Ask for the rule's keyword (suggesting the group's name) and show what it
    matches. If it reaches beyond this group, or misses part of it, the owner
    confirms before it's used. Returns the keyword, or None if the owner
    decides not to save a rule after all.
    """
    keyword = group["key"]
    size = len(group["transactions"])
    while True:
        keyword = categorizer.clean_keyword(ui.ask_text("Rule keyword", default=keyword,
                                                        max_length=100))
        problem = categorizer.keyword_problem(keyword)
        if problem:
            ui.print_wrapped(problem)
            continue
        matches = categorizer.matching_transactions(keyword, transactions)
        waiting = [t for t in matches if t["category"] == categorizer.UNCATEGORIZED]
        others = [t for t in waiting if categorizer.group_key(t["description"]) != group["key"]]
        in_group = len(waiting) - len(others)
        already = len(matches) - len(waiting)

        if in_group == size:
            text = "the transaction" if size == 1 else f"all {size} transactions"
            ui.print_wrapped(f"'{keyword}' matches {text} in this group.")
        else:
            ui.print_wrapped(f"'{keyword}' matches only {in_group} of the {size} transactions "
                             "in this group. The others get the category now, but future "
                             "ones like them won't.")
        if others:
            examples = ", ".join(sorted({t["description"] for t in others})[:3])
            ui.print_wrapped(f"It would also give this category to "
                             f"{plural(len(others), 'other uncategorized transaction')}, "
                             f"such as: {examples}.")
        if already:
            ui.print_wrapped(f"It also matches {plural(already, 'transaction')} that already "
                             "have a category. Those won't change, but future imports will "
                             "use your rule for transactions like them.")
        if in_group == size and not others and not already:
            return keyword
        if ui.ask_yes_no("Use this keyword?", default=False):
            return keyword
        if ui.ask_choice("What next?", ["Try a different keyword",
                                        "Don't save a rule (just categorize this group)"]) == 1:
            return None


# ---------------------------------------------------------------------------
# Budget & performance (P&L, budget vs actual, targets, KPIs, trend)
# ---------------------------------------------------------------------------

def load_money_data(business):
    """Load what the money screens need: template, category types, transactions, settings."""
    template = profile.load_template(business["profile"]["template_id"])
    return {
        "template": template,
        "types": categorizer.category_types(template),
        "transactions": storage.load_transactions(business["folder"]),
        "settings": profile.effective_settings(business["profile"], storage.load_config()),
    }


def signed_money(amount):
    """Money with a + for increases: 1234 -> "+$1,234", -50 -> "-$50"."""
    text = ui.format_money(amount)
    return "+" + text if round(amount) > 0 else text


def describe_uncategorized(pl):
    """Uncategorized money in a month, e.g. "out $185" or "in $480, out $50"."""
    parts = []
    if pl["uncategorized_in"]:
        parts.append(f"in {ui.format_money(pl['uncategorized_in'])}")
    if pl["uncategorized_out"]:
        parts.append(f"out {ui.format_money(pl['uncategorized_out'])}")
    return ", ".join(parts)


def signed_pct(value):
    """A percentage change with its sign: 12.34 -> "+12.3%". None -> ""."""
    return "" if value is None else f"{value:+.1f}%"


def ask_month(default, first, last):
    """Ask for a month written YYYY-MM, between the first and last months of the data."""
    while True:
        month = ui.ask_text("Month (YYYY-MM)", default=default, max_length=7)
        if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month) is None:
            print("  Please write the month like 2026-11.")
        elif not first <= month <= last:
            print(f"  Your data covers {statements.month_label(first)} to "
                  f"{statements.month_label(last)}. Please choose a month in that range.")
        else:
            return month


def performance_screen(business):
    """Budget & performance: a short summary of one month, with details on request."""
    data = load_money_data(business)
    transactions = data["transactions"]
    if not transactions:
        ui.print_header("Budget & performance")
        print("  No transactions yet. Import a bank file first (option 2 on the main menu).")
        ui.pause()
        return
    complete = statements.complete_months(transactions)
    dates = [transaction["date"] for transaction in transactions]
    first, last = statements.month_of(min(dates)), statements.month_of(max(dates))
    month = complete[-1] if complete else last
    screens = {"1": pl_screen, "2": budget_vs_actual_screen, "3": targets_screen,
               "4": trend_screen}
    while True:
        ui.print_header(f"Budget & performance - {business['profile']['business_name']}")
        print_month_summary(business, data, month, complete)
        print()
        ui.print_menu(PERFORMANCE_MENU)
        choice = ui.ask_menu_key(menu_keys(PERFORMANCE_MENU))
        if choice == "0":
            return
        if choice == "5":
            try:
                month = ask_month(month, first, last)
            except Cancelled:
                pass                       # keep the month that was showing
        else:
            run_safely(screens[choice], business, data, month)


def month_note(month, complete):
    """Say whether the data covers the whole month."""
    if complete and month == complete[-1]:
        return "latest complete month"
    if month in complete:
        return "complete month"
    return "partial month: your data doesn't cover all of it"


def target_text(row):
    """One margin vs its target, e.g. "gross 57.7% [X] target 65.0%"."""
    name = row["label"].split()[0].lower()            # "Gross margin" -> "gross"
    if row["met"] is None:
        return f"{name} N/A (no revenue)"
    mark = "[OK]" if row["met"] else "[X]"
    return (f"{name} {ui.format_pct(row['actual_pct'])} {mark} "
            f"target {ui.format_pct(row['target_pct'])}")


def print_month_summary(business, data, month, complete):
    """The few numbers that matter most for one month (summary first, details on request)."""
    transactions, types = data["transactions"], data["types"]
    label = statements.month_label(month)
    print(f"  {label} ({month_note(month, complete)})\n")
    pl = statements.monthly_pl(transactions, types, month)
    if pl["transaction_count"] == 0:
        print(f"  No transactions in {label}.")
        return

    print(f"  Revenue:          {revenue_change_text(data, month, pl)}")
    print(f"  Net cash income:  {ui.format_money(pl['net_cash_income'])} "
          f"(net margin {ui.format_pct(pl['net_margin_pct'])})")
    targets = statements.targets_check(pl, business["profile"])
    ui.print_wrapped("; ".join(target_text(row) for row in targets), indent=" " * 20,
                     first_indent="  Margins:          ")

    print(f"  Budget:           {budget_status_text(business, data, month)}")
    if pl["uncategorized_in"] or pl["uncategorized_out"]:
        ui.print_wrapped(f"Not included above: uncategorized money "
                         f"{describe_uncategorized(pl)} (sort it with option 3 on the main "
                         "menu).")


def revenue_change_text(data, month, pl):
    """This month's revenue and its change vs last month, e.g. "$41,138 (-29.9% vs Oct 2026)"."""
    text = ui.format_money(pl["revenue"])
    previous = statements.previous_month(month)
    before = statements.monthly_pl(data["transactions"], data["types"], previous)
    if before["transaction_count"]:
        _difference, pct = statements.change(pl["revenue"], before["revenue"])
        if pct is not None:
            text += f" ({signed_pct(pct)} vs {statements.month_label(previous)})"
    return text


def budget_status_text(business, data, month):
    """One line about the budget for a month, e.g. "[WARNING] 1 over budget, ..."."""
    budget = statements.load_budget(business["folder"], data["types"])
    if not budget:
        return "no budget yet (Settings > Budget)"
    rows = statements.budget_vs_actual(data["transactions"], data["types"], budget, month,
                                       data["settings"])
    over = len([row for row in rows if row["status"] == statements.OVER_BUDGET])
    under = len([row for row in rows if row["status"] == statements.UNDER_TARGET])
    if over or under:
        return (f"[WARNING] {over} over budget, "
                f"{plural(under, 'revenue category', 'revenue categories')} under target")
    return "[OK] every budgeted category is on track"


# --- Monthly P&L ----------------------------------------------------------

def print_pl_row(label, now, before, indent=2):
    """
    One P&L line: this month, last month, and the change in $ and %.
    `before` is None when last month has no data.
    """
    width = PL_LABEL_WIDTH - (indent - 2)
    before_text = change_text = pct_text = ""
    if before is not None:
        difference, pct = statements.change(now, before)
        before_text, change_text, pct_text = (ui.format_money(before), signed_money(difference),
                                               signed_pct(pct))
    print(" " * indent + label[:width - 1].ljust(width) + f"{ui.format_money(now):>11}"
          f"{before_text:>11}{change_text:>11}{pct_text:>9}")


def print_margin_row(label, now, before, has_before):
    """A margin line, with the change in percentage points ("pts")."""
    before_text = ui.format_pct(before) if has_before else ""
    change_text = f"{now - before:+.1f} pts" if now is not None and before is not None else ""
    print("  " + label.ljust(PL_LABEL_WIDTH) + f"{ui.format_pct(now):>11}{before_text:>11}"
          f"{change_text:>11}")


def print_pl_section(title, total_key, lines_key, pl, before):
    """A P&L total followed by its categories, biggest this month first."""
    print_pl_row(title, pl[total_key], before[total_key] if before else None)
    now_lines = pl[lines_key]
    before_lines = before[lines_key] if before else {}
    names = set(now_lines) | set(before_lines)            # categories in either month
    for name in sorted(names, key=lambda n: (-now_lines.get(n, 0.0), n)):
        print_pl_row(name, now_lines.get(name, 0.0),
                     before_lines.get(name, 0.0) if before else None, indent=6)


def pl_screen(business, data, month):
    """The monthly P&L with last month and the change next to it (spec section 6.2)."""
    transactions, types = data["transactions"], data["types"]
    label = statements.month_label(month)
    ui.print_header(f"Monthly P&L - {label} (cash basis)")
    pl = statements.monthly_pl(transactions, types, month)
    if pl["transaction_count"] == 0:
        print(f"  No transactions in {label}, so there's nothing to show.")
        ui.pause()
        return
    previous = statements.previous_month(month)
    before = statements.monthly_pl(transactions, types, previous)
    if before["transaction_count"] == 0:
        before = None                      # no data for last month: show this month only
    if month not in statements.complete_months(transactions):
        ui.print_wrapped(f"Note: your data doesn't cover all of {label}, so this month is "
                         "incomplete.")
    heading = [label, statements.month_label(previous), "Change", "%"] if before else [label]
    print(" " * (PL_LABEL_WIDTH + 2) + "".join(f"{text:>11}" for text in heading[:3])
          + (f"{heading[3]:>9}" if before else ""))

    print_pl_section("Revenue", "revenue", "revenue_lines", pl, before)
    print_pl_section("Cost of goods sold (COGS)", "cogs", "cogs_lines", pl, before)
    print_pl_row("Gross profit", pl["gross_profit"], before["gross_profit"] if before else None)
    print_margin_row("Gross margin", pl["gross_margin_pct"],
                     before["gross_margin_pct"] if before else None, before is not None)
    print_pl_section("Operating expenses", "operating_expenses", "operating_expense_lines",
                     pl, before)
    for title, key in (("Operating income", "operating_income"),
                       ("Debt service (loan payments)", "debt_service"),
                       ("Net cash income", "net_cash_income")):
        print_pl_row(title, pl[key], before[key] if before else None)
    print_margin_row("Net margin", pl["net_margin_pct"],
                     before["net_margin_pct"] if before else None, before is not None)

    print("\n  Memo: cash that moved but isn't part of operating profit")
    for title, key in (("Equipment purchases (capex)", "capex"), ("Owner draws", "owner_draws"),
                       ("Investment & loan money in", "financing_in")):
        print_pl_row(title, pl[key], before[key] if before else None)
    if pl["uncategorized_in"] or pl["uncategorized_out"]:
        ui.print_wrapped(f"Uncategorized, not in the P&L yet: money "
                         f"{describe_uncategorized(pl)}. Sort it with option 3 on the main menu.")
    print()
    ui.print_wrapped("Cash basis: money is counted when it went in or out of the bank. "
                     "Transfers between your own accounts are left out.")
    ui.pause()


# --- Budget vs actual ------------------------------------------------------

def budget_vs_actual_screen(business, data, month):
    """Each budgeted category: budget, actual, variance, and status (spec section 6.3)."""
    label = statements.month_label(month)
    ui.print_header(f"Budget vs actual - {label}")
    budget = statements.load_budget(business["folder"], data["types"])
    if not budget:
        ui.print_wrapped("No budget yet. Set one up in Settings (option 11), then Budget. "
                         "CashPilot can suggest one from your last 3 months.")
        ui.pause()
        return
    settings = data["settings"]
    rows = statements.budget_vs_actual(data["transactions"], data["types"], budget, month,
                                       settings)
    over = [row["category"] for row in rows if row["status"] == statements.OVER_BUDGET]
    under = [row["category"] for row in rows if row["status"] == statements.UNDER_TARGET]
    if over:
        ui.print_wrapped("[WARNING] Over budget: " + ", ".join(over))
    if under:
        ui.print_wrapped("[WARNING] Revenue under target: " + ", ".join(under))
    if not over and not under:
        print("  [OK] Every budgeted category is on track.")
    ui.print_wrapped(f"(Costs are over budget when more than "
                     f"{ui.format_value(settings['budget_overrun_pct'])}% over. Revenue is under "
                     f"target when more than {ui.format_value(settings['revenue_shortfall_pct'])}%"
                     " below.)")
    print()
    print(f"  {'Category':<26}{'Budget':>9}{'Actual':>9}{'Variance':>10}{'%':>9}  Status")
    section = None
    for row in rows:
        row_section = "Revenue" if row["type"] == "revenue" else "Costs"
        if row_section != section:
            section = row_section
            print(f"  -- {section} --")
        budget_text = "-" if row["budget"] is None else ui.format_money(row["budget"])
        variance_text = "-" if row["variance"] is None else signed_money(row["variance"])
        pct_text = signed_pct(row["variance_pct"]) or "-"
        actual_text = ui.format_money(row["actual"])
        print(f"  {row['category'][:25]:<26}{budget_text:>9}{actual_text:>9}"
              f"{variance_text:>10}{pct_text:>9}  {row['status']}")
    ui.pause()


# --- Margin targets and KPIs ---------------------------------------------

def targets_screen(business, data, month):
    """Gross and net margin against the owner's targets, then the template's industry KPIs."""
    label = statements.month_label(month)
    ui.print_header(f"Margin targets and industry KPIs - {label}")
    pl = statements.monthly_pl(data["transactions"], data["types"], month)
    if pl["transaction_count"] == 0:
        print(f"  No transactions in {label}, so there's nothing to show.")
        ui.pause()
        return
    for row in statements.targets_check(pl, business["profile"]):
        if row["met"] is None:
            mark, result = "N/A", "no revenue this month"
        elif row["met"]:
            mark, result = "[OK]", "meets your target"
        else:
            mark, result = "[X]", "below your target"
        print(f"  {mark:<5} {row['label']:<13}{ui.format_pct(row['actual_pct']):>8}   "
              f"target {ui.format_pct(row['target_pct'])}: {result}")

    print(f"\n  Industry KPIs ({data['template']['name']})\n")
    position = forecast.cash_position(business["profile"], data["transactions"], data["types"],
                                      data["settings"], month)
    for kpi in statements.kpis(data["transactions"], data["types"], data["template"], month,
                               data["settings"], position):
        if kpi["value"] is None:
            value_text = "N/A"
        elif kpi["unit"] == "$":
            value_text = ui.format_money(kpi["value"])
        elif kpi["unit"] == "months":
            value_text = f"{kpi['value']:.1f} months"
        else:
            value_text = ui.format_pct(kpi["value"])
        ui.print_wrapped(f"{kpi['label']}: {value_text}")
        ui.print_wrapped(kpi["description"], indent="      ")
        if kpi["note"]:
            ui.print_wrapped(f"({kpi['note']})", indent="      ")
        print()
    ui.pause()


# --- Trend -------------------------------------------------------------------

def trend_screen(business, data, month):
    """Revenue, expenses, and net cash income for up to 12 complete months."""
    months = [m for m in statements.complete_months(data["transactions"]) if m <= month]
    months = months[-TREND_MONTHS:]
    ui.print_header("Trend")
    if not months:
        print(f"  There are no complete months up to {statements.month_label(month)} yet.")
        ui.pause()
        return
    rows = statements.trend(data["transactions"], data["types"], months)
    first, last = statements.month_label(months[0]), statements.month_label(months[-1])
    positive = len([row for row in rows if row["net_cash_income"] > 0])
    highest = max(rows, key=lambda row: row["revenue"])
    lowest = min(rows, key=lambda row: row["revenue"])
    ui.print_wrapped(f"{first} to {last}: net cash income was positive in {positive} of "
                     f"{len(rows)} months. Highest revenue: "
                     f"{statements.month_label(highest['month'])} "
                     f"({ui.format_money(highest['revenue'])}); lowest: "
                     f"{statements.month_label(lowest['month'])} "
                     f"({ui.format_money(lowest['revenue'])}).")
    print()
    print(f"  {'Month':<12}{'Revenue':>12}{'Expenses':>12}{'Net cash income':>18}")
    for row in rows:
        print(f"  {statements.month_label(row['month']):<12}{ui.format_money(row['revenue']):>12}"
              f"{ui.format_money(row['expenses']):>12}"
              f"{ui.format_money(row['net_cash_income']):>18}")
    count = len(rows)
    print(f"  {'Average':<12}"
          f"{ui.format_money(sum(row['revenue'] for row in rows) / count):>12}"
          f"{ui.format_money(sum(row['expenses'] for row in rows) / count):>12}"
          f"{ui.format_money(sum(row['net_cash_income'] for row in rows) / count):>18}")
    print()
    ui.print_wrapped("Expenses = cost of goods sold + operating expenses + loan payments. "
                     "Equipment purchases and owner draws aren't included.")
    ui.pause()


# ---------------------------------------------------------------------------
# Cash forecast & runway
# ---------------------------------------------------------------------------

def forecast_screen(business):
    """The key cash numbers and the assumptions first; the month-by-month table on request."""
    data = load_money_data(business)
    settings = data["settings"]
    ui.print_header(f"Cash forecast & runway - {business['profile']['business_name']}")
    result = forecast.build_forecast(business["profile"], data["transactions"], data["types"],
                                     settings)
    if result is None:
        ui.print_wrapped("CashPilot needs at least one full month of transactions to make a "
                         "forecast. Import more data first (option 2 on the main menu).")
        ui.pause()
        return
    if result["limited_data"]:
        complete = len(statements.complete_months(data["transactions"]))
        ui.print_wrapped(f"[WARNING] Limited data: only {plural(complete, 'complete month')}, so "
                         "this forecast is less reliable.")
        print()
    print_cash_summary(result, settings)
    print("\n  Assumptions:")
    for line in result["assumptions"]:
        ui.print_wrapped(line, indent="      ", first_indent="    - ")
    print()
    if ui.ask_yes_no(f"Show the month-by-month projection ({len(result['months'])} months)?",
                     default=False):
        print_projection(result)
    ui.pause()


def print_cash_summary(result, settings):
    """Current cash, burn, runway, the cushion check, and where cash ends up."""
    lookback = result["lookback"]
    period = f"{statements.month_label(lookback[0])} to {statements.month_label(lookback[-1])}"
    print(f"  Current cash:            {ui.format_money(result['start_cash'])}")
    print(f"  Average net cash flow:   {signed_money(result['average_net_cash_flow'])} a month "
          f"({period})")
    if result["burn_rate"] > 0:
        level = forecast.runway_level(result, settings)
        limit = {"critical": settings["runway_critical_months"],
                 "warning": settings["runway_warning_months"]}.get(level)
        why = f" (below your {limit:g}-month {level} level)" if limit is not None else ""
        print(f"  Burn rate:               {ui.format_money(result['burn_rate'])} a month")
        print(f"  Runway:                  {result['runway_months']:.1f} months "
              f"{LEVEL_MARKERS[level]}{why}")
    else:
        print("  Runway:                  [OK] Cash-flow positive: no runway limit at the "
              "current pace")
    print(f"  Cash cushion:            {ui.format_money(result['cushion'])} "
          f"({settings['min_cash_cushion_months']:g} months of operating costs)")

    breach = result["cushion_breach"]
    if breach is None:
        cushion_text = (f"[OK] Projected cash stays above your cushion for the next "
                        f"{len(result['months'])} months.")
    else:
        cushion_text = (f"{LEVEL_MARKERS[forecast.cushion_level(result)]} Projected cash falls "
                        f"below your cushion in {statements.month_label(breach['month'])} "
                        f"({plural(breach['number'], 'month')} from now).")
        if result["below_cushion_now"]:
            cushion_text += " Cash is already below the cushion now."
    ui.print_wrapped(cushion_text)
    zero = result["zero_cash"]
    if zero is not None:
        ui.print_wrapped(f"[CRITICAL] At this pace, cash would run out (go below $0) in "
                         f"{statements.month_label(zero['month'])} "
                         f"({plural(zero['number'], 'month')} from now).")
    last = result["months"][-1]
    print(f"  Projected cash in {statements.month_label(last['month'])}: "
          f"{ui.format_money(last['ending_cash'])}")


def print_projection(result):
    """The month-by-month projection, marking months below the cushion or below $0."""
    print()
    print(f"  {'Month':<10}{'Cash in':>12}{'Cash out':>12}{'Net':>12}{'Ending cash':>14}")
    for row in result["months"]:
        if row["ending_cash"] < 0:
            note = "  below $0"
        elif row["ending_cash"] < result["cushion"]:
            note = "  below cushion"
        else:
            note = ""
        print(f"  {statements.month_label(row['month']):<10}"
              f"{ui.format_money(row['cash_in']):>12}{ui.format_money(row['cash_out']):>12}"
              f"{signed_money(row['net']):>12}{ui.format_money(row['ending_cash']):>14}{note}")


# ---------------------------------------------------------------------------
# Risk checks, the dashboard, and the Risk & controls screen
# ---------------------------------------------------------------------------

def check_business(business, data):
    """
    Run every risk check and apply the owner's reviews.
    Returns (check result, open flags, number of hidden flags).
    """
    budget = statements.load_budget(business["folder"], data["types"])
    check = risk.run_checks(business["profile"], data["transactions"], data["types"], budget,
                            data["settings"])
    open_flags, hidden = risk.apply_reviews(check["flags"], risk.load_reviews(business["folder"]))
    return check, open_flags, hidden


def dashboard_screen(business):
    """The 3 things to know first, then the key numbers at a glance (spec section 5)."""
    data = load_money_data(business)
    ui.print_header(f"Dashboard - {business['profile']['business_name']}")
    if not data["transactions"]:
        ui.print_wrapped("No transactions yet. Import a bank file (option 2), or load a sample "
                         "business from the business menu to try CashPilot.")
        ui.pause()
        return
    check, open_flags, _hidden = check_business(business, data)
    month = check["month"]
    if month is None:
        ui.print_wrapped(risk.NEED_DATA_NOTE)
        print(f"\n  Current cash: {ui.format_money(current_cash_of(business, data))}")
        ui.pause()
        return

    budget = statements.load_budget(business["folder"], data["types"])
    good_news = insights.positives(business["profile"], data["transactions"], data["types"],
                                   budget, data["settings"])
    print_three_things(insights.three_things(open_flags, good_news))

    print("\n  At a glance")
    pl = statements.monthly_pl(data["transactions"], data["types"], month)
    result = forecast.build_forecast(business["profile"], data["transactions"], data["types"],
                                     data["settings"])
    print(f"    Current cash:      {ui.format_money(result['start_cash'])}")
    if result["runway_months"] is None:
        print("    Runway:            [OK] cash-flow positive, no runway limit")
    else:
        level = forecast.runway_level(result, data["settings"])
        print(f"    Runway:            {result['runway_months']:.1f} months {LEVEL_MARKERS[level]}")
    print(f"    Revenue:           {revenue_change_text(data, month, pl)}")
    before = statements.monthly_pl(data["transactions"], data["types"],
                                   statements.previous_month(month))
    net_text = ui.format_money(pl["net_cash_income"])
    if before["transaction_count"]:
        net_text += (f" (vs {ui.format_money(before['net_cash_income'])} in "
                     f"{statements.month_label(before['month'])})")
    print(f"    Net cash income:   {net_text}")
    ui.print_wrapped(budget_status_text(business, data, month), indent=" " * 23,
                     first_indent="    Budget:            ")
    counts = insights.flag_counts(open_flags)
    print(f"    Open flags:        {insights.status_text(counts)} (details: option 6)")
    print(f"\n  Figures are for {statements.month_label(month)}, the latest complete month.")
    ui.pause()


def current_cash_of(business, data):
    """Current cash for an open business (opening cash + transactions since, no transfers)."""
    return statements.current_cash(business["profile"], data["transactions"], data["types"])


def print_three_things(result):
    """Print the "3 things to know" list."""
    print("  3 things to know\n")
    if result["headline"]:
        print(f"  [OK] {result['headline']}")
    for number, item in enumerate(result["items"], start=1):
        prefix = f"  {number}. {LEVEL_MARKERS[item['level']]} "
        ui.print_wrapped(item["text"], indent=" " * 7, first_indent=prefix)
        if item["detail"]:
            ui.print_wrapped(item["detail"], indent=" " * 7)


def risk_screen(business):
    """List the open flags (most serious first) and let the owner review them one by one."""
    data = load_money_data(business)
    while True:
        check, open_flags, hidden = check_business(business, data)
        ui.print_header(f"Risk & controls check - {business['profile']['business_name']}")
        if check["month"] is None:
            ui.print_wrapped(risk.NEED_DATA_NOTE)
            ui.pause()
            return
        ui.print_wrapped(f"Checked {statements.month_label(check['month'])} (margins, spikes, "
                         f"budget) and {risk.period_text(check['lookback'])} (payments, "
                         "concentration, debt coverage), plus your cash forecast.")
        counts = insights.flag_counts(open_flags)
        summary = f"Open flags: {insights.status_text(counts)}."
        if hidden:
            summary += (f" {plural(hidden, 'reviewed flag')} hidden (a reviewed flag comes "
                        "back if its numbers change).")
        print()
        ui.print_wrapped(summary)
        print()
        if not open_flags:
            print("  [OK] No open flags.")
        for number, flag in enumerate(open_flags, start=1):
            status = "  (Needs action)" if flag["review"] else ""
            prefix = f"  {number:>2}) {LEVEL_MARKERS[flag['severity']]:<11}"
            ui.print_wrapped(flag["title"] + status, indent=" " * len(prefix),
                             first_indent=prefix)
        if check["unavailable"]:
            print("\n  Couldn't check:")
            for note in check["unavailable"]:
                ui.print_wrapped(note, indent="      ", first_indent="    - ")
        print("\n   0) Back")
        choice = ui.ask_menu_key([str(n) for n in range(len(open_flags) + 1)])
        if choice == "0":
            return
        run_safely(flag_screen, business, open_flags[int(choice) - 1])


def flag_screen(business, flag):
    """One flag in full: what, why, the safeguard, and the owner's review."""
    ui.print_header(f"{LEVEL_MARKERS[flag['severity']]} {flag['title']}")
    print(f"  Area: {flag['area']}\n")
    for heading, text in (("What was found", flag["found"]), ("Why it matters", flag["why"]),
                          ("What to consider", flag["safeguard"])):
        print(f"  {heading}:")
        ui.print_wrapped(text, indent="    ")
        print()
    review = flag["review"]
    if review:
        note = f' Note: "{review["note"]}"' if review["note"] else ""
        ui.print_wrapped(f"Your review: {risk.REVIEW_LABELS[review['decision']]} on "
                         f"{review['date']}.{note}")
        print()
    options = ["Reviewed - OK (hide it)", "Needs action (keep it on the list)",
               "Dismiss (hide it)", "Back without reviewing"]
    choice = ui.ask_choice("Your review (q to cancel)", options)
    if choice == 3:
        return
    decision = ["reviewed_ok", "needs_action", "dismissed"][choice]
    note = ui.ask_text("Note (optional, press Enter to skip)", allow_blank=True, max_length=200)
    risk.review_flag(business["folder"], flag, decision, note)
    print(f"  Saved: {risk.REVIEW_LABELS[decision]}.")
    ui.pause()


# ---------------------------------------------------------------------------
# Decision lab
# ---------------------------------------------------------------------------

def format_irr(irr):
    """IRR for display: "12.3%", "over 1,000%" for huge values, or "N/A"."""
    if irr is None:
        return "N/A"
    if irr > 10:                    # 10 = 1,000% a year
        return "over 1,000%"
    return f"{irr * 100:.1f}%"


def format_runway(months):
    """Runway for display: "8.4 mo", or "no limit" when cash flow is positive."""
    return "no limit" if months is None else f"{months:.1f} mo"


def criterion_marker(passed):
    """[OK] / [X] / N/A for one criterion."""
    if passed is None:
        return "N/A"
    return "[OK]" if passed else "[X]"


def decision_lab_screen(business):
    """Decision lab menu: compare uses of money, ways to raise money, or saved decisions."""
    data = load_money_data(business)
    start = decisions.starting_point(business["profile"], data["transactions"], data["types"],
                                     data["settings"])
    while True:
        ui.print_header(f"Decision lab - {business['profile']['business_name']}")
        ui.print_wrapped("Compare where to put money and how to pay for it. CashPilot checks "
                         "each option against your own criteria; it doesn't tell you what to do.")
        print()
        if start is None:
            ui.print_wrapped("CashPilot needs at least one complete month of transactions "
                             "before it can compare decisions.")
        else:
            dscr = "no debt" if start["dscr"] is None else f"{start['dscr']:.2f}"
            ui.print_wrapped(f"Today: cash {ui.format_money(start['cash'])}; average net cash "
                             f"flow {signed_money(start['average_net_cash_flow'])} a month; "
                             f"runway {format_runway(start['runway_months'])}; cushion "
                             f"{ui.format_money(start['cushion'])}; debt coverage (DSCR) "
                             f"{dscr}.")
        print()
        ui.print_menu(DECISION_MENU)
        choice = ui.ask_menu_key(menu_keys(DECISION_MENU))
        if choice == "0":
            return
        if choice == "3":
            run_safely(saved_decisions_screen, business)
        elif start is None:
            print("  Import at least one complete month of transactions first.")
            ui.pause()
        elif choice == "1":
            run_safely(capital_screen, business, data, start)
        else:
            run_safely(funding_screen, business, data, start)


# --- Compare uses of money -------------------------------------------------

def capital_screen(business, data, start):
    """Add 1 to 4 options, then compare them side by side."""
    settings = data["settings"]
    ui.print_header("Compare uses of money")
    ui.print_wrapped(f"Add 1 to {decisions.MAX_OPTIONS} options to compare. Type q at any "
                     "question to cancel.")
    kinds = ["Investment or purchase", "New hire"]
    if business["profile"]["loans"]:
        kinds.append("Pay down a loan")
    options = []
    while len(options) < decisions.MAX_OPTIONS:
        print(f"\n  Option {len(options) + 1}")
        choices = kinds + (["Done adding options - compare them"] if options else [])
        kind = ui.ask_choice("What kind of option?", choices)
        if kind == len(kinds):
            break
        try:
            if kind == 0:
                options.append(ask_investment())
            elif kind == 1:
                options.append(ask_hire(settings))
            else:
                options.append(ask_paydown(business["profile"]["loans"]))
        except DecisionError as error:
            ui.print_problems(error.problems)
            print("  That option wasn't added. Let's try again.")

    results = decisions.compare_options(options, start, settings)
    assumptions = decisions.capital_assumptions(start, settings, options)
    print_capital_results(results, start, assumptions)
    print()
    if ui.ask_yes_no("Save this comparison (for your reports)?", default=False):
        decisions.save_decision(business["folder"], decisions.capital_record(results, assumptions))
        print("  Saved.")
    ui.pause()


def ask_investment():
    """Ask for an investment or purchase."""
    name = ui.ask_text("Short name (e.g. Second espresso machine)", max_length=40)
    upfront = ui.ask_float("Upfront cost, $", minimum=0)
    monthly_in = ui.ask_float("Extra money in each month (more sales or savings), $", minimum=0)
    monthly_cost = ui.ask_float("Extra cost each month, $", minimum=0, default=0)
    life = ui.ask_int("Useful life, months", 1, decisions.MAX_MONTHS)
    salvage = ui.ask_float("What it's worth at the end (salvage value), $", minimum=0, default=0)
    loan = None
    if upfront > 0 and ui.ask_yes_no("Pay for it with a new loan?", default=False):
        rate = ui.ask_float("Loan interest rate, % a year", 0, 100)
        months = ui.ask_int("Loan term, months", 1, decisions.MAX_MONTHS)
        loan = {"annual_rate_pct": rate, "months": months}
    return decisions.investment_option(name, upfront, monthly_in, monthly_cost, life, salvage,
                                       loan)


def ask_hire(settings):
    """Ask for a new hire."""
    name = ui.ask_text("Short name (e.g. Barista)", max_length=40)
    salary = ui.ask_float("Monthly salary, $", minimum=0.01)
    burden = ui.ask_float("Burden rate for payroll taxes and benefits, %", 0, 100,
                          default=settings["payroll_burden_pct"])
    benefit = ui.ask_float("Revenue or savings the hire brings each month, $ (0 if none)",
                           minimum=0, default=0)
    months = ui.ask_int("Months to look at", 1, decisions.MAX_MONTHS,
                        default=settings["max_payback_months"])
    start_month = ui.ask_int("Start month (1 = next month)", 1, months, default=1)
    hiring_cost = ui.ask_float("One-time hiring cost, $", minimum=0, default=0)
    return decisions.hire_option(name, salary, burden, benefit, start_month, months, hiring_cost)


def ask_paydown(loans):
    """Ask which loan to pay down and by how much."""
    index = ui.ask_choice("Which loan?", [describe_loan(loan) for loan in loans])
    loan = loans[index]
    balance = ui.format_money(loan["balance"], cents=True)
    extra = ui.ask_float(f"Extra payment now, $ (up to {balance})", minimum=0.01,
                         maximum=loan["balance"])
    short_name = loan["name"].split(" (")[0]          # leave out a bank name in brackets
    name = ui.ask_text("Short name", default=f"Pay down {short_name}"[:40], max_length=40)
    return decisions.paydown_option(name, loan, extra)


def print_table(row_labels, columns, label_width=24, column_width=14):
    """
    Print a side-by-side table. `columns` is a list of (heading, [cell text per row]).
    """
    print(" " * (label_width + 2) + "".join(f"{heading[:column_width - 1]:>{column_width}}"
                                            for heading, _cells in columns))
    for number, label in enumerate(row_labels):
        cells = "".join(f"{cells[number]:>{column_width}}" for _heading, cells in columns)
        print(f"  {label:<{label_width}}{cells}")


def print_capital_results(results, start, assumptions):
    """The side-by-side comparison, each option's criteria, and the assumptions."""
    ui.print_header("Comparison")
    for rank, result in enumerate(results, start=1):
        print(f"  #{rank}  {result['name']} ({decisions.KIND_LABELS[result['kind']]})")
    print()
    rows = ["Upfront cash", "Monthly cash effect", "Payback", "NPV", "IRR (per year)",
            "Cash after paying", "Lowest cash (12 months)", "Runway after", "DSCR after",
            "Meets all your criteria"]
    columns = []
    for rank, result in enumerate(results, start=1):
        upfront = ui.format_money(result["upfront_cash"])
        if result["option"]["loan"]:
            upfront += " (loan)"
        payback = result["payback_months"]
        columns.append((f"#{rank}", [
            upfront,
            signed_money(result["cash_impact"]),
            "N/A" if payback is None else f"{payback} mo",
            ui.format_money(result["npv"]),
            format_irr(result["irr"]),
            ui.format_money(result["cash_after"]),
            ui.format_money(result["lowest_cash"]),
            format_runway(result["runway_months"]),
            "-" if result["dscr_after"] is None else f"{result['dscr_after']:.2f}",
            "Yes" if result["meets_all"] else "No",
        ]))
    print_table(rows, columns)

    print()
    for rank, result in enumerate(results, start=1):
        print(f"  #{rank} {result['name']}")
        for row in result["criteria"]:
            ui.print_wrapped(f"{row['label']}: {row['detail']}", indent=" " * 11,
                             first_indent=f"    {criterion_marker(row['passed']):<6} ")
        details = result["option"]["details"]
        if result["kind"] == "paydown":
            ui.print_wrapped(f"Saves {ui.format_money(details['interest_saved'])} of interest; "
                             f"the loan ends {plural(details['months_saved'], 'month')} sooner, "
                             f"freeing {ui.format_money(details['monthly_payment'])} a month "
                             "after that.", indent=" " * 11, first_indent=" " * 11)
        print()
    ui.print_wrapped(decisions.RANKING_NOTE)
    print("\n  Assumptions:")
    for line in assumptions:
        ui.print_wrapped(line, indent="      ", first_indent="    - ")


# --- Compare ways to raise money -----------------------------------------

def funding_screen(business, data, start):
    """Compare a bank loan, a line of credit, and equity for the same amount."""
    settings = data["settings"]
    ui.print_header("Compare ways to raise money")
    ui.print_wrapped("Compare a bank loan, a line of credit, and selling part of the company "
                     "(equity) for the same amount. Type q at any question to cancel.")
    print()
    amount = ui.ask_float("Amount to raise, $", minimum=0.01)
    loan_terms = credit_rate = pre_money = None
    if ui.ask_yes_no("Include a bank loan?", default=True):
        loan_terms = {"annual_rate_pct": ui.ask_float("Loan interest rate, % a year", 0, 100),
                      "months": ui.ask_int("Loan term, months", 1, decisions.MAX_MONTHS,
                                           default=60)}
    if ui.ask_yes_no("Include a line of credit?", default=True):
        credit_rate = ui.ask_float("Line of credit interest rate, % a year", 0, 100)
    if ui.ask_yes_no("Include an equity raise?", default=True):
        pre_money = ui.ask_float("What the company is worth before the investment "
                                 "(pre-money valuation), $", minimum=0.01)
    results = decisions.compare_funding(amount, start, settings, loan_terms, credit_rate,
                                        pre_money)
    assumptions = decisions.funding_assumptions(start, settings)
    print_funding_results(amount, results, start, assumptions)
    print()
    if ui.ask_yes_no("Save this comparison (for your reports)?", default=False):
        decisions.save_decision(business["folder"],
                                decisions.funding_record(amount, results, assumptions))
        print("  Saved.")
    ui.pause()


def print_funding_results(amount, results, start, assumptions):
    """The side-by-side funding table, the plain-English trade-offs, and the assumptions."""
    ui.print_header(f"Ways to raise {ui.format_money(amount)}")
    dscr_now = "no debt" if start["dscr"] is None else f"{start['dscr']:.2f}"
    ui.print_wrapped(f"Now: cash {ui.format_money(start['cash'])}, runway "
                     f"{format_runway(start['runway_months'])}, debt coverage (DSCR) {dscr_now}.")
    print()
    rows = ["Monthly cost", "Total interest", "Ownership you keep", "Cash afterwards",
            "Runway afterwards", "DSCR afterwards", "Affordable for you"]
    columns = []
    for result in results:
        affordable = {True: "Yes", False: "No", None: "-"}[result["meets_all"]]
        columns.append((result["name"], [
            ui.format_money(result["monthly_cost"]),
            "-" if result["total_interest"] is None else ui.format_money(result["total_interest"]),
            f"{100 - result['ownership_sold_pct']:.1f}%",
            ui.format_money(result["cash_after"]),
            format_runway(result["runway_months"]),
            "no debt" if result["dscr_after"] is None else f"{result['dscr_after']:.2f}",
            affordable,
        ]))
    print_table(rows, columns, column_width=17)
    print()
    for result in results:
        ui.print_wrapped(result["summary"], indent="      ",
                         first_indent=f"  {result['name']}: ")
        print()
    ui.print_wrapped("This is decision support, not advice. Talk to a qualified professional "
                     "before borrowing or selling part of the company.")
    print("\n  Assumptions:")
    for line in assumptions:
        ui.print_wrapped(line, indent="      ", first_indent="    - ")


# --- Saved decisions -------------------------------------------------------

def saved_decisions_screen(business):
    """List saved decisions, newest first, and show the one picked."""
    records = list(reversed(decisions.load_decisions(business["folder"])))
    while True:
        ui.print_header("Saved decisions")
        if not records:
            print("  No saved decisions yet. Save a comparison to see it here and in reports.")
            ui.pause()
            return
        for number, record in enumerate(records, start=1):
            ui.print_wrapped(record["title"], indent=" " * 18,
                             first_indent=f"  {number:>2}) {record['saved_on']}  ")
        print("   0) Back")
        choice = ui.ask_menu_key([str(n) for n in range(len(records) + 1)])
        if choice == "0":
            return
        print_saved_decision(records[int(choice) - 1])
        ui.pause()


def print_saved_decision(record):
    """Show one saved decision."""
    ui.print_header(record["title"])
    print(f"  Saved on {record['saved_on']}\n")
    for option in record["options"]:
        if record["type"] == "capital":
            payback = option["payback_months"]
            irr = None if option["irr_pct"] is None else option["irr_pct"] / 100
            ui.print_wrapped(f"{option['name']}: NPV {ui.format_money(option['npv'])}, IRR "
                             f"{format_irr(irr)}, payback "
                             f"{'N/A' if payback is None else f'{payback} months'}. "
                             f"{'Meets' if option['meets_all'] else 'Does not meet'} all your "
                             "criteria.")
            for row in option["criteria"]:
                ui.print_wrapped(f"{row['label']}: {row['detail']}", indent=" " * 11,
                                 first_indent=f"    {criterion_marker(row['passed']):<6} ")
        else:
            ui.print_wrapped(option["summary"], indent="      ",
                             first_indent=f"  {option['name']}: ")
        print()
    if record["type"] == "capital":
        ui.print_wrapped(record["ranking_note"])
    print("\n  Assumptions:")
    for line in record["assumptions"]:
        ui.print_wrapped(line, indent="      ", first_indent="    - ")


# ---------------------------------------------------------------------------
# What-if stress test
# ---------------------------------------------------------------------------

def stress_test_screen(business):
    """Pick a preset or custom scenario and see it next to the current pace."""
    data = load_money_data(business)
    base = scenarios.baseline(business["profile"], data["transactions"], data["types"],
                              data["settings"])
    while True:
        ui.print_header(f"What-if stress test - {business['profile']['business_name']}")
        ui.print_wrapped("See how a shock would change your cash, runway, and debt coverage. "
                         "Nothing is changed in your data.")
        print()
        if base is None:
            ui.print_wrapped("CashPilot needs at least one complete month of transactions "
                             "before it can run scenarios.")
        else:
            runway = base["forecast"]["runway_months"]
            ui.print_wrapped(f"Current pace: cash {ui.format_money(base['cash'])}, net cash flow "
                             f"{signed_money(base['net_cash_flow'])} a month, runway "
                             f"{format_runway(runway)}, cushion "
                             f"{ui.format_money(base['cushion'])}.")
        print()
        ui.print_menu(STRESS_MENU)
        choice = ui.ask_menu_key(menu_keys(STRESS_MENU))
        if choice == "0":
            return
        if choice == "10":
            run_safely(saved_scenarios_screen, business)
        elif base is None:
            print("  Import at least one complete month of transactions first.")
            ui.pause()
        else:
            run_safely(scenario_screen, business, data, base, choice)


def scenario_screen(business, data, base, choice):
    """Build the chosen scenario, show the result, and offer to save it."""
    if choice == "9":
        adjustments = ask_custom_scenario(base)
    else:
        key = PRESET_KEYS[choice]
        amount = None
        if key == "emergency":
            amount = ui.ask_float("How much is the emergency expense? $", minimum=0.01)
        adjustments = scenarios.preset(key, base, amount)
    proposed_loan = scenarios.latest_proposed_loan(decisions.load_decisions(business["folder"]))
    result = scenarios.run_scenario(base, adjustments, proposed_loan)
    assumptions = scenarios.scenario_assumptions(base, data["settings"])
    print_scenario(result, assumptions, data["settings"])
    print()
    if ui.ask_yes_no("Save this scenario (for your reports)?", default=False):
        scenarios.save_scenario(business["folder"], scenarios.scenario_record(result, assumptions))
        print("  Saved.")
    ui.pause()


def ask_custom_scenario(base):
    """Ask for a custom combination of changes."""
    ui.print_header("Custom scenario")
    ui.print_wrapped("Combine any of these changes. Press Enter to skip one. Type q to cancel.")
    print()
    name = ui.ask_text("Short name", default="Custom scenario", max_length=40)
    revenue_pct = ui.ask_float("Change in revenue, % (e.g. -15)", -100, 1000, default=0)
    category_pct = {}
    costs = [category for category, type_name in base["types"].items()
             if type_name in scenarios.COST_TYPES]
    while ui.ask_yes_no("Change a cost category by a percentage?" if not category_pct
                        else "Change another cost category?", default=False):
        labels = [f"{category} (average {ui.format_money(base['costs'].get(category, 0))} "
                  "a month)" for category in costs]
        category = costs[ui.ask_choice("Which category?", labels)]
        category_pct[category] = ui.ask_float(f"Change in {category}, % (e.g. 10)", -100, 1000)
    one_time = ui.ask_float("One-time cost paid now, $", minimum=0, default=0)
    monthly = ui.ask_float("New cost every month, $", minimum=0, default=0)
    return scenarios.custom(name, base, revenue_pct, category_pct, one_time, monthly)


def scenario_level(metrics, settings):
    """
    How serious a scenario's result is: running out of cash is critical;
    otherwise the more serious of the runway and cushion levels.
    """
    if metrics["zero_cash"] is not None:
        return "critical"
    levels = [forecast.runway_level(metrics, settings),
              forecast.cushion_level({"cushion_breach": metrics["cushion_breach"]})]
    for level in ("critical", "warning"):
        if level in levels:
            return level
    return "ok"


def month_or_not(found, months):
    """A breach month for the table, or "not in 12 mo"."""
    if found is None:
        return f"not in {months} mo"
    return statements.month_label(found["month"])


def print_scenario(result, assumptions, settings=None):
    """Baseline vs scenario side by side, the summary, notes, and assumptions."""
    ui.print_header(result["name"])
    print("  What changes:")
    for line in result["changes"] or ["Nothing in your current numbers."]:
        ui.print_wrapped(line, indent="      ", first_indent="    - ")
    print()
    before, after = result["baseline"], result["scenario"]
    months = len(after["endings"])
    rows = ["Net cash income / month", "Net cash flow / month", "Runway",
            f"Below cushion ({ui.format_money(after['cushion'])})"[:24], "Cash runs out",
            "Debt coverage (DSCR)", "Cash at end of forecast"]
    columns = []
    for heading, metrics in (("Current pace", before), ("Scenario", after)):
        columns.append((heading, [
            signed_money(metrics["net_cash_income"]),
            signed_money(metrics["net_cash_flow"]),
            format_runway(metrics["runway_months"]),
            month_or_not(metrics["cushion_breach"], months),
            month_or_not(metrics["zero_cash"], months),
            "no debt" if metrics["dscr"] is None else f"{metrics['dscr']:.2f}",
            ui.format_money(metrics["ending_cash"]),
        ]))
    print_table(rows, columns, label_width=26, column_width=16)
    print()
    marker = LEVEL_MARKERS[scenario_level(after, settings)] if settings else ""
    ui.print_wrapped(f"{marker} {result['summary']}".strip())
    for note in result["notes"]:
        print()
        ui.print_wrapped(note)
    print("\n  Assumptions:")
    for line in assumptions:
        ui.print_wrapped(line, indent="      ", first_indent="    - ")


def saved_scenarios_screen(business):
    """List saved scenarios, newest first, and show the one picked."""
    records = list(reversed(scenarios.load_scenarios(business["folder"])))
    while True:
        ui.print_header("Saved scenarios")
        if not records:
            print("  No saved scenarios yet. Save one to see it here and in reports.")
            ui.pause()
            return
        for number, record in enumerate(records, start=1):
            ui.print_wrapped(record["name"], indent=" " * 18,
                             first_indent=f"  {number:>2}) {record['saved_on']}  ")
        print("   0) Back")
        choice = ui.ask_menu_key([str(n) for n in range(len(records) + 1)])
        if choice == "0":
            return
        record = records[int(choice) - 1]
        print_scenario(record, record["assumptions"])
        print(f"\n  Saved on {record['saved_on']}.")
        ui.pause()


# ---------------------------------------------------------------------------
# Stakeholder reports
# ---------------------------------------------------------------------------

def display_path(path):
    """A file's location, shortened to start at the CashPilot folder when it's inside it."""
    try:
        return str(path.relative_to(storage.PROJECT_ROOT))
    except ValueError:            # the file is somewhere else: show the full location
        return str(path)


def report_screen(business):
    """Make an HTML report for the owner, a lender, or investors, and offer to open it."""
    # Loaded here rather than at the top: the chart libraries take about half a
    # second to load, so CashPilot starts faster if they wait until needed.
    from cashpilot import reports

    ui.print_header(f"Generate stakeholder report - {business['profile']['business_name']}")
    ui.print_wrapped("Each report is one web page (HTML) you can open in any browser, print, or "
                     "email. It includes charts, the assumptions behind the numbers, and the "
                     "disclaimer.")
    print()
    ui.print_menu(REPORT_MENU)
    choice = ui.ask_menu_key(menu_keys(REPORT_MENU))
    if choice == "0":
        return
    paths = []
    try:
        for audience in REPORT_AUDIENCES[choice]:
            print(f"  Making the {reports.AUDIENCES[audience].lower()}...")
            paths.append(reports.generate_report(business["folder"], audience))
    except reports.ReportError as error:
        print("\n  That report couldn't be made:")
        ui.print_wrapped(str(error), indent="    ")
        ui.pause()
        return
    print("\n  Saved:")
    for path in paths:
        ui.print_wrapped(display_path(path), indent="      ", first_indent="    - ")
    print()
    if ui.ask_yes_no("Open in your web browser now?", default=True):
        for path in paths:
            webbrowser.open(path.as_uri())     # as_uri() turns the path into file:///...
        print("  Opened. If nothing appears, open the file above from your Finder or Explorer.")
    ui.pause()


# ---------------------------------------------------------------------------
# Activity history
# ---------------------------------------------------------------------------

def print_audit_row(row):
    """Print one audit log entry: date and time, action, and wrapped details."""
    label = ACTION_LABELS.get(row["action"], row["action"])
    prefix = f"  {row['timestamp'][:16]}  {label:<17} "
    ui.print_wrapped(row["details"], indent=" " * len(prefix), first_indent=prefix)


def activity_history_screen(business):
    """Show the audit log, newest first."""
    rows = list(reversed(storage.read_audit_log(business["folder"])))
    ui.print_header(f"Activity history - {business['profile']['business_name']}")
    if not rows:
        print("  No activity recorded yet.")
    else:
        print(f"  {len(rows)} {'entry' if len(rows) == 1 else 'entries'}, newest first.\n")
        for row in rows[:HISTORY_PAGE_SIZE]:
            print_audit_row(row)
        if len(rows) > HISTORY_PAGE_SIZE:
            print()
            if ui.ask_yes_no(f"Show the {len(rows) - HISTORY_PAGE_SIZE} older entries?",
                             default=False):
                for row in rows[HISTORY_PAGE_SIZE:]:
                    print_audit_row(row)
    ui.pause()


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def settings_screen(business):
    """Settings menu: profile values, thresholds, loans, and the budget."""
    while True:
        ui.print_header(f"Settings - {business['profile']['business_name']}")
        ui.print_menu(SETTINGS_MENU)
        choice = ui.ask_menu_key(menu_keys(SETTINGS_MENU))
        if choice == "0":
            return
        if choice == "1":
            run_safely(profile_values_screen, business)
        elif choice == "2":
            run_safely(thresholds_screen, business)
        elif choice == "3":
            run_safely(loans_screen, business)
        else:
            run_safely(budget_screen, business)


def display_field(key, value):
    """Show a profile value in a readable way."""
    if key == "opening_cash":
        return ui.format_money(value)
    if key.endswith("_pct"):
        return ui.format_pct(value)
    return str(value)


def profile_values_screen(business):
    """Show the editable profile values and change the one the user picks."""
    fields = list(profile.EDITABLE_FIELDS.items())
    while True:
        current = business["profile"]
        ui.print_header("Business profile")
        for number, (key, label) in enumerate(fields, start=1):
            print(f"  {number}) {label:<26} {display_field(key, current[key])}")
        print("  0) Back")
        choice = ui.ask_menu_key([str(n) for n in range(len(fields) + 1)])
        if choice == "0":
            return
        key = fields[int(choice) - 1][0]
        print("  (Press Enter to keep the current value, or q to cancel.)")
        if key == "business_name":
            value = ask_business_name(current[key], own_slug=current["slug"])
        elif key == "opening_cash":
            value = ui.ask_float("Opening cash balance, $", minimum=0, default=current[key])
        elif key == "opening_cash_date":
            value = ui.ask_date("Opening cash date", default=current[key])
        else:
            value = ui.ask_float(profile.EDITABLE_FIELDS[key], 0, 100, default=current[key])
        business["profile"] = profile.update_profile(business["folder"], current, {key: value})
        print("  Saved.")


def thresholds_screen(business):
    """Show every alert threshold and assumption, and change the one the user picks."""
    config = storage.load_config()
    keys = list(profile.SETTING_RULES)
    while True:
        current = business["profile"]
        settings = profile.effective_settings(current, config)
        ui.print_header("Alert thresholds and assumptions")
        print("  * = your own value (others use the standard value from config.json)\n")
        for number, key in enumerate(keys, start=1):
            mark = " *" if key in current["settings"] else ""
            label = profile.SETTING_RULES[key][0]
            print(f"  {number:>2}) {label:<50} {ui.format_value(settings[key]):>10}{mark}")
        print("   0) Back")
        choice = ui.ask_menu_key([str(n) for n in range(len(keys) + 1)])
        if choice == "0":
            return
        key = keys[int(choice) - 1]
        print(f"\n  Standard value: {ui.format_value(config[key])}")
        if key in current["settings"] and ui.ask_choice(
                "What would you like to do?",
                ["Enter a new value", "Go back to the standard value"]) == 1:
            value = None
        else:
            value = ask_setting(key, settings[key])
        business["profile"] = profile.update_profile(business["folder"], current, {key: value},
                                                     config=config)
        print("  Saved.")


def describe_loan(loan):
    """One-line summary of a loan."""
    text = (f"{loan['name']}: {ui.format_money(loan['balance'])} at "
            f"{ui.format_pct(loan['annual_rate_pct'])}, "
            f"{ui.format_money(loan['monthly_payment'], cents=True)}/month, "
            f"{loan['remaining_months']} months left")
    return text + (", variable rate" if loan["is_variable"] else "")


def loans_screen(business):
    """List the business's loans and add or remove one."""
    while True:
        loans = business["profile"]["loans"]
        ui.print_header("Loans")
        if not loans:
            print("  No loans entered.")
        for number, loan in enumerate(loans, start=1):
            ui.print_wrapped(describe_loan(loan), indent="      ", first_indent=f"  {number}) ")
        print()
        options = [("1", "Add a loan", None)]
        if loans:
            options.append(("2", "Remove a loan", None))
        options.append(("0", "Back", None))
        ui.print_menu(options)
        choice = ui.ask_menu_key(menu_keys(options))
        if choice == "0":
            return
        if choice == "1":
            loan = ask_loan()
            business["profile"] = profile.add_loan(business["folder"], business["profile"], loan)
            print("  Loan saved.")
        else:
            index = ui.ask_choice("Remove which loan? (q to cancel)", [l["name"] for l in loans])
            if ui.ask_yes_no(f"Remove '{loans[index]['name']}'?", default=False):
                business["profile"] = profile.remove_loan(business["folder"],
                                                          business["profile"], index)
                print("  Loan removed.")


# ---------------------------------------------------------------------------
# Settings > Budget
# ---------------------------------------------------------------------------

def budget_screen(business):
    """Show the monthly budget and change it: suggest, edit one category, or adjust by %."""
    data = load_money_data(business)
    actions = {"1": suggest_budget_screen, "2": edit_budget_screen, "3": adjust_budget_screen}
    while True:
        budget = statements.load_budget(business["folder"], data["types"])
        ui.print_header(f"Budget - {business['profile']['business_name']}")
        if budget:
            ui.print_wrapped("Your monthly budget. It applies to every month until you change it.")
            print()
            print_budget_table(data["types"], {"Monthly budget": budget})
        else:
            print("  No budget yet.")
        print()
        ui.print_menu(BUDGET_MENU)
        choice = ui.ask_menu_key(menu_keys(BUDGET_MENU))
        if choice == "0":
            return
        run_safely(actions[choice], business, data, budget)


def print_budget_table(types, columns):
    """
    Print budgets side by side, revenue first, in the template's order.
    `columns` maps a column title to a budget, e.g. {"Now": old, "Suggested": new}.
    """
    titles = list(columns)
    names = [name for name in types if any(name in budget for budget in columns.values())]
    print(f"  {'':<34}" + "".join(f"{title:>15}" for title in titles))
    for heading, is_revenue in (("Revenue", True), ("Spending", False)):
        part = [name for name in names if (types[name] == "revenue") == is_revenue]
        if not part:
            continue
        print(f"  {heading}")
        for name in part:
            cells = [ui.format_money(budget[name]) if name in budget else "-"
                     for budget in columns.values()]
            print(f"    {name[:30]:<32}" + "".join(f"{cell:>15}" for cell in cells))
        totals = [ui.format_money(sum(budget.get(name, 0) for name in part))
                  for budget in columns.values()]
        print(f"    {'Total ' + heading.lower():<32}" + "".join(f"{cell:>15}" for cell in totals))


def suggest_budget_screen(business, data, budget):
    """Suggest a budget from the average of the last 3 complete months."""
    months = statements.complete_months(data["transactions"])
    months = months[-statements.BUDGET_SUGGESTION_MONTHS:]
    ui.print_header("Suggested budget")
    if not months:
        ui.print_wrapped("CashPilot needs at least one complete month of transactions to "
                         "suggest a budget. You can still enter budgets by hand (option 2).")
        ui.pause()
        return
    first, last = statements.month_label(months[0]), statements.month_label(months[-1])
    suggested = statements.suggest_budget(data["transactions"], data["types"], months)
    ui.print_wrapped(f"Each category's average for {first} to {last}, rounded to whole dollars. "
                     "Equipment purchases are left out because they're one-time.")
    if len(months) < statements.BUDGET_SUGGESTION_MONTHS:
        ui.print_wrapped(f"Note: based on only {plural(len(months), 'complete month')}.")
    print()
    print_budget_table(data["types"], {"Now": budget, "Suggested": suggested})
    print()
    if ui.ask_yes_no("Replace your whole budget with these suggestions?", default=not budget):
        statements.save_budget(business["folder"], suggested, data["types"],
                               f"Budget set from the average of {first} to {last} "
                               f"({plural(len(suggested), 'category', 'categories')})")
        print("  Saved.")
    else:
        print("  Not saved. Your budget didn't change.")
    ui.pause()


def edit_budget_screen(business, data, budget):
    """Change (or remove) one category's monthly budget."""
    names = [name for name, type_name in data["types"].items()
             if type_name in statements.BUDGET_TYPES]
    labels = [f"{name} ({ui.format_money(budget[name]) if name in budget else 'no budget'})"
              for name in names]
    name = names[ui.ask_choice("Which category? (q to cancel)", labels)]
    amount = ui.ask_float(f"Monthly budget for {name}, $ (0 removes it)", minimum=0,
                          default=budget.get(name, 0))
    old_text = ui.format_money(budget[name], cents=True) if name in budget else "no budget"
    new_text = ui.format_money(amount, cents=True) if amount > 0 else "no budget"
    if old_text == new_text:
        print("  No change.")
        return
    changed = dict(budget)
    changed[name] = amount
    statements.save_budget(business["folder"], changed, data["types"],
                           f"{name}: {old_text} -> {new_text}")
    print("  Saved.")


def adjust_budget_screen(business, data, budget):
    """Raise or lower every budget by a percentage (one for revenue, one for spending)."""
    ui.print_header("Adjust the whole budget")
    if not budget:
        ui.print_wrapped("There's no budget to adjust yet. Use option 1 or 2 first.")
        ui.pause()
        return
    ui.print_wrapped("Enter a percentage: 5 raises every budget by 5%, -10 lowers it by 10%.")
    revenue_pct = ui.ask_float("Change revenue budgets by %", -100, 1000, default=0)
    spending_pct = ui.ask_float("Change all spending budgets by %", -100, 1000, default=0)
    adjusted = statements.adjust_budget(budget, data["types"], revenue_pct, spending_pct)
    print()
    print_budget_table(data["types"], {"Now": budget, "Adjusted": adjusted})
    print()
    if ui.ask_yes_no("Save the adjusted budget?", default=True):
        statements.save_budget(business["folder"], adjusted, data["types"],
                               f"Adjusted the budget: revenue {revenue_pct:+g}%, "
                               f"spending {spending_pct:+g}%")
        print("  Saved.")
    else:
        print("  Not saved. Your budget didn't change.")
    ui.pause()


# ---------------------------------------------------------------------------
# Start
# ---------------------------------------------------------------------------

def main():
    """Start CashPilot."""
    if sys.version_info < (3, 10):
        print("CashPilot needs Python 3.10 or newer. "
              f"You are running Python {sys.version.split()[0]}.")
        return

    try:
        show_welcome()
        run_business_menu()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or Ctrl+D: leave quietly instead of showing an error message.
        print()

    print("\nThanks for using CashPilot. Goodbye.")


# This line means: only start the app when this file is run directly
# (python main.py), not when another file or a test imports it.
if __name__ == "__main__":
    main()

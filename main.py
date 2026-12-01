"""
CashPilot - A Virtual CFO for Small Businesses.

This is the program's entry point. Run it with:   python main.py

main.py only shows menus, asks questions, and displays results. All rules and
calculations live in the cashpilot/ package, so they can be tested on their
own, separate from the menus.

Menu items for features that are not built yet are clearly labeled
"(not built yet)". They never show fake output.
"""

import sys
import traceback
from datetime import date, datetime

from cashpilot import profile, storage
from cashpilot import ui_helpers as ui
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

DISCLAIMER = (
    "DISCLAIMER: CashPilot provides decision support based on your data and "
    "stated assumptions. It is not financial, legal, or tax advice. Consult a "
    "qualified professional before major decisions."
)

# ---------------------------------------------------------------------------
# Menu definitions
# Each item is (key the user types, label, build step or None).
# A step number means the feature is not built yet and will arrive in that
# step. None means the item works now.
# ---------------------------------------------------------------------------

BUSINESS_MENU = [
    ("1", "Open a business", None),
    ("2", "Create a new business", None),
    ("3", "Load a sample business (Riverbend Coffee / Nimbus Labs / Brightpath Agency)", None),
    ("0", "Exit", None),
]

MAIN_MENU = [
    ("1", "Dashboard - 3 things to know", 8),
    ("2", "Import transactions", 4),
    ("3", "Review uncategorized transactions", 5),
    ("4", "Budget & performance (P&L, budget vs actual)", 6),
    ("5", "Cash forecast & runway", 7),
    ("6", "Risk & controls check", 8),
    ("7", "Decision lab (capital allocation & funding)", 9),
    ("8", "What-if stress test", 10),
    ("9", "Generate stakeholder report", 11),
    ("10", "Activity history (audit log)", None),
    ("11", "Settings (profile, budget, thresholds)", None),
    ("12", "Switch business", None),
    ("0", "Exit", None),
]

SETTINGS_MENU = [
    ("1", "Business profile (name, opening cash, margin targets)", None),
    ("2", "Alert thresholds and assumptions", None),
    ("3", "Loans", None),
    ("4", "Budget", 6),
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
    "budget_saved": "Budget saved",
    "flag_reviewed": "Flag reviewed",
    "decision_saved": "Decision saved",
    "scenario_saved": "Scenario saved",
    "report_generated": "Report generated",
    "settings_changed": "Settings changed",
}

HISTORY_PAGE_SIZE = 15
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
    except Exception:  # last-resort safety net: never show a traceback to the user
        log_unexpected_error()
    ui.pause()
    return None


def show_not_built(label, build_step):
    """Tell the user honestly that a feature isn't built yet."""
    ui.print_header(label)
    print(f"  Not built yet. This feature is planned for build Step {build_step}.")
    ui.pause()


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
    ui.print_rule("=")


def open_business(folder):
    """Load a business's profile and check its settings. Returns the open business."""
    loaded = profile.load_profile(folder)
    profile.effective_settings(loaded, storage.load_config())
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
    template_id = templates[ui.ask_choice("Template", [t["name"] for t in templates])]["template_id"]
    template = profile.load_template(template_id)
    ui.print_wrapped(template["description"], indent="    ")
    targets = template["default_targets"]
    config = storage.load_config()

    print("\n  Cash: CashPilot adds transactions dated after this date to this balance.")
    opening_cash = ui.ask_float("Current bank balance (all business accounts), $", minimum=0)
    opening_date = ui.ask_date("Balance as of (YYYY-MM-DD or MM/DD/YYYY)",
                               default=date.today().isoformat())

    print("\n  Targets and safety limits (suggested values come from the template):")
    gross = ui.ask_float("Target gross margin, %", 0, 100, default=targets["target_gross_margin_pct"])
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
        profile.load_sample_business(slug)
        print("\n  Loaded. Its profile and budget are ready.")
    else:
        print("\n  This sample is already loaded.")
        action = ui.ask_choice("What would you like to do?",
                               ["Open it as it is (keeps your changes)",
                                "Reset it to the original sample (erases your changes to it)"])
        if action == 1 and ui.ask_yes_no("Erase all changes to this sample?", default=False):
            profile.load_sample_business(slug, reset=True)
            print("  Reset to the original sample.")
    print("  Note: importing the sample's transactions is added in Step 4.")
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

def print_business_header(business):
    """Show which business is open and the key facts available so far."""
    current = business["profile"]
    ui.print_header(f"{current['business_name']}")
    if current.get("is_sample"):
        print("  ** SIMULATED SAMPLE DATA **")
    template = profile.load_template(current["template_id"])
    print(f"  Template:      {template['name']}")
    print(f"  Opening cash:  {ui.format_money(current['opening_cash'])} "
          f"as of {current['opening_cash_date']}")
    print("  Transactions:  none imported yet (importing is built in Step 4)")
    ui.print_rule("-")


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
        if choice == "10":
            run_safely(activity_history_screen, business)
        elif choice == "11":
            run_safely(settings_screen, business)
        else:
            _key, label, build_step = next(item for item in MAIN_MENU if item[0] == choice)
            show_not_built(label, build_step)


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
    """Settings menu: profile values, thresholds, loans (budget arrives in Step 6)."""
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
            show_not_built("Budget", 6)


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

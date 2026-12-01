"""
CashPilot - A Virtual CFO for Small Businesses.

This is the program's entry point. Run it with:   python main.py

main.py only shows menus and reads the user's choices. All calculations will
live in the cashpilot/ package (built in later steps) so they can be tested
on their own, separate from the menus.

Menu items for features that are not built yet are clearly labeled
"(not built yet)". They never show fake output.
"""

import sys
import textwrap

# ---------------------------------------------------------------------------
# Text shown on the welcome screen
# ---------------------------------------------------------------------------

SCREEN_WIDTH = 80  # keep every line well under the 100-character limit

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
    ("1", "Open a business", 3),
    ("2", "Create a new business", 3),
    ("3", "Load a sample business (Riverbend Coffee / Nimbus Labs / Brightpath Agency)", 3),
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
    ("10", "Activity history (audit log)", 3),
    ("11", "Settings (profile, budget, thresholds)", 3),
    ("12", "Switch business", None),
    ("0", "Exit", None),
]


# ---------------------------------------------------------------------------
# Small display helpers
# (Step 3 moves shared input/formatting helpers into cashpilot/ui_helpers.py.)
# ---------------------------------------------------------------------------

def print_rule(char="="):
    """Print a horizontal line across the screen."""
    print(char * SCREEN_WIDTH)


def print_wrapped(text, indent="  "):
    """Print a paragraph wrapped to the screen width, with a left indent."""
    print(textwrap.fill(text, width=SCREEN_WIDTH, initial_indent=indent,
                        subsequent_indent=indent))


def print_header(title):
    """Print a section title between two lines."""
    print()
    print_rule("=")
    print("  " + title)
    print_rule("=")


def pause():
    """Wait for the user before going back to the menu."""
    input("\nPress Enter to return to the menu...")


# ---------------------------------------------------------------------------
# Menu helpers
# ---------------------------------------------------------------------------

def print_menu(items):
    """Print menu items with right-aligned keys. Unbuilt items are labeled."""
    for key, label, build_step in items:
        line = f"  {key:>2}) {label}"
        if build_step is not None:
            line += "  (not built yet)"
        print(line)


def ask_menu_choice(items):
    """
    Ask the user to pick a menu item and keep asking until the choice is valid.

    Returns the key the user typed (for example "3").
    """
    valid_keys = [key for key, _label, _step in items]
    while True:
        choice = input("\nChoose an option: ").strip()
        if choice in valid_keys:
            return choice
        if choice == "":
            print("  Please type a number from the menu.")
        else:
            print(f"  '{choice}' is not an option. Please type one of: {', '.join(valid_keys)}")


def find_menu_item(items, key):
    """Return the (key, label, build_step) item that matches the key."""
    for item in items:
        if item[0] == key:
            return item
    return None


def show_not_built(label, build_step):
    """Tell the user honestly that a feature isn't built yet."""
    print_header(label)
    print(f"  Not built yet. This feature is planned for build Step {build_step}.")
    pause()


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------

def show_welcome():
    """Show the app name, purpose, intended user, and disclaimer."""
    print_header(APP_TITLE)
    print_wrapped(PURPOSE)
    print()
    print_wrapped(INTENDED_USER)
    print()
    print_wrapped(DISCLAIMER)
    print_rule("=")


def run_main_menu(business_name):
    """
    Show the main menu for an open business until the user leaves.

    Returns "switch" if the user wants a different business,
    or "exit" if the user wants to quit the program.
    """
    while True:
        print_header(f"Main menu - {business_name}")
        print("  Data range, current cash, and risk status will appear here")
        print("  once those features are built.")
        print_rule("-")
        print_menu(MAIN_MENU)

        choice = ask_menu_choice(MAIN_MENU)
        if choice == "0":
            return "exit"
        if choice == "12":
            return "switch"

        _key, label, build_step = find_menu_item(MAIN_MENU, choice)
        show_not_built(label, build_step)


def run_business_menu():
    """
    Show the business menu until the user exits.

    In later steps, choices 1-3 will open a business and then call
    run_main_menu(). For now they explain that they're not built yet.
    """
    while True:
        print_header("Business menu")
        print_menu(BUSINESS_MENU)

        choice = ask_menu_choice(BUSINESS_MENU)
        if choice == "0":
            return

        _key, label, build_step = find_menu_item(BUSINESS_MENU, choice)
        show_not_built(label, build_step)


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

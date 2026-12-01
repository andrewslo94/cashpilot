"""
Input helpers and display formatting for CashPilot's menus.

This is the one module in the cashpilot package that talks to the user. It
has no business rules, only reusable building blocks for main.py:
  - ask_text, ask_float, ask_int, ask_choice, ask_yes_no, ask_date, ask_menu_key:
    ask a question, check the answer, and ask again until it's valid.
    Typing q (or quit/cancel) at any question raises Cancelled, so main.py can
    go straight back to the menu.
  - format_money, format_pct, format_value: turn numbers into short, readable text.
  - print_header, print_menu, print_wrapped, print_problems, pause: consistent screens.
"""

import math
import textwrap
from datetime import datetime

SCREEN_WIDTH = 80            # every line stays well under the 100-character limit
CANCEL_WORDS = {"q", "quit", "cancel"}


class Cancelled(Exception):
    """Raised when the user types q to cancel and return to the menu."""


# ---------------------------------------------------------------------------
# Formatting numbers for display (calculations keep full precision)
# ---------------------------------------------------------------------------

def format_money(amount, cents=False):
    """
    Format dollars for display: 12345.6 -> "$12,346", -1234.4 -> "-$1,234".
    Use cents=True for "$1,234.50". None -> "N/A".
    """
    if amount is None:
        return "N/A"
    places = 2 if cents else 0
    rounded = round(abs(amount), places)
    sign = "-" if amount < 0 and rounded != 0 else ""
    return f"{sign}${rounded:,.{places}f}"


def format_pct(value, places=1):
    """Format a percentage with one decimal place: 12.345 -> "12.3%". None -> "N/A"."""
    if value is None:
        return "N/A"
    return f"{value:.{places}f}%"


def format_value(value):
    """Show a setting value simply: 5000 -> "5,000", 2.0 -> "2", 1.25 -> "1.25"."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    if value == int(value):
        return f"{int(value):,}"
    return f"{value:,.4f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------
# Reading text the user typed
# ---------------------------------------------------------------------------

def parse_number(text):
    """
    Turn typed text into a number, allowing "$", commas, and "%":
    "$1,250.50" -> 1250.5, "12%" -> 12.0. Returns None if it isn't a number.
    """
    cleaned = text.replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def parse_date(text):
    """
    Turn "YYYY-MM-DD" or "MM/DD/YYYY" into "YYYY-MM-DD".
    Returns None if it isn't a real date.
    """
    for date_format in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(text.strip(), date_format).date().isoformat()
        except ValueError:
            continue
    return None


def read_answer(prompt, default_text=None):
    """
    Show a question and return the trimmed answer. A suggested value is shown
    in [brackets]. Typing q, quit, or cancel raises Cancelled.
    """
    shown = f"  {prompt}"
    if default_text is not None:
        shown += f" [{default_text}]"
    answer = input(shown + ": ").strip()
    if answer.lower() in CANCEL_WORDS:
        raise Cancelled()
    return answer


def range_message(minimum, maximum, kind="a number"):
    """Explain the allowed range, e.g. 'Please enter a number from 0 to 100.'"""
    if minimum is not None and maximum is not None:
        return f"Please enter {kind} from {format_value(minimum)} to {format_value(maximum)}."
    if minimum is not None:
        return f"Please enter {kind} of at least {format_value(minimum)}."
    return f"Please enter {kind} of at most {format_value(maximum)}."


def outside_range(value, minimum, maximum):
    """True if value is below minimum or above maximum (None means no limit)."""
    return (minimum is not None and value < minimum) or (maximum is not None and value > maximum)


# ---------------------------------------------------------------------------
# Asking questions (each one asks again until the answer is valid)
# ---------------------------------------------------------------------------

def ask_text(prompt, default=None, allow_blank=False, max_length=80):
    """Ask for text. Pressing Enter accepts the default, if there is one."""
    while True:
        answer = read_answer(prompt, default)
        if answer == "" and default is not None:
            return default
        if answer == "" and not allow_blank:
            print("  This can't be blank.")
        elif len(answer) > max_length:
            print(f"  Please keep it to {max_length} characters or fewer.")
        else:
            return answer


def ask_float(prompt, minimum=None, maximum=None, default=None):
    """Ask for a number (decimals allowed) within an optional range."""
    default_text = format_value(default) if default is not None else None
    while True:
        answer = read_answer(prompt, default_text)
        if answer == "" and default is not None:
            return default
        value = parse_number(answer)
        if value is None:
            print("  Please enter a number, like 1250 or 12.5.")
        elif outside_range(value, minimum, maximum):
            print("  " + range_message(minimum, maximum))
        else:
            return value


def ask_int(prompt, minimum=None, maximum=None, default=None):
    """Ask for a whole number within an optional range."""
    default_text = format_value(default) if default is not None else None
    while True:
        answer = read_answer(prompt, default_text)
        if answer == "" and default is not None:
            return default
        value = parse_number(answer)
        if value is None or value != int(value):
            print("  Please enter a whole number, like 12.")
        elif outside_range(value, minimum, maximum):
            print("  " + range_message(minimum, maximum, "a whole number"))
        else:
            return int(value)


def ask_yes_no(prompt, default=None):
    """Ask a yes/no question. Returns True for yes, False for no."""
    default_text = None if default is None else ("y" if default else "n")
    while True:
        answer = read_answer(f"{prompt} (y/n)", default_text).lower()
        if answer == "" and default is not None:
            return default
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please type y or n.")


def ask_date(prompt, default=None):
    """Ask for a date (YYYY-MM-DD or MM/DD/YYYY). Returns it as "YYYY-MM-DD"."""
    while True:
        answer = read_answer(prompt, default)
        if answer == "" and default is not None:
            return default
        parsed = parse_date(answer)
        if parsed is None:
            print("  Please enter a real date as YYYY-MM-DD or MM/DD/YYYY, like 2026-11-30.")
        else:
            return parsed


def ask_choice(prompt, options):
    """
    Show options as a numbered list and return the position of the one picked
    (0 for the first option). Typing q cancels.
    """
    for number, option in enumerate(options, start=1):
        print(f"  {number:>2}) {option}")
    while True:
        answer = read_answer(prompt)
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        print(f"  Please type a number from 1 to {len(options)} (or q to cancel).")


def ask_menu_key(valid_keys):
    """Ask for a menu option until the user types one of valid_keys."""
    while True:
        choice = input("\nChoose an option: ").strip()
        if choice in valid_keys:
            return choice
        if choice == "":
            print("  Please type a number from the menu.")
        else:
            print(f"  '{choice}' is not an option. Please type one of: {', '.join(valid_keys)}")


# ---------------------------------------------------------------------------
# Screen layout
# ---------------------------------------------------------------------------

def print_rule(char="="):
    """Print a horizontal line across the screen."""
    print(char * SCREEN_WIDTH)


def print_header(title):
    """Print a section title between two lines."""
    print()
    print_rule("=")
    print("  " + title)
    print_rule("=")


def print_wrapped(text, indent="  ", first_indent=None):
    """Print a paragraph wrapped to the screen width."""
    print(textwrap.fill(text, width=SCREEN_WIDTH,
                        initial_indent=indent if first_indent is None else first_indent,
                        subsequent_indent=indent))


def print_menu(items):
    """Print (key, label, build_step) menu items. Unbuilt items are labeled."""
    for key, label, build_step in items:
        line = f"  {key:>2}) {label}"
        if build_step is not None:
            line += "  (not built yet)"
        print(line)


def print_problems(problems):
    """Print a list of problems as bullet points."""
    for problem in problems:
        print_wrapped(problem, indent="      ", first_indent="    - ")


def pause():
    """Wait for the user before going back to the menu."""
    input("\nPress Enter to return to the menu...")

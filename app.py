"""
CashPilot, the windowed version. Start it with:   python app.py

(The terminal version, python main.py, still works and has every feature.)

This file opens the window and moves between pages:
  - the start screen (gui/start_page.py) when no business is open
  - once a business is open, a menu on the left with pages named after the
    owner's questions, and the chosen page on the right

Like main.py, it only shows things. All rules and calculations come from the
cashpilot/ package. Pages that aren't built in the window yet say so
clearly and explain where to find that feature in the terminal version.

Errors: anything that goes wrong after a click is caught by report_error(),
which shows a friendly message instead of a crash. Unexpected errors also
save their technical details to businesses/error_log.txt.
"""

import sys
import tkinter as tk
import traceback
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cashpilot import categorizer, profile, risk, statements, storage
from cashpilot.categorizer import RuleError
from cashpilot.decisions import DecisionError
from cashpilot.importer import ImportFileError
from cashpilot.profile import ProfileError
from cashpilot.scenarios import ScenarioError
from cashpilot.storage import StorageError
from gui import widgets
from gui.activity_page import ActivityPage
from gui.afford_page import AffordPage
from gui.attention_page import AttentionPage
from gui.cash_page import CashPage
from gui.home_page import HomePage
from gui.import_page import ImportPage
from gui.performance_page import PerformancePage
from gui.settings_page import SettingsPage
from gui.share_page import SharePage
from gui.start_page import StartPage
from gui.transactions_page import TransactionsPage
from gui.what_if_page import WhatIfPage

WINDOW_TITLE = "CashPilot"
WINDOW_SIZE = (1180, 780)          # width, height when the window opens
SMALLEST_SIZE = (940, 600)         # the window can't be made smaller than this
MENU_WIDTH = 250                   # the left-hand menu
ERROR_LOG_NAME = "error_log.txt"

# The same wording as reports.DISCLAIMER (a test checks they match).
DISCLAIMER = ("CashPilot provides decision support based on your data and stated assumptions. "
              "It is not financial, legal, or tax advice. Consult a qualified professional "
              "before major decisions.")

# The pages in the left-hand menu: (key, menu label, the build step that adds
# it to the window, where to find it in the terminal version meanwhile).
PAGES = [
    ("home", "Home", None, None),
    ("check_in", "Monthly check-in", 20,
     "The check-in is new in the windowed app. In the terminal version, the same routine is "
     "options 2, 3, 6 and 9, in that order."),
    ("import", "Import a bank file", 15, "option 2 (Import transactions)"),
    ("transactions", "Transactions", 16, "option 3 (Review uncategorized transactions)"),
    ("performance", "How am I doing?", 17,
     "option 4 (Budget & performance), and option 11 then Budget to change the budget"),
    ("cash", "Will I run out of cash?", 17, "option 5 (Cash forecast & runway)"),
    ("attention", "What needs my attention?", 18, "option 6 (Risk & controls check)"),
    ("afford", "Can I afford it?", 19, "option 7 (Decision lab)"),
    ("what_if", "What if...?", 19, "option 8 (What-if stress test)"),
    ("share", "Share a report", 18, "option 9 (Generate stakeholder report)"),
    ("activity", "Activity history", 18, "option 10 (Activity history)"),
    ("settings", "Settings", 19, "option 11 (Settings)"),
]
BUILT_PAGES = {"home": HomePage, "import": ImportPage, "transactions": TransactionsPage,
               "performance": PerformancePage, "cash": CashPage, "attention": AttentionPage,
               "share": SharePage, "activity": ActivityPage, "afford": AffordPage,
               "what_if": WhatIfPage, "settings": SettingsPage}

# Buttons on the home screen name what they open: (page, options for the page).
# The budget lives on the "Budget vs actual" tab of "How am I doing?".
ACTION_PAGES = {"budget": ("performance", {"tab": "budget"})}

# Errors the owner can understand and fix, with the heading shown for each.
FRIENDLY_ERRORS = [
    (ProfileError, "That couldn't be saved"),
    (StorageError, "File problem"),
    (ImportFileError, "That file couldn't be imported"),
    (RuleError, "That couldn't be saved"),
    (DecisionError, "That couldn't be calculated"),
    (ScenarioError, "That scenario can't run"),
]


def friendly_message(error):
    """(heading, message) for an error the owner can fix, or None if it's unexpected."""
    for error_type, heading in FRIENDLY_ERRORS:
        if isinstance(error, error_type):
            problems = getattr(error, "problems", None)
            return heading, "\n".join(problems) if problems else str(error)
    return None


def load_business_data(folder):
    """
    Everything the pages need about one business, read fresh from its files,
    so every page shows the latest saved data. Raises ProfileError or
    StorageError if a file is damaged.
    """
    business = profile.load_profile(folder)
    template = profile.load_template(business["template_id"])
    types = categorizer.category_types(template)
    settings = profile.effective_settings(business, storage.load_config())
    transactions = storage.load_transactions(folder)
    budget = statements.load_budget(folder, types)
    check = risk.run_checks(business, transactions, types, budget, settings)
    open_flags, hidden = risk.apply_reviews(check["flags"], risk.load_reviews(folder))
    return {"folder": folder, "profile": business, "template": template, "types": types,
            "settings": settings, "transactions": transactions, "budget": budget,
            "check": check, "open_flags": open_flags, "hidden_flags": hidden}


class CashPilotApp:
    """The CashPilot window and the business that's open in it."""

    DISCLAIMER = DISCLAIMER

    def __init__(self, root, businesses_dir=storage.BUSINESSES_DIR):
        self.root = root
        self.businesses_dir = Path(businesses_dir)
        self.folder = None              # the open business's folder
        self.current_page = None
        self.menu_buttons = {}
        widgets.setup_style(root)
        root.title(WINDOW_TITLE)
        root.geometry(f"{WINDOW_SIZE[0]}x{WINDOW_SIZE[1]}")
        root.minsize(*SMALLEST_SIZE)
        root.report_callback_exception = self.report_error
        self.frame = None
        self.show_start()

    # --- Messages (tests replace these so no window pops up) -----------------

    def show_error(self, heading, message):
        messagebox.showerror(heading, message, parent=self.root)

    def show_info(self, heading, message):
        messagebox.showinfo(heading, message, parent=self.root)

    def ask_choice(self, heading, message, options):
        return widgets.choose(self.root, heading, message, options)

    def open_in_browser(self, path):
        """Open a saved report (an HTML file) in the web browser."""
        webbrowser.open(Path(path).as_uri())       # as_uri() turns the path into file:///...

    def ask_open_file(self):
        """The file picker for a bank CSV. Returns the chosen path, or "" if cancelled."""
        return filedialog.askopenfilename(parent=self.root, title="Choose your bank's CSV file",
                                          filetypes=[("CSV files", "*.csv"), ("All files", "*")])

    def report_error(self, error_type, error, error_traceback):
        """Show a friendly message for any error after a click (never a crash)."""
        known = friendly_message(error)
        if known is not None:
            self.show_error(*known)
            return
        log_path = self.businesses_dir / ERROR_LOG_NAME
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as file:
                file.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} (windowed app) ---\n")
                file.write("".join(traceback.format_exception(error_type, error,
                                                              error_traceback)))
            where = f"Technical details were saved to {log_path}"
        except OSError:
            where = "The technical details couldn't be saved."
        self.show_error("Something went wrong",
                        f"Sorry, something unexpected went wrong, so CashPilot stopped this "
                        f"action. Your saved data wasn't changed by it.\n\n{where}")

    # --- Moving between screens ----------------------------------------------

    def replace_frame(self):
        """Clear the window and return a fresh frame to build the next screen in."""
        if self.frame is not None:
            self.frame.destroy()
        self.frame = tk.Frame(self.root, background=widgets.BACKGROUND)
        self.frame.pack(fill="both", expand=True)
        return self.frame

    def show_start(self):
        """The start screen (no business open)."""
        self.folder = None
        self.current_page = "start"
        self.menu_buttons = {}
        self.root.title(WINDOW_TITLE)
        StartPage(self.replace_frame(), self).pack(fill="both", expand=True)

    def open_business(self, folder):
        """
        Open a business and show its home screen. Like the terminal version,
        this first runs the category rules on any saved transactions that are
        still Uncategorized.
        """
        business = profile.load_profile(folder)
        profile.effective_settings(business, storage.load_config())    # checks the settings
        try:
            categorizer.apply_rules_to_saved(folder, profile.load_template(business["template_id"]))
        except StorageError:
            pass        # a damaged file is explained on the pages that use it
        self.folder = folder
        self.root.title(f"{WINDOW_TITLE} - {business['business_name']}")
        self.build_menu(business)
        self.show_page("home")

    def open_sample(self, slug):
        """Load a sample business (or reopen it, or start it over) and open it."""
        if profile.sample_is_loaded(slug, self.businesses_dir):
            answer = self.ask_choice(
                "Sample business",
                "This sample is already loaded. Open it as it is, or start over with the "
                "original sample data? Starting over erases any changes you made to this "
                "sample.",
                [("open", "Open it as it is"), ("reset", "Start over")])
            if answer is None:
                return
            if answer == "reset":
                profile.load_sample_business(slug, self.businesses_dir, reset=True)
        else:
            profile.load_sample_business(slug, self.businesses_dir)
        self.open_business(storage.business_folder(slug, self.businesses_dir))

    def build_menu(self, business):
        """The left-hand menu (and an empty area for the pages on the right)."""
        frame = self.replace_frame()
        menu = tk.Frame(frame, background=widgets.SIDEBAR, width=MENU_WIDTH)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)        # keep the menu's width fixed
        tk.Label(menu, text="CashPilot", font=widgets.HEADING, foreground="white",
                 background=widgets.SIDEBAR, anchor="w").pack(fill="x", padx=18, pady=(18, 0))
        tk.Label(menu, text=business["business_name"], font=widgets.SMALL, foreground="#D1D5DB",
                 background=widgets.SIDEBAR, anchor="w", justify="left", wraplength=210).pack(
            fill="x", padx=18, pady=(2, 14))
        self.menu_buttons = {}
        for key, label, _step, _terminal in PAGES:
            if key == "share":            # a gap before the sharing and housekeeping pages
                tk.Frame(menu, background=widgets.SIDEBAR, height=14).pack(fill="x")
            button = ttk.Button(menu, text=label, style="Sidebar.TButton",
                                command=lambda key=key: self.show_page(key))
            button.pack(fill="x")
            self.menu_buttons[key] = button
        ttk.Button(menu, text="Switch business", style="Sidebar.TButton",
                   command=self.show_start).pack(side="bottom", fill="x", pady=(0, 14))
        self.content = tk.Frame(frame, background=widgets.BACKGROUND)
        self.content.pack(side="left", fill="both", expand=True)

    def go_to(self, action):
        """Open the page a home-screen button points to."""
        page, options = ACTION_PAGES.get(action, (action, {}))
        self.show_page(page, **options)

    def chart_width(self):
        """
        The widest a chart can be on a page right now, in pixels: the window
        minus the menu, the page's margins, and the scrollbar.
        """
        width = self.root.winfo_width()
        if width < SMALLEST_SIZE[0]:          # not drawn yet (e.g. in tests): the starting size
            width = WINDOW_SIZE[0]
        return width - MENU_WIDTH - 120

    def show_page(self, key, **options):
        """
        Show one page of the open business on the right of the menu. Any
        `options` go to the page, e.g. a message to show after a change.
        """
        self.current_page = key
        for page_key, button in self.menu_buttons.items():
            button.configure(style="Current.Sidebar.TButton" if page_key == key
                             else "Sidebar.TButton")
        for child in self.content.winfo_children():
            child.destroy()
        if key not in BUILT_PAGES:
            self.show_not_built(key)
            return
        try:
            data = load_business_data(self.folder)
        except (ProfileError, StorageError) as error:
            self.show_problem(error)
            return
        BUILT_PAGES[key](self.content, self, data, **options).pack(fill="both", expand=True)

    def show_not_built(self, key):
        """An honest placeholder for a page that the window doesn't have yet."""
        _key, label, step, terminal = next(page for page in PAGES if page[0] == key)
        box = tk.Frame(self.content, background=widgets.BACKGROUND, padx=36, pady=32)
        box.pack(fill="both", expand=True)
        widgets.text(box, label, font=widgets.TITLE)
        widgets.text(box, f"Not built yet in the windowed app (coming in Step {step}).",
                     font=widgets.BOLD, pady=(12, 6))
        if terminal.startswith("option"):
            terminal = (f"You can already do this in the terminal version: in the CashPilot "
                        f"folder, run python main.py, open this business, and choose {terminal}.")
        widgets.text(box, terminal)

    def show_problem(self, error):
        """Explain a damaged file instead of showing the page."""
        box = tk.Frame(self.content, background=widgets.BACKGROUND, padx=36, pady=32)
        box.pack(fill="both", expand=True)
        heading, message = friendly_message(error)
        widgets.text(box, heading, font=widgets.TITLE)
        widgets.text(box, message, pady=(12, 0))


def main():
    """Open the window and wait for clicks."""
    if sys.platform == "win32":
        try:                      # sharp text on high-resolution Windows screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    CashPilotApp(root)
    # Bring the window to the front (it can open behind VS Code on a Mac).
    root.lift()
    root.attributes("-topmost", True)
    root.after(400, lambda: root.attributes("-topmost", False))
    root.focus_force()
    root.mainloop()


if __name__ == "__main__":
    main()

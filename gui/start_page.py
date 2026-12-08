"""
The start screen: what CashPilot is for, then three ways in:
  1. Try a sample business (simulated data, nothing to set up).
  2. Open a business that's already saved.
  3. Set up a new business by answering three questions: its name, the
     type of business, and today's bank balance. Everything else (margin
     targets, safety limits) starts from sensible defaults and can be
     changed later in Settings.
"""

import tkinter as tk
from datetime import date
from tkinter import ttk

from cashpilot import profile, storage
from cashpilot import ui_helpers as ui
from cashpilot.profile import ProfileError
from gui import widgets

PURPOSE = ("CashPilot turns your bank transactions into clear answers: how your business is "
           "doing, how long your cash will last, what needs your attention, and what you can "
           "afford.")
INTENDED_USER = ("It's built for owners of small businesses (about 1 to 50 people) who have bank "
                 "data but no finance staff.")

SAMPLE_DESCRIPTIONS = {
    "riverbend_coffee": "A coffee shop with 18 months of data: healthy but seasonal, with a few "
                        "problems to find.",
    "nimbus_labs": "A software startup with 12 months of data that is burning through its cash.",
    "brightpath_agency": "A marketing agency with 12 months of data that relies on one big "
                         "client.",
}

# Examples for the setup questions that need typing. (The balance's example
# goes in the sentence under its box, which wraps: next to the question it
# didn't fit in the smallest window.)
NAME_EXAMPLE = "e.g. Corner Cafe"
BALANCE_NOTE = ("All your business bank accounts together, in dollars, e.g. 12500 or "
                "$12,500.00. Transactions dated after today are added to it.")


def question(parent, text, example=""):
    """A numbered setup question in bold, with a short example after it in grey."""
    line = tk.Frame(parent, background=parent.cget("background"))
    line.pack(fill="x")
    tk.Label(line, text=text, font=widgets.BOLD, background=parent.cget("background"),
             foreground=widgets.TEXT).pack(side="left")
    if example:
        tk.Label(line, text=example, font=widgets.SMALL, background=parent.cget("background"),
                 foreground=widgets.MUTED).pack(side="left", padx=(8, 0))


def build_new_profile(name, template_id, balance_text, today, businesses_dir):
    """
    Check the three setup answers and return a new profile (not saved yet).
    Raises ProfileError listing every problem, so the owner can fix them all at once.
    """
    problems = []
    name_issue = profile.name_problem(name, businesses_dir)
    if name_issue:
        problems.append(name_issue)
    balance = ui.parse_number(balance_text)
    if not balance_text.strip():
        problems.append("Enter today's bank balance (0 if the account is empty).")
    elif balance is None:
        problems.append("Today's bank balance must be a number, like 12500 or $12,500.00.")
    elif balance < 0:
        problems.append("Today's bank balance can't be below $0.")
    if problems:
        raise ProfileError(problems)
    return profile.new_profile(name, template_id, round(balance, 2), today.isoformat())


class StartPage(tk.Frame):
    """The first screen, shown when no business is open."""

    def __init__(self, parent, app):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=36, pady=28)
        content.pack(fill="both", expand=True)

        widgets.text(content, "CashPilot", font=widgets.TITLE)
        widgets.text(content, "A virtual CFO for small businesses", font=widgets.HEADING,
                     color=widgets.MUTED, pady=(0, 10))
        widgets.text(content, PURPOSE)
        widgets.text(content, INTENDED_USER, pady=(4, 20))

        columns = tk.Frame(content, background=widgets.BACKGROUND)
        columns.pack(fill="x")
        for column in range(3):
            columns.columnconfigure(column, weight=1, uniform="start")
        self.add_samples(columns).grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.add_saved_businesses(columns).grid(row=0, column=1, sticky="nsew", padx=6)
        self.add_setup(columns).grid(row=0, column=2, sticky="nsew", padx=(12, 0))

        widgets.text(content, "Disclaimer", font=widgets.SMALL_BOLD, color=widgets.MUTED,
                     pady=(24, 0))
        widgets.text(content, app.DISCLAIMER, font=widgets.SMALL, color=widgets.MUTED)
        widgets.text(content, "Prefer typing? The terminal version has every feature too: run "
                              "python main.py in the CashPilot folder.",
                     font=widgets.SMALL, color=widgets.MUTED, pady=(8, 0))

    # --- 1. Samples ---------------------------------------------------------

    def add_samples(self, parent):
        box = widgets.panel(parent)
        widgets.text(box, "Try a sample business", font=widgets.HEADING)
        widgets.text(box, "Explore every feature with SIMULATED data. Nothing to set up.",
                     color=widgets.MUTED, pady=(2, 10))
        for sample in profile.list_sample_businesses():
            ttk.Button(box, text=sample["business_name"],
                       command=lambda slug=sample["slug"]: self.app.open_sample(slug)).pack(
                fill="x", pady=(8, 2))
            widgets.text(box, SAMPLE_DESCRIPTIONS.get(sample["slug"], ""), font=widgets.SMALL,
                         color=widgets.MUTED)
        return box

    # --- 2. Saved businesses -------------------------------------------------

    def add_saved_businesses(self, parent):
        box = widgets.panel(parent)
        widgets.text(box, "Open your business", font=widgets.HEADING)
        self.saved = storage.list_businesses(self.app.businesses_dir)
        if not self.saved:
            widgets.text(box, "No businesses saved yet. Try a sample, or set up your own "
                              "business on the right.", color=widgets.MUTED, pady=(2, 0))
            return box
        widgets.text(box, "Choose one, then click Open.", color=widgets.MUTED, pady=(2, 10))
        self.saved_list = tk.Listbox(box, height=min(max(len(self.saved), 4), 10),
                                     font=widgets.BODY, activestyle="none", exportselection=False,
                                     highlightthickness=1, highlightbackground=widgets.BORDER,
                                     selectbackground=widgets.ACCENT, relief="flat")
        for business in self.saved:
            label = business["business_name"] + ("  (sample)" if business["is_sample"] else "")
            self.saved_list.insert("end", label)
        self.saved_list.selection_set(0)
        self.saved_list.pack(fill="x")
        self.saved_list.bind("<Double-Button-1>", lambda event: self.open_selected())
        ttk.Button(box, text="Open", style="Primary.TButton",
                   command=self.open_selected).pack(anchor="w", pady=(10, 0))
        return box

    def open_selected(self):
        """Open the business chosen in the list."""
        chosen = self.saved_list.curselection()
        if not chosen:
            self.app.show_error("Open a business", "Choose a business in the list first.")
            return
        slug = self.saved[chosen[0]]["slug"]
        self.app.open_business(storage.business_folder(slug, self.app.businesses_dir))

    # --- 3. Setup ------------------------------------------------------------

    def add_setup(self, parent):
        box = widgets.panel(parent)
        widgets.text(box, "Set up your business", font=widgets.HEADING)
        widgets.text(box, "Three questions. Everything else starts with sensible defaults you "
                          "can change later in Settings.", color=widgets.MUTED, pady=(2, 10))

        question(box, "1. Business name", NAME_EXAMPLE)
        self.name = tk.StringVar()
        ttk.Entry(box, textvariable=self.name, font=widgets.BODY).pack(fill="x", pady=(2, 10))

        question(box, "2. Type of business")
        self.templates = profile.list_templates()
        self.template_name = tk.StringVar(value=self.templates[0]["name"])
        choice = ttk.Combobox(box, textvariable=self.template_name, state="readonly",
                              font=widgets.BODY,
                              values=[template["name"] for template in self.templates])
        choice.pack(fill="x", pady=(2, 2))
        self.template_note = widgets.text(box, self.templates[0]["description"],
                                          font=widgets.SMALL, color=widgets.MUTED, pady=(0, 10))
        choice.bind("<<ComboboxSelected>>", lambda event: self.template_note.configure(
            text=self.chosen_template()["description"]))

        question(box, "3. Today's bank balance")
        self.balance = tk.StringVar()
        ttk.Entry(box, textvariable=self.balance, font=widgets.BODY).pack(fill="x", pady=(2, 2))
        widgets.text(box, BALANCE_NOTE, font=widgets.SMALL, color=widgets.MUTED, pady=(0, 12))
        ttk.Button(box, text="Create my business", style="Primary.TButton",
                   command=self.create_business).pack(anchor="w")
        return box

    def chosen_template(self):
        """The template whose name is selected in the drop-down list."""
        for template in self.templates:
            if template["name"] == self.template_name.get():
                return template
        return self.templates[0]

    def create_business(self):
        """Check the three answers, then create and open the business."""
        try:
            new = build_new_profile(self.name.get(), self.chosen_template()["template_id"],
                                    self.balance.get(), date.today(), self.app.businesses_dir)
        except ProfileError as error:
            self.app.show_error("Please check your answers", "\n".join(error.problems))
            return
        folder = profile.create_business(new, self.app.businesses_dir)
        self.app.open_business(folder)

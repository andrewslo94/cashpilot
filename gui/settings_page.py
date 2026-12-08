"""
The "Settings" page (the rest of Feature 1: business setup), in four tabs:

  1. Business profile: name, opening cash balance and its date, and margin
     targets. (The type of business can't be changed, because the categories
     come from it.)
  2. Alerts & assumptions: every threshold from config.json, with the value
     in use. A value you changed is marked "your own" and can go back to
     the standard value.
  3. Loans: the business's existing loans (used by the forecast, debt
     coverage, and the Decision lab); add or remove one.
  4. Budget: a link to the budget editor on "How am I doing?".

Every change is checked and saved by cashpilot/profile.py, which also
records it in the activity history (the same code the terminal version uses).
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import profile, storage
from cashpilot import ui_helpers as ui
from gui import widgets
from gui.decision_lab import read_number

TABS = [("profile", "Business profile"), ("alerts", "Alerts & assumptions"),
        ("loans", "Loans"), ("budget", "Budget")]

# "Add a loan": (key, question, example). The examples are the sample coffee
# shop's loan. The rate's example matters most: 7.5, not 0.075.
LOAN_QUESTIONS = [("name", "Loan name", "e.g. Equipment loan"),
                  ("balance", "Balance left, $", "e.g. 27746.25"),
                  ("rate", "Interest rate, % a year", "e.g. 7.5 means 7.5%"),
                  ("payment", "Monthly payment, $", "e.g. 1202.28"),
                  ("months", "Months left to pay", "e.g. 25")]


def loan_text(loan):
    """A loan in one line, e.g. "Equipment loan: $18,400 at 7.0%, $567.89/month, 34 months left"."""
    text = (f"{loan['name']}: {ui.format_money(loan['balance'])} at "
            f"{ui.format_pct(loan['annual_rate_pct'])}, "
            f"{ui.format_money(loan['monthly_payment'], cents=True)}/month, "
            f"{loan['remaining_months']} months left")
    return text + (", variable rate" if loan["is_variable"] else "")


class SettingsPage(tk.Frame):
    """Settings: profile, alerts and assumptions, loans, and the budget."""

    def __init__(self, parent, app, data, tab=None, message=None):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.data = data
        self.profile = data["profile"]
        self.config = storage.load_config()
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        widgets.text(content, "Settings", font=widgets.TITLE)
        widgets.text(content, "Change your business's details, alert levels, and loans. Every "
                              "change is checked first and recorded in your activity history.",
                     color=widgets.MUTED, pady=(4, 8))
        if message:
            widgets.level_line(content, "good", message, font=widgets.BOLD, pady=(0, 8))
        self.notebook = ttk.Notebook(content)
        self.notebook.pack(fill="x")
        for key, label in TABS:
            frame = tk.Frame(self.notebook, background=widgets.SURFACE, padx=16, pady=14)
            self.notebook.add(frame, text=label)
            if key == "profile":
                self.build_profile(frame)
            elif key == "alerts":
                self.build_alerts(frame)
            elif key == "loans":
                self.build_loans(frame)
            else:
                self.build_budget(frame)
        keys = [key for key, _label in TABS]
        if tab in keys:
            self.notebook.select(keys.index(tab))

    def saved(self, tab, message):
        """Show the page again (with fresh data) and a confirmation."""
        self.app.show_page("settings", tab=tab, message=message)

    # --- Business profile --------------------------------------------------------------

    def build_profile(self, tab):
        current = self.profile
        table = tk.Frame(tab, background=widgets.SURFACE)
        table.pack(fill="x")
        self.fields = {
            "business_name": tk.StringVar(value=current["business_name"]),
            "opening_cash": tk.StringVar(value=f"{current['opening_cash']:,.2f}"),
            "opening_cash_date": tk.StringVar(value=current["opening_cash_date"]),
            "target_gross_margin_pct": tk.StringVar(
                value=f"{current['target_gross_margin_pct']:g}"),
            "target_net_margin_pct": tk.StringVar(value=f"{current['target_net_margin_pct']:g}"),
        }
        hints = {"opening_cash": "$, e.g. 12500",
                 "opening_cash_date": "YYYY-MM-DD, e.g. 2026-11-30",
                 "target_gross_margin_pct": "e.g. 65 means 65%",
                 "target_net_margin_pct": "e.g. 8 means 8%"}
        for row, (key, label) in enumerate(profile.EDITABLE_FIELDS.items()):
            tk.Label(table, text=label, font=widgets.BODY, background=widgets.SURFACE,
                     foreground=widgets.TEXT, anchor="w").grid(row=row, column=0, sticky="w",
                                                               pady=2)
            ttk.Entry(table, textvariable=self.fields[key], width=24, font=widgets.BODY).grid(
                row=row, column=1, sticky="w", padx=8, pady=2)
            tk.Label(table, text=hints.get(key, ""), font=widgets.SMALL,
                     background=widgets.SURFACE, foreground=widgets.MUTED, anchor="w").grid(
                row=row, column=2, sticky="w")
        widgets.text(tab, "The opening cash balance is what was in the bank on the opening "
                          "cash date. Transactions after that date are added to it.",
                     font=widgets.SMALL, color=widgets.MUTED, pady=(8, 0))
        template = self.data["template"]["name"]
        widgets.text(tab, f"Type of business: {template}. It can't be changed, because your "
                          "categories and rules come from it.", font=widgets.SMALL,
                     color=widgets.MUTED, pady=(4, 0))
        ttk.Button(tab, text="Save changes", style="Primary.TButton",
                   command=self.save_profile).pack(anchor="w", pady=(10, 0))

    def save_profile(self):
        """Check the profile boxes and save what changed."""
        fields, problems = self.fields, []
        name = fields["business_name"].get().strip()
        name_issue = profile.name_problem(name, self.app.businesses_dir,
                                          own_slug=self.profile["slug"])
        if name_issue:
            problems.append(name_issue)
        cash = read_number(fields["opening_cash"], "Opening cash balance", problems)
        date_text = fields["opening_cash_date"].get().strip()
        opening_date = ui.parse_date(date_text)
        if opening_date is None:
            problems.append(f"Opening cash date: \"{date_text}\" isn't a date (use YYYY-MM-DD).")
        gross = read_number(fields["target_gross_margin_pct"], "Target gross margin", problems)
        net = read_number(fields["target_net_margin_pct"], "Target net margin", problems)
        if problems:
            self.app.show_error("Please check your answers", "\n".join(problems))
            return
        changes = {"business_name": name, "opening_cash": cash,
                   "opening_cash_date": opening_date, "target_gross_margin_pct": gross,
                   "target_net_margin_pct": net}
        changes = {key: value for key, value in changes.items() if value != self.profile[key]}
        if not changes:
            self.saved("profile", "No changes to save.")
            return
        # update_profile checks every value (e.g. targets from 0 to 100) before saving anything.
        profile.update_profile(self.data["folder"], self.profile, changes)
        if "business_name" in changes:
            self.app.open_business(self.data["folder"])     # the menu shows the new name
        self.saved("profile", "Saved your business profile.")

    # --- Alerts & assumptions ------------------------------------------------------------

    def build_alerts(self, tab):
        settings = self.data["settings"]
        own = self.profile["settings"]
        widgets.text(tab, "These decide when CashPilot warns you, and the assumptions behind "
                          "forecasts and decisions. A value you changed says \"Your own "
                          "value\".",
                     color=widgets.MUTED, pady=(0, 8))
        table = tk.Frame(tab, background=widgets.SURFACE)
        table.pack(fill="x")
        table.columnconfigure(0, weight=1)
        self.setting_boxes = {}
        for row, (key, (label, _kind, _lowest, _highest)) in enumerate(
                profile.SETTING_RULES.items()):
            words = tk.Frame(table, background=widgets.SURFACE)
            words.grid(row=row, column=0, sticky="ew", pady=3)
            widgets.WrapLabel(words, text=label, wraplength=300).pack(fill="x")
            if key in own:          # the owner's own value: say so, and offer the standard one
                note = tk.Frame(words, background=widgets.SURFACE)
                note.pack(fill="x")
                tk.Label(note, text=f"Your own value (standard: "
                                    f"{ui.format_value(self.config[key])})", font=widgets.SMALL,
                         background=widgets.SURFACE, foreground=widgets.MUTED).pack(side="left")
                ttk.Button(note, text="Use standard", style="Help.TButton",
                           command=lambda key=key: self.use_standard(key)).pack(side="left",
                                                                                padx=6)
            box = tk.StringVar(value=ui.format_value(settings[key]))
            ttk.Entry(table, textvariable=box, width=10, font=widgets.BODY,
                      justify="right").grid(row=row, column=1, sticky="ne", padx=8, pady=3)
            self.setting_boxes[key] = box
        ttk.Button(tab, text="Save changes", style="Primary.TButton",
                   command=self.save_alerts).pack(anchor="w", pady=(10, 0))

    def save_alerts(self):
        """Save the settings whose boxes changed (checked against their allowed ranges)."""
        settings, problems, changes = self.data["settings"], [], {}
        for key, box in self.setting_boxes.items():
            label, kind, _lowest, _highest = profile.SETTING_RULES[key]
            value = read_number(box, label, problems, whole=(kind == "int"))
            if value is not None and value != settings[key]:
                changes[key] = value
        if problems:
            self.app.show_error("Please check your answers", "\n".join(problems))
            return
        if not changes:
            self.saved("alerts", "No changes to save.")
            return
        # update_profile checks each range and that warning levels sit above critical ones.
        profile.update_profile(self.data["folder"], self.profile, changes, config=self.config)
        count = len(changes)
        self.saved("alerts", f"Saved {count} setting{'' if count == 1 else 's'}.")

    def use_standard(self, key):
        """Go back to config.json's standard value for one setting."""
        profile.update_profile(self.data["folder"], self.profile, {key: None},
                               config=self.config)
        self.saved("alerts", f"{profile.SETTING_RULES[key][0]}: back to the standard value.")

    # --- Loans -------------------------------------------------------------------------

    def build_loans(self, tab):
        widgets.text(tab, "Loans you're paying back now. Their payments are used in your cash "
                          "forecast, debt coverage (DSCR), and the Decision lab.",
                     color=widgets.MUTED, pady=(0, 8))
        loans = self.profile["loans"]
        if not loans:
            widgets.text(tab, "No loans entered.", font=widgets.BOLD)
        for index, loan in enumerate(loans):
            line = tk.Frame(tab, background=widgets.SURFACE)
            line.pack(fill="x", pady=2)
            # The button first, so the description can't squeeze it.
            ttk.Button(line, text="Remove",
                       command=lambda index=index: self.remove_loan(index)).pack(side="right")
            widgets.WrapLabel(line, text=loan_text(loan)).pack(side="left", fill="x",
                                                               expand=True)

        widgets.text(tab, "Add a loan", font=widgets.HEADING, pady=(14, 4))
        table = tk.Frame(tab, background=widgets.SURFACE)
        table.pack(fill="x")
        self.loan_boxes = {key: tk.StringVar() for key in
                           ("name", "balance", "rate", "payment", "months")}
        for row, (key, label, hint) in enumerate(LOAN_QUESTIONS):
            tk.Label(table, text=label, font=widgets.BODY, background=widgets.SURFACE,
                     foreground=widgets.TEXT, anchor="w").grid(row=row, column=0, sticky="w",
                                                               pady=2)
            ttk.Entry(table, textvariable=self.loan_boxes[key], width=18,
                      font=widgets.BODY).grid(row=row, column=1, sticky="w", padx=8, pady=2)
            tk.Label(table, text=hint, font=widgets.SMALL, background=widgets.SURFACE,
                     foreground=widgets.MUTED, anchor="w").grid(row=row, column=2, sticky="w")
        self.loan_variable = tk.BooleanVar(value=False)
        ttk.Checkbutton(tab, style="Panel.TCheckbutton", variable=self.loan_variable,
                        text="The interest rate can change (variable rate)").pack(anchor="w",
                                                                                 pady=(6, 0))
        ttk.Button(tab, text="Add loan", style="Primary.TButton",
                   command=self.add_loan).pack(anchor="w", pady=(10, 0))

    def add_loan(self):
        boxes, problems = self.loan_boxes, []
        balance = read_number(boxes["balance"], "Balance left", problems)
        rate = read_number(boxes["rate"], "Interest rate", problems)
        payment = read_number(boxes["payment"], "Monthly payment", problems)
        months = read_number(boxes["months"], "Months left to pay", problems, whole=True)
        if problems:
            self.app.show_error("Please check your answers", "\n".join(problems))
            return
        # new_loan checks the values (e.g. a payment large enough to pay the loan off).
        loan = profile.new_loan(boxes["name"].get(), balance, rate, payment, months,
                                self.loan_variable.get())
        profile.add_loan(self.data["folder"], self.profile, loan)
        self.saved("loans", f"Added the loan \"{loan['name']}\".")

    def remove_loan(self, index):
        name = self.profile["loans"][index]["name"]
        answer = self.app.ask_choice("Remove a loan", f"Remove \"{name}\" from your loans? Your "
                                                      "forecast will no longer include its "
                                                      "payments.", [("remove", "Remove it")])
        if answer != "remove":
            return
        profile.remove_loan(self.data["folder"], self.profile, index)
        self.saved("loans", f"Removed the loan \"{name}\".")

    # --- Budget --------------------------------------------------------------------------

    def build_budget(self, tab):
        widgets.text(tab, "Your monthly budget is on \"How am I doing?\", on the Budget vs "
                          "actual tab, next to how each month compares with it.", pady=(0, 10))
        ttk.Button(tab, text="Edit my budget", style="Primary.TButton",
                   command=lambda: self.app.show_page("performance", tab="budget",
                                                      editing=True)).pack(anchor="w")

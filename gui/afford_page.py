"""
The "Can I afford it?" page (Feature 6: the Decision lab).

Four tabs:
  1. Quick check: one purchase, paid from cash or with a loan. The answer
     comes first in plain words ("Yes, you can afford it" / "Not
     comfortably" / "No"), based on whether cash stays above the safety
     cushion and, for a loan, whether the payments fit your limits. Then the
     numbers, "Is it worth it?" (payback, NPV, IRR), and the assumptions.
  2. Advanced: compare uses of money (1 to 4 options, spec 6A).
  3. Advanced: ways to raise money (loan, line of credit, equity, spec 6B).
  4. Saved decisions.

The tabs for the Advanced Decision lab are in gui/decision_lab.py. All the
math is in cashpilot/decisions.py (the same code the terminal version uses).
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import decisions
from cashpilot import ui_helpers as ui
from cashpilot.storage import StorageError
from gui import decision_lab, widgets
from gui.decision_lab import format_dscr, format_irr, format_runway, read_number
from gui.performance_page import signed_money

TABS = [("quick", "Quick check"), ("compare", "Advanced: compare options"),
        ("raise", "Advanced: raise money"), ("saved", "Saved decisions")]
QUICK_TERMS = ["cash_cushion", "runway", "dscr", "payback", "npv", "irr", "useful_life"]
ADVANCED_TERMS = ["npv", "irr", "payback", "discount_rate", "dscr", "payroll_burden",
                  "salvage_value", "line_of_credit", "equity", "pre_money", "post_money"]


def quick_answer(result, start):
    """
    The quick check's answer, as (level, headline):
      - "No" (critical) if cash would go below $0 in the next 12 months
      - "Yes" (good) if cash stays above the safety cushion and any loan
        payments fit your debt limits
      - otherwise "Not comfortably" (warning), saying why
    """
    lowest, cushion = result["lowest_cash"], start["cushion"]
    if lowest < 0:
        return "critical", (f"No: at your current pace, your cash would fall to "
                            f"{ui.format_money(lowest)} within 12 months.")
    reasons = []
    if lowest < cushion:
        reasons.append(f"your cash would drop to {ui.format_money(lowest)}, below your safety "
                       f"cushion of {ui.format_money(cushion)}")
    debt_rows = [row for row in result["criteria"][3:] if row["passed"] is not None]
    reasons += [row["detail"] for row in debt_rows if not row["passed"]]
    if reasons:
        return "warning", "Not comfortably: " + "; ".join(reasons) + "."
    if debt_rows:
        return "good", ("Yes, you can afford it: your cash stays above your safety cushion, and "
                        "the loan payments fit your limits.")
    return "good", "Yes, you can afford it: your cash stays above your safety cushion."


def worth_it_sentence(result):
    """Whether the purchase pays for itself, in plain words."""
    details = result["option"]["details"]
    if details["monthly_in"] - details["monthly_cost"] <= 0 and result["option"]["salvage"] == 0:
        return ("It doesn't bring in more than it costs each month, so it won't pay for itself. "
                "That can still be fine for something you simply need.")
    payback = result["payback_months"]
    if payback is None:
        return f"It doesn't pay for itself within its {result['life_months']}-month life."
    text = f"It pays for itself in {payback} months."
    if result["npv"] > 0:
        text += " Over its life it's worth more than it costs, even after allowing for the time "
        text += "value of money (NPV above $0)."
    return text


class AffordPage(tk.Frame):
    """Can I afford it? A quick check first, the full Decision lab under Advanced."""

    def __init__(self, parent, app, data, tab=None, message=None):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.data = data
        self.start = decisions.starting_point(data["profile"], data["transactions"],
                                              data["types"], data["settings"])
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        title = tk.Frame(content, background=widgets.BACKGROUND)
        title.pack(fill="x")
        tk.Label(title, text="Can I afford it?", font=widgets.TITLE,
                 background=widgets.BACKGROUND, foreground=widgets.TEXT).pack(side="left")
        widgets.help_button(title, QUICK_TERMS, app.show_info).pack(side="left", padx=12)
        widgets.text(content, "Check a purchase against your cash and your own limits. CashPilot "
                              "shows the trade-offs; it doesn't tell you what to do.",
                     color=widgets.MUTED, pady=(4, 8))
        if message:
            widgets.level_line(content, "good", message, font=widgets.BOLD, pady=(0, 8))
        if self.start is None:
            widgets.text(content, "CashPilot needs at least one complete month of transactions "
                                  "before it can check a decision.", font=widgets.BOLD,
                         pady=(4, 8))
            ttk.Button(content, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
        else:
            widgets.text(content, f"Today: cash {ui.format_money(self.start['cash'])}; average "
                                  f"month {signed_money(self.start['average_net_cash_flow'])}; "
                                  f"runway {format_runway(self.start['runway_months'])}; safety "
                                  f"cushion {ui.format_money(self.start['cushion'])}; debt "
                                  f"coverage (DSCR) {format_dscr(self.start['dscr'], 'no debt')}.",
                         pady=(0, 8))

        self.notebook = ttk.Notebook(content)
        self.notebook.pack(fill="x")
        keys = [key for key, _label in TABS]
        for key, label in TABS:
            if self.start is None and key != "saved":
                continue                     # without data, only saved decisions can be shown
            frame = tk.Frame(self.notebook, background=widgets.SURFACE, padx=16, pady=14)
            self.notebook.add(frame, text=label)
            if key == "quick":
                self.build_quick(frame)
            elif key == "compare":
                self.compare = decision_lab.CompareOptions(frame, self)
                self.compare.pack(fill="x")
                self.advanced_help(frame)
            elif key == "raise":
                self.raise_money = decision_lab.RaiseMoney(frame, self)
                self.raise_money.pack(fill="x")
                self.advanced_help(frame)
            else:
                self.build_saved(frame)
        shown = [key for key in keys if self.start is not None or key == "saved"]
        if tab in shown:
            self.notebook.select(shown.index(tab))

    def advanced_help(self, frame):
        widgets.help_button(frame, ADVANCED_TERMS, self.app.show_info).pack(anchor="w",
                                                                            pady=(10, 0))

    # --- Quick check ------------------------------------------------------------------

    def build_quick(self, tab):
        widgets.text(tab, "Tell CashPilot about the purchase:", font=widgets.BOLD, pady=(0, 6))
        table = tk.Frame(tab, background=widgets.SURFACE)
        table.pack(fill="x")
        self.quick = {key: tk.StringVar(value=default) for key, default in (
            ("name", ""), ("cost", ""), ("monthly_in", "0"), ("monthly_cost", "0"),
            ("life", ""), ("loan_rate", ""), ("loan_months", ""))}
        questions = [("name", "What is it?", "e.g. Espresso machine"),
                     ("cost", "What does it cost? $", ""),
                     ("monthly_in", "Extra money it brings in each month, $",
                      "more sales or savings; 0 if none"),
                     ("monthly_cost", "Extra cost each month, $", "upkeep, supplies"),
                     ("life", "How many months will it be useful?", "e.g. 36 for 3 years")]
        for row, (key, label, hint) in enumerate(questions):
            decision_lab.form_row(table, row, label, self.quick[key], hint)
        self.pay_with = tk.StringVar(value="cash")
        pay = tk.Frame(tab, background=widgets.SURFACE)
        pay.pack(fill="x", pady=(8, 0))
        tk.Label(pay, text="How will you pay?", font=widgets.BODY, background=widgets.SURFACE,
                 foreground=widgets.TEXT).pack(side="left")
        for value, label in (("cash", "From my cash"), ("loan", "With a new loan")):
            ttk.Radiobutton(pay, text=label, value=value, variable=self.pay_with,
                            style="Panel.TRadiobutton").pack(side="left", padx=(10, 0))
        loan = tk.Frame(tab, background=widgets.SURFACE)
        loan.pack(fill="x")
        decision_lab.form_row(loan, 0, "Loan interest rate, % a year", self.quick["loan_rate"],
                              "only if borrowing")
        decision_lab.form_row(loan, 1, "Loan term, months", self.quick["loan_months"],
                              "only if borrowing")
        ttk.Button(tab, text="Can I afford it?", style="Primary.TButton",
                   command=self.check).pack(anchor="w", pady=(10, 0))
        self.quick_results = tk.Frame(tab, background=widgets.SURFACE)
        self.quick_results.pack(fill="x", pady=(12, 0))

    def check(self):
        """Check the purchase and show the answer, the numbers, and the assumptions."""
        answers, problems = self.quick, []
        cost = read_number(answers["cost"], "Cost", problems)
        monthly_in = read_number(answers["monthly_in"], "Extra money in", problems, default=0.0)
        monthly_cost = read_number(answers["monthly_cost"], "Extra cost", problems, default=0.0)
        life = read_number(answers["life"], "Months it will be useful", problems, whole=True)
        loan = None
        if self.pay_with.get() == "loan":
            loan = {"annual_rate_pct": read_number(answers["loan_rate"], "Loan interest rate",
                                                   problems),
                    "months": read_number(answers["loan_months"], "Loan term", problems,
                                          whole=True)}
        if problems:
            self.app.show_error("Please check your answers", "\n".join(problems))
            return
        name = answers["name"].get().strip() or "This purchase"
        option = decisions.investment_option(name, cost, monthly_in, monthly_cost, life, 0.0,
                                             loan)
        settings = self.data["settings"]
        self.quick_result = decisions.evaluate_option(option, self.start, settings)
        self.quick_assumptions = decisions.capital_assumptions(self.start, settings, [option])
        self.show_quick_result()

    def show_quick_result(self):
        result = self.quick_result
        for child in self.quick_results.winfo_children():
            child.destroy()
        box = widgets.panel(self.quick_results)
        box.pack(fill="x")
        level, headline = quick_answer(result, self.start)
        widgets.level_line(box, level, headline, font=widgets.HEADING)

        rows = [(["Cash right after paying", ui.format_money(result["cash_after"])], None),
                (["Lowest cash in the next 12 months", ui.format_money(result["lowest_cash"])],
                 None),
                (["Your safety cushion", ui.format_money(self.start["cushion"])], None),
                (["Runway afterwards", format_runway(result["runway_months"])], None)]
        if result["option"]["loan"]:
            rows += [(["Loan payment", f"{ui.format_money(result['loan_payment'])} a month"],
                      None),
                     (["Debt coverage (DSCR) afterwards", format_dscr(result["dscr_after"])],
                      None)]
        widgets.text(box, "The numbers", font=widgets.BOLD, pady=(12, 4))
        widgets.grid_table(box, None, rows).pack(fill="x")
        for row in result["criteria"][2:]:          # the cash and debt checks
            decision_lab.criterion_line(box, row)

        widgets.text(box, "Is it worth it?", font=widgets.BOLD, pady=(12, 2))
        widgets.text(box, worth_it_sentence(result))
        payback = result["payback_months"]
        widgets.text(box, f"Payback: {'N/A' if payback is None else f'{payback} months'}. "
                          f"NPV: {ui.format_money(result['npv'])}. IRR: "
                          f"{format_irr(result['irr'])} a year.", color=widgets.MUTED)
        decision_lab.assumptions_list(box, self.quick_assumptions)
        widgets.text(box, "This is decision support, not advice.", font=widgets.SMALL,
                     color=widgets.MUTED, pady=(6, 0))
        ttk.Button(box, text="Save this check (for your reports)",
                   command=self.save_quick).pack(anchor="w", pady=(10, 0))

    def save_quick(self):
        record = decisions.capital_record([self.quick_result], self.quick_assumptions)
        decisions.save_decision(self.data["folder"], record)
        self.app.show_page("afford", tab="saved",
                           message=f"Saved \"{record['title']}\". It's in your reports too.")

    # --- Saved decisions -----------------------------------------------------------------

    def build_saved(self, tab):
        try:
            self.records = list(reversed(decisions.load_decisions(self.data["folder"])))
        except StorageError as error:
            widgets.level_line(tab, "warning", str(error), font=widgets.BOLD)
            return
        if not self.records:
            widgets.text(tab, "No saved decisions yet. Save a check or a comparison to see it "
                              "here and in your reports.", color=widgets.MUTED)
            return
        widgets.text(tab, "Newest first. Choose one to see it.", color=widgets.MUTED,
                     pady=(0, 6))
        self.saved_list = tk.Listbox(tab, height=min(len(self.records), 6), font=widgets.BODY,
                                     activestyle="none", exportselection=False,
                                     highlightthickness=1, highlightbackground=widgets.BORDER,
                                     relief="flat", selectbackground=widgets.ACCENT)
        for record in self.records:
            self.saved_list.insert("end", f"{record['saved_on']}  {record['title']}")
        self.saved_list.pack(fill="x")
        self.saved_list.bind("<<ListboxSelect>>", lambda event: self.show_saved(
            self.saved_list.curselection()[0] if self.saved_list.curselection() else 0))
        self.saved_view = tk.Frame(tab, background=widgets.SURFACE)
        self.saved_view.pack(fill="x", pady=(12, 0))
        self.show_saved(0)

    def show_saved(self, index):
        self.saved_list.selection_clear(0, "end")
        self.saved_list.selection_set(index)
        for child in self.saved_view.winfo_children():
            child.destroy()
        decision_lab.show_saved_decision(self.saved_view, self.records[index])

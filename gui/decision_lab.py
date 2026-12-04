"""
The Advanced part of "Can I afford it?": the full Decision lab (Feature 6).

  - CompareOptions ("Compare uses of money", spec 6A): add 1 to 4 options
    (a purchase, a new hire, or paying down a loan), then compare them side
    by side: upfront cash, monthly effect, payback, NPV, IRR, cash, runway,
    debt coverage, and each of your criteria. Ranked by NPV.
  - RaiseMoney ("Ways to raise money", spec 6B): a bank loan, a line of
    credit, and equity for the same amount, side by side, with a
    plain-English summary of each.
  - show_saved_decision(): one saved comparison (used on the Saved tab).

All the math is in cashpilot/decisions.py and finance_math.py (the same code
the terminal version uses). This file reads the owner's answers and shows
the results. Nothing is advice: every result is checked against the owner's
own criteria.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import decisions
from cashpilot import ui_helpers as ui
from gui import widgets
from gui.performance_page import signed_money

KIND_CHOICES = {"Investment or purchase": "investment", "New hire": "hire",
                "Pay down a loan": "paydown"}
CRITERION_WORDS = {True: ("MET", "good"), False: ("NOT MET", "warning"), None: ("N/A", "none")}
NOT_ADVICE = ("This is decision support, not advice. Talk to a qualified professional before "
              "borrowing or selling part of the company.")


# ---------------------------------------------------------------------------
# Small helpers (plain functions, so they're easy to test)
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


def format_dscr(dscr, none_text="-"):
    """Debt coverage (DSCR) for display: "1.42", or `none_text` when there's none."""
    return none_text if dscr is None else f"{dscr:.2f}"


def read_number(variable, label, problems, default=None, whole=False):
    """
    Read a number from a typing box. A blank box gives `default` (or a
    problem if there's no default). Problems are added to the `problems` list.
    """
    text = variable.get().strip()
    if not text:
        if default is None:
            problems.append(f"{label}: please enter a number.")
        return default
    value = ui.parse_number(text)
    if value is None:
        problems.append(f"{label}: \"{text}\" isn't a number.")
        return None
    if whole:
        if value != int(value):
            problems.append(f"{label} must be a whole number.")
            return None
        return int(value)
    return value


def describe_loan(loan):
    """A loan in one line, e.g. "Equipment loan: $18,400.00 at 7% (24 months left)"."""
    return (f"{loan['name']}: {ui.format_money(loan['balance'], cents=True)} at "
            f"{loan['annual_rate_pct']:g}% ({loan['remaining_months']} months left)")


def capital_rows(results):
    """The side-by-side comparison as table rows (one column per option)."""
    labels = ["Upfront cash", "Monthly cash effect", "Payback", "NPV", "IRR (per year)",
              "Cash after paying", "Lowest cash (12 months)", "Runway after", "DSCR after",
              "Meets all your criteria"]
    columns = []
    for result in results:
        upfront = ui.format_money(result["upfront_cash"])
        if result["option"]["loan"]:
            upfront += " (loan)"
        payback = result["payback_months"]
        columns.append([upfront, signed_money(result["cash_impact"]),
                        "N/A" if payback is None else f"{payback} mo",
                        ui.format_money(result["npv"]), format_irr(result["irr"]),
                        ui.format_money(result["cash_after"]),
                        ui.format_money(result["lowest_cash"]),
                        format_runway(result["runway_months"]),
                        format_dscr(result["dscr_after"]),
                        "Yes" if result["meets_all"] else "No"])
    return [([label] + [column[number] for column in columns],
             "bold" if label == "Meets all your criteria" else None)
            for number, label in enumerate(labels)]


def funding_rows(results):
    """The side-by-side funding comparison as table rows (one column per way)."""
    labels = ["Monthly cost", "Total interest", "Ownership you keep", "Cash afterwards",
              "Runway afterwards", "DSCR afterwards", "Affordable for you"]
    columns = []
    for result in results:
        columns.append([ui.format_money(result["monthly_cost"]),
                        "-" if result["total_interest"] is None
                        else ui.format_money(result["total_interest"]),
                        f"{100 - result['ownership_sold_pct']:.1f}%",
                        ui.format_money(result["cash_after"]),
                        format_runway(result["runway_months"]),
                        format_dscr(result["dscr_after"], "no debt"),
                        {True: "Yes", False: "No", None: "-"}[result["meets_all"]]])
    return [([label] + [column[number] for column in columns],
             "bold" if label == "Affordable for you" else None)
            for number, label in enumerate(labels)]


# ---------------------------------------------------------------------------
# Building blocks for the forms and results
# ---------------------------------------------------------------------------

def form_row(table, row, label, variable, hint="", width=14):
    """One question in a form: a label, a typing box, and a hint after it."""
    tk.Label(table, text=label, font=widgets.BODY, background=widgets.SURFACE,
             foreground=widgets.TEXT, anchor="w", justify="left", wraplength=260).grid(
        row=row, column=0, sticky="w", pady=2)
    ttk.Entry(table, textvariable=variable, width=width, font=widgets.BODY).grid(
        row=row, column=1, sticky="w", padx=8, pady=2)
    if hint:
        tk.Label(table, text=hint, font=widgets.SMALL, background=widgets.SURFACE,
                 foreground=widgets.MUTED, anchor="w").grid(row=row, column=2, sticky="w")


def criterion_line(parent, row):
    """One criterion: MET / NOT MET / N/A, its name, and the numbers behind it."""
    word, level = CRITERION_WORDS[row["passed"]]
    line = tk.Frame(parent, background=parent.cget("background"))
    line.pack(fill="x", pady=1)
    tk.Label(line, text=word, font=widgets.SMALL_BOLD, foreground="white",
             background=widgets.LEVELS[level][1], padx=6, pady=1, width=8).pack(
        side="left", anchor="n", padx=(0, 8))
    widgets.WrapLabel(line, text=f"{row['label']}: {row['detail']}").pack(
        side="left", fill="x", expand=True)


def assumptions_list(parent, lines):
    """The assumptions behind a result (always shown)."""
    widgets.text(parent, "Assumptions", font=widgets.BOLD, pady=(12, 2))
    for line in lines:
        widgets.text(parent, "- " + line, font=widgets.SMALL, color=widgets.MUTED, pady=1)


def show_capital_results(parent, results, assumptions):
    """The capital comparison: ranks, the side-by-side table, each option's criteria."""
    for rank, result in enumerate(results, start=1):
        widgets.text(parent, f"#{rank}  {result['name']} "
                             f"({decisions.KIND_LABELS[result['kind']]})", font=widgets.BOLD)
    headings = [""] + [f"#{rank}" for rank in range(1, len(results) + 1)]
    widgets.grid_table(parent, headings, capital_rows(results)).pack(fill="x", pady=(8, 0))
    for rank, result in enumerate(results, start=1):
        widgets.text(parent, f"#{rank} {result['name']}: your criteria", font=widgets.BOLD,
                     pady=(12, 2))
        for row in result["criteria"]:
            criterion_line(parent, row)
        details = result["option"]["details"]
        if result["kind"] == "paydown":
            widgets.text(parent, f"Saves {ui.format_money(details['interest_saved'])} of "
                                 f"interest; the loan ends {details['months_saved']} months "
                                 f"sooner, freeing {ui.format_money(details['monthly_payment'])} "
                                 "a month after that.", color=widgets.MUTED, pady=(2, 0))
    widgets.text(parent, decisions.RANKING_NOTE, font=widgets.BOLD, pady=(12, 0))
    assumptions_list(parent, assumptions)


def show_funding_results(parent, amount, results, start, assumptions):
    """The funding comparison: the side-by-side table and a summary of each way."""
    widgets.text(parent, f"Ways to raise {ui.format_money(amount)}", font=widgets.HEADING)
    widgets.text(parent, f"Now: cash {ui.format_money(start['cash'])}, runway "
                         f"{format_runway(start['runway_months'])}, debt coverage (DSCR) "
                         f"{format_dscr(start['dscr'], 'no debt')}.", color=widgets.MUTED)
    headings = [""] + [result["name"] for result in results]
    widgets.grid_table(parent, headings, funding_rows(results)).pack(fill="x", pady=(8, 0))
    for result in results:
        widgets.text(parent, result["name"], font=widgets.BOLD, pady=(12, 0))
        widgets.text(parent, result["summary"])
    widgets.text(parent, NOT_ADVICE, font=widgets.BOLD, pady=(12, 0))
    assumptions_list(parent, assumptions)


def show_saved_decision(parent, record):
    """One saved decision, as it was when it was saved."""
    widgets.text(parent, record["title"], font=widgets.HEADING)
    widgets.text(parent, f"Saved on {record['saved_on']}", color=widgets.MUTED, pady=(0, 6))
    for option in record["options"]:
        if record["type"] == "capital":
            payback = option["payback_months"]
            irr = None if option["irr_pct"] is None else option["irr_pct"] / 100
            meets = "Meets" if option["meets_all"] else "Does not meet"
            widgets.text(parent, f"{option['name']}: NPV {ui.format_money(option['npv'])}, IRR "
                                 f"{format_irr(irr)}, payback "
                                 f"{'N/A' if payback is None else f'{payback} months'}. "
                                 f"{meets} all your criteria.", font=widgets.BOLD, pady=(8, 2))
            for row in option["criteria"]:
                criterion_line(parent, row)
        else:
            widgets.text(parent, option["name"], font=widgets.BOLD, pady=(8, 0))
            widgets.text(parent, option["summary"])
    if record["type"] == "capital":
        widgets.text(parent, record["ranking_note"], font=widgets.BOLD, pady=(10, 0))
    assumptions_list(parent, record["assumptions"])


# ---------------------------------------------------------------------------
# Compare uses of money (6A)
# ---------------------------------------------------------------------------

class CompareOptions(tk.Frame):
    """Add 1 to 4 options, then compare them side by side."""

    def __init__(self, parent, page):
        super().__init__(parent, background=widgets.SURFACE)
        self.page = page                      # the "Can I afford it?" page
        self.options = []                     # options added so far
        self.loans = page.data["profile"]["loans"]
        widgets.text(self, f"Add 1 to {decisions.MAX_OPTIONS} options, such as a new machine, a "
                           "new hire, or paying down a loan, then compare them side by side.",
                     color=widgets.MUTED, pady=(0, 8))
        self.added = tk.Frame(self, background=widgets.SURFACE)
        self.added.pack(fill="x")
        kinds = list(KIND_CHOICES) if self.loans else list(KIND_CHOICES)[:2]
        line = tk.Frame(self, background=widgets.SURFACE)
        line.pack(fill="x", pady=(8, 4))
        tk.Label(line, text="Add an option:", font=widgets.BOLD, background=widgets.SURFACE,
                 foreground=widgets.TEXT).pack(side="left")
        self.kind = tk.StringVar(value=kinds[0])
        ttk.Combobox(line, textvariable=self.kind, state="readonly", values=kinds,
                     font=widgets.BODY, width=22).pack(side="left", padx=8)
        self.kind.trace_add("write", lambda *_args: self.show_form())
        self.form = tk.Frame(self, background=widgets.SURFACE)
        self.form.pack(fill="x")
        self.buttons = tk.Frame(self, background=widgets.SURFACE)
        self.buttons.pack(fill="x", pady=(8, 0))
        self.add_button = ttk.Button(self.buttons, text="Add this option", command=self.add)
        self.add_button.pack(side="left")
        self.compare_button = ttk.Button(self.buttons, text="Compare", style="Primary.TButton",
                                         command=self.compare)
        self.compare_button.pack(side="left", padx=8)
        self.results = tk.Frame(self, background=widgets.SURFACE)
        self.results.pack(fill="x", pady=(12, 0))
        self.show_form()
        self.show_added()

    def show_form(self):
        """The questions for the chosen kind of option."""
        for child in self.form.winfo_children():
            child.destroy()
        settings = self.page.data["settings"]
        kind = KIND_CHOICES[self.kind.get()]
        self.answers = {}
        table = tk.Frame(self.form, background=widgets.SURFACE)
        table.pack(fill="x")

        def ask(key, label, default="", hint=""):
            self.answers[key] = tk.StringVar(value=default)
            form_row(table, len(self.answers), label, self.answers[key], hint)

        if kind == "investment":
            ask("name", "Short name", hint="e.g. Second espresso machine")
            ask("upfront", "Upfront cost, $")
            ask("monthly_in", "Extra money in each month, $", "0", "more sales or savings")
            ask("monthly_cost", "Extra cost each month, $", "0")
            ask("life", "Useful life, months")
            ask("salvage", "Worth at the end (salvage), $", "0")
            ask("loan_rate", "Loan interest rate, % a year", hint="only if borrowing")
            ask("loan_months", "Loan term, months", hint="only if borrowing")
            self.use_loan = tk.BooleanVar(value=False)
            ttk.Checkbutton(self.form, style="Panel.TCheckbutton", variable=self.use_loan,
                            text="Pay for it with a new loan").pack(anchor="w", pady=(4, 0))
        elif kind == "hire":
            ask("name", "Short name", hint="e.g. Barista")
            ask("salary", "Monthly salary, $")
            ask("burden", "Burden rate, %", f"{settings['payroll_burden_pct']:g}",
                "payroll taxes and benefits")
            ask("benefit", "Revenue or savings each month, $", "0", "0 if none")
            ask("months", "Months to look at", f"{settings['max_payback_months']:g}")
            ask("start", "Start month", "1", "1 = next month")
            ask("hiring_cost", "One-time hiring cost, $", "0")
        else:
            self.loan_choice = tk.StringVar(value=describe_loan(self.loans[0]))
            line = tk.Frame(table, background=widgets.SURFACE)
            line.grid(row=0, column=0, columnspan=3, sticky="w", pady=2)
            tk.Label(line, text="Which loan?", font=widgets.BODY, background=widgets.SURFACE,
                     foreground=widgets.TEXT).pack(side="left")
            ttk.Combobox(line, textvariable=self.loan_choice, state="readonly", font=widgets.BODY,
                         width=40, values=[describe_loan(loan) for loan in self.loans]).pack(
                side="left", padx=8)
            ask("extra", "Extra payment now, $")
            ask("name", "Short name", hint="leave empty for \"Pay down <loan>\"")

    def build_option(self):
        """Turn the answers into an option. Returns None (and explains) if something's wrong."""
        kind = KIND_CHOICES[self.kind.get()]
        answers, problems = self.answers, []
        name = answers["name"].get().strip()
        if kind == "investment":
            values = {"upfront": read_number(answers["upfront"], "Upfront cost", problems),
                      "monthly_in": read_number(answers["monthly_in"], "Extra money in",
                                                problems, default=0.0),
                      "monthly_cost": read_number(answers["monthly_cost"], "Extra cost",
                                                  problems, default=0.0),
                      "life": read_number(answers["life"], "Useful life", problems, whole=True),
                      "salvage": read_number(answers["salvage"], "Salvage value", problems,
                                             default=0.0)}
            loan = None
            if self.use_loan.get():
                loan = {"annual_rate_pct": read_number(answers["loan_rate"], "Loan interest rate",
                                                       problems),
                        "months": read_number(answers["loan_months"], "Loan term", problems,
                                              whole=True)}
            if problems:
                self.page.app.show_error("Please check your answers", "\n".join(problems))
                return None
            return decisions.investment_option(name, values["upfront"], values["monthly_in"],
                                               values["monthly_cost"], values["life"],
                                               values["salvage"], loan)
        if kind == "hire":
            values = {"salary": read_number(answers["salary"], "Monthly salary", problems),
                      "burden": read_number(answers["burden"], "Burden rate", problems),
                      "benefit": read_number(answers["benefit"], "Revenue or savings", problems,
                                             default=0.0),
                      "months": read_number(answers["months"], "Months to look at", problems,
                                            whole=True),
                      "start": read_number(answers["start"], "Start month", problems, whole=True),
                      "hiring_cost": read_number(answers["hiring_cost"], "Hiring cost",
                                                 problems, default=0.0)}
            if problems:
                self.page.app.show_error("Please check your answers", "\n".join(problems))
                return None
            return decisions.hire_option(name, values["salary"], values["burden"],
                                         values["benefit"], values["start"], values["months"],
                                         values["hiring_cost"])
        loan = self.loans[[describe_loan(loan) for loan in self.loans].index(
            self.loan_choice.get())]
        extra = read_number(answers["extra"], "Extra payment", problems)
        if problems:
            self.page.app.show_error("Please check your answers", "\n".join(problems))
            return None
        if not name:
            name = f"Pay down {loan['name'].split(' (')[0]}"[:40]   # leave out a bank in brackets
        return decisions.paydown_option(name, loan, extra)

    def add(self):
        """Add the option (problems are explained by the app's error message)."""
        option = self.build_option()           # a DecisionError shows "That couldn't be calculated"
        if option is None:
            return
        self.options.append(option)
        self.show_form()                       # empty boxes for the next option
        self.show_added()

    def remove(self, index):
        self.options.pop(index)
        self.show_added()

    def show_added(self):
        """The options added so far, each with a Remove button."""
        for child in self.added.winfo_children():
            child.destroy()
        for index, option in enumerate(self.options):
            line = tk.Frame(self.added, background=widgets.SURFACE)
            line.pack(fill="x", pady=1)
            tk.Label(line, text=f"{index + 1}. {option['name']} "
                                f"({decisions.KIND_LABELS[option['kind']]})", font=widgets.BOLD,
                     background=widgets.SURFACE, foreground=widgets.TEXT).pack(side="left")
            ttk.Button(line, text="Remove", command=lambda index=index: self.remove(index)).pack(
                side="left", padx=8)
        full = len(self.options) >= decisions.MAX_OPTIONS
        self.add_button.state(["disabled"] if full else ["!disabled"])
        self.compare_button.state(["!disabled"] if self.options else ["disabled"])
        count = len(self.options)
        self.compare_button.configure(text=f"Compare {count} option{'' if count == 1 else 's'}"
                                      if count else "Compare")

    def compare(self):
        """Compare the options and show the results with a Save button."""
        start, settings = self.page.start, self.page.data["settings"]
        self.result_list = decisions.compare_options(self.options, start, settings)
        self.assumptions = decisions.capital_assumptions(start, settings, self.options)
        for child in self.results.winfo_children():
            child.destroy()
        box = widgets.panel(self.results)
        box.pack(fill="x")
        show_capital_results(box, self.result_list, self.assumptions)
        ttk.Button(box, text="Save this comparison (for your reports)",
                   command=self.save).pack(anchor="w", pady=(12, 0))

    def save(self):
        record = decisions.capital_record(self.result_list, self.assumptions)
        decisions.save_decision(self.page.data["folder"], record)
        self.page.app.show_page("afford", tab="saved", message=f"Saved \"{record['title']}\". "
                                                               "It's in your reports too.")


# ---------------------------------------------------------------------------
# Ways to raise money (6B)
# ---------------------------------------------------------------------------

class RaiseMoney(tk.Frame):
    """Compare a bank loan, a line of credit, and equity for the same amount."""

    def __init__(self, parent, page):
        super().__init__(parent, background=widgets.SURFACE)
        self.page = page
        widgets.text(self, "Compare a bank loan, a line of credit, and selling part of the "
                           "company (equity) for the same amount. Leave out any you don't want.",
                     color=widgets.MUTED, pady=(0, 8))
        table = tk.Frame(self, background=widgets.SURFACE)
        table.pack(fill="x")
        self.answers = {key: tk.StringVar(value=default) for key, default in (
            ("amount", ""), ("loan_rate", ""), ("loan_months", "60"), ("credit_rate", ""),
            ("pre_money", ""))}
        form_row(table, 0, "Amount to raise, $", self.answers["amount"])
        self.include = {}
        row = 1
        for key, label, questions in (
                ("loan", "Include a bank loan", [("loan_rate", "Interest rate, % a year"),
                                                 ("loan_months", "Term, months")]),
                ("credit", "Include a line of credit", [("credit_rate",
                                                         "Interest rate, % a year")]),
                ("equity", "Include an equity raise", [("pre_money",
                                                        "Company's worth before (pre-money), $")])):
            self.include[key] = tk.BooleanVar(value=True)
            ttk.Checkbutton(table, style="Panel.TCheckbutton", variable=self.include[key],
                            text=label).grid(row=row, column=0, columnspan=3, sticky="w",
                                             pady=(8, 0))
            row += 1
            for answer_key, question in questions:
                form_row(table, row, "    " + question, self.answers[answer_key])
                row += 1
        ttk.Button(self, text="Compare", style="Primary.TButton", command=self.compare).pack(
            anchor="w", pady=(10, 0))
        self.results = tk.Frame(self, background=widgets.SURFACE)
        self.results.pack(fill="x", pady=(12, 0))

    def compare(self):
        """Compare the chosen ways to raise the money, with a Save button."""
        answers, problems = self.answers, []
        amount = read_number(answers["amount"], "Amount to raise", problems)
        loan_terms = credit_rate = pre_money = None
        if self.include["loan"].get():
            loan_terms = {"annual_rate_pct": read_number(answers["loan_rate"],
                                                         "Loan interest rate", problems),
                          "months": read_number(answers["loan_months"], "Loan term", problems,
                                                whole=True)}
        if self.include["credit"].get():
            credit_rate = read_number(answers["credit_rate"], "Line of credit interest rate",
                                      problems)
        if self.include["equity"].get():
            pre_money = read_number(answers["pre_money"], "Pre-money valuation", problems)
        if problems:
            self.page.app.show_error("Please check your answers", "\n".join(problems))
            return
        start, settings = self.page.start, self.page.data["settings"]
        self.amount = amount
        self.result_list = decisions.compare_funding(amount, start, settings, loan_terms,
                                                     credit_rate, pre_money)
        self.assumptions = decisions.funding_assumptions(start, settings)
        for child in self.results.winfo_children():
            child.destroy()
        box = widgets.panel(self.results)
        box.pack(fill="x")
        show_funding_results(box, amount, self.result_list, start, self.assumptions)
        ttk.Button(box, text="Save this comparison (for your reports)",
                   command=self.save).pack(anchor="w", pady=(12, 0))

    def save(self):
        record = decisions.funding_record(self.amount, self.result_list, self.assumptions)
        decisions.save_decision(self.page.data["folder"], record)
        self.page.app.show_page("afford", tab="saved", message=f"Saved \"{record['title']}\". "
                                                               "It's in your reports too.")

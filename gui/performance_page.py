"""
The "How am I doing?" page (Feature 3: budget & performance).

  - Choose a month (it opens on the latest complete month).
  - A short summary comes first: revenue vs last month, net cash income,
    margins vs your targets, and the budget status.
  - The details are in tabs: Profit & loss, Budget vs actual (with the
    budget editor), Trend, and Industry KPIs.
  - Charts are drawn only when their tab is opened, so the page appears quickly.

Every number comes from cashpilot/statements.py (the same code the terminal
version and the reports use); this page only lays it out.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import categorizer, forecast, insights, statements
from cashpilot import ui_helpers as ui
from gui import widgets

TREND_MONTHS = 12             # months on the Trend tab
CHANGES_LISTED = 3            # budget changes described one by one in the activity history
TABS = [("pl", "Profit & loss"), ("budget", "Budget vs actual"), ("trend", "Trend"),
        ("kpis", "Industry KPIs")]


# ---------------------------------------------------------------------------
# Small helpers (plain functions, so they're easy to test)
# ---------------------------------------------------------------------------

def signed_money(amount):
    """Money with a + for increases: 1234 -> "+$1,234", -50 -> "-$50"."""
    text = ui.format_money(amount)
    return "+" + text if round(amount) > 0 else text


def signed_pct(value):
    """A percentage change with its sign: 12.34 -> "+12.3%". None -> ""."""
    return "" if value is None else f"{value:+.1f}%"


def amount_text(amount):
    """A budget amount for a typing box: 1500 -> "1,500", 1500.5 -> "1,500.50"."""
    if amount == int(amount):
        return f"{amount:,.0f}"
    return f"{amount:,.2f}"


def month_note(month, complete):
    """Say whether the data covers the whole month."""
    if complete and month == complete[-1]:
        return "the latest complete month"
    if month in complete:
        return "a complete month"
    return "a partial month: your data doesn't cover all of it"


def revenue_change_text(transactions, types, month, pl):
    """This month's revenue and its change vs last month, e.g. "$41,138 (-29.9% vs Oct 2026)"."""
    text = ui.format_money(pl["revenue"])
    previous = statements.previous_month(month)
    before = statements.monthly_pl(transactions, types, previous)
    if before["transaction_count"]:
        _difference, pct = statements.change(pl["revenue"], before["revenue"])
        if pct is not None:
            text += f" ({signed_pct(pct)} vs {statements.month_label(previous)})"
    return text


def margin_lines(pl, profile):
    """Each margin vs its target, as (level, text)."""
    lines = []
    for row in statements.targets_check(pl, profile):
        if row["met"] is None:
            lines.append(("none", f"{row['label']}: N/A, because there was no revenue."))
        elif row["met"]:
            lines.append(("good", f"{row['label']} {ui.format_pct(row['actual_pct'])} meets "
                                  f"your {row['target_pct']:g}% target."))
        else:
            lines.append(("warning", f"{row['label']} {ui.format_pct(row['actual_pct'])} is "
                                     f"below your {row['target_pct']:g}% target."))
    return lines


def budget_line(budget_rows):
    """The budget status in one line, as (level, text). `budget_rows` is None with no budget."""
    if budget_rows is None:
        return "none", "No budget yet. You can set one on the Budget vs actual tab."
    over = [row for row in budget_rows if row["status"] == statements.OVER_BUDGET]
    under = [row for row in budget_rows if row["status"] == statements.UNDER_TARGET]
    if not over and not under:
        return "good", "Every budgeted category is on track."
    parts = []
    if over:
        parts.append(insights.plural(len(over), "category", "categories") + " over budget")
    if under:
        parts.append("revenue below its budget")
    return "warning", " and ".join(parts).capitalize() + "."


def pl_rows(pl, before):
    """
    The monthly P&L (spec section 6.2) as table rows: this month, and if
    `before` (last month's P&L) is given, last month, the change, and the %.
    """
    rows = []

    def money_row(label, amounts, style):
        now, previous = amounts                 # this month, last month
        cells = [label, ui.format_money(now)]
        if before is not None:
            difference, pct = statements.change(now, previous)
            cells += [ui.format_money(previous), signed_money(difference), signed_pct(pct) or "-"]
        rows.append((cells, style))

    def total(label, key, style="bold"):
        money_row(label, (pl[key], before[key] if before else 0.0), style)

    def section(title, total_key, lines_key):
        total(title, total_key)
        now_lines = pl[lines_key]
        before_lines = before[lines_key] if before else {}
        for name in sorted(set(now_lines) | set(before_lines),
                           key=lambda name: (-now_lines.get(name, 0.0), name)):
            money_row(name, (now_lines.get(name, 0.0), before_lines.get(name, 0.0)), "indent")

    def margin_row(label, key):
        now = pl[key]
        cells = [label, ui.format_pct(now)]
        if before is not None:
            previous = before[key]
            change = (f"{now - previous:+.1f} pts" if now is not None and previous is not None
                      else "")
            cells += [ui.format_pct(previous), change, ""]
        rows.append((cells, "muted"))

    section("Revenue", "revenue", "revenue_lines")
    section("Cost of goods sold", "cogs", "cogs_lines")
    total("Gross profit", "gross_profit")
    margin_row("Gross margin", "gross_margin_pct")
    section("Operating expenses", "operating_expenses", "operating_expense_lines")
    total("Operating income", "operating_income")
    total("Loan payments (debt service)", "debt_service", style=None)
    total("Net cash income", "net_cash_income")
    margin_row("Net margin", "net_margin_pct")
    return rows


def memo_rows(pl, before):
    """Cash that moved but isn't part of operating profit."""
    rows = []
    for label, key in (("Equipment purchases", "capex"), ("Owner draws", "owner_draws"),
                       ("Investment & loan money in", "financing_in")):
        cells = [label, ui.format_money(pl[key])]
        if before is not None:
            cells += [ui.format_money(before[key]), "", ""]
        rows.append((cells, None))
    return rows


def budget_table_rows(budget_rows):
    """Budget vs actual as table rows, revenue first, then costs."""
    rows = []
    section = None
    for row in budget_rows:
        row_section = "Revenue" if row["type"] == "revenue" else "Costs"
        if row_section != section:
            section = row_section
            rows.append(([section, "", "", "", ""], "bold"))
        if row["variance"] is None:
            difference = "-"
        else:
            difference = signed_money(row["variance"])
            if row["variance_pct"] is not None:
                difference += f" ({signed_pct(row['variance_pct'])})"
        budget_text = "-" if row["budget"] is None else ui.format_money(row["budget"])
        rows.append(([row["category"], budget_text, ui.format_money(row["actual"]), difference,
                      row["status"]], "indent"))
    return rows


def budget_changes_text(old, new):
    """What changed in the budget, for the activity history."""
    def shown(amount):
        return "no budget" if amount is None else ui.format_money(amount, cents=True)

    changes = []
    for category in list(old) + [name for name in new if name not in old]:
        before, after = old.get(category), new.get(category)
        if before != after:
            changes.append(f"{category}: {shown(before)} -> {shown(after)}")
    text = "Budget edited: " + "; ".join(changes[:CHANGES_LISTED])
    if len(changes) > CHANGES_LISTED:
        text += f"; and {len(changes) - CHANGES_LISTED} more"
    return text


def kpi_value_text(kpi):
    """A KPI's value for display: $, %, or months (N/A if it can't be calculated)."""
    if kpi["value"] is None:
        return "N/A"
    if kpi["unit"] == "$":
        return ui.format_money(kpi["value"])
    if kpi["unit"] == "months":
        return f"{kpi['value']:.1f} months"
    return ui.format_pct(kpi["value"])


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------

class PerformancePage(tk.Frame):
    """How am I doing? One month's results, with the details in tabs."""

    def __init__(self, parent, app, data, month=None, tab=None, message=None, editing=False):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.pending_chart = None      # a chart waiting to be drawn (see destroy)
        self.data = data
        self.transactions = data["transactions"]
        self.types = data["types"]
        self.editing = editing
        self.charts = {}               # tab key -> (frame for the chart, function that makes it)
        self.drawn = set()             # tabs whose chart has been drawn
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        title = tk.Frame(content, background=widgets.BACKGROUND)
        title.pack(fill="x")
        tk.Label(title, text="How am I doing?", font=widgets.TITLE, background=widgets.BACKGROUND,
                 foreground=widgets.TEXT).pack(side="left")
        widgets.help_button(title, ["cash_basis", "gross_margin", "net_cash_income", "net_margin"],
                            app.show_info).pack(side="left", padx=12)
        if not self.transactions:
            widgets.text(content, "No transactions yet. Import a bank file first.",
                         font=widgets.BOLD, pady=(12, 8))
            ttk.Button(content, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
            return

        self.complete = statements.complete_months(self.transactions)
        dates = [transaction["date"] for transaction in self.transactions]
        self.months = statements.month_range(statements.month_of(min(dates)),
                                             statements.month_of(max(dates)))
        if month in self.months:
            self.month = month
        else:
            self.month = self.complete[-1] if self.complete else self.months[-1]
        self.add_month_picker(content)
        if message:
            widgets.level_line(content, "good", message, font=widgets.BOLD, pady=(0, 8))
        self.add_summary(content)

        self.notebook = ttk.Notebook(content)
        self.notebook.pack(fill="x", pady=(14, 0))
        builders = {"pl": self.build_pl_tab, "budget": self.build_budget_tab,
                    "trend": self.build_trend_tab, "kpis": self.build_kpi_tab}
        for key, label in TABS:
            frame = tk.Frame(self.notebook, background=widgets.SURFACE, padx=16, pady=14)
            self.notebook.add(frame, text=label)
            builders[key](frame)
        if tab in dict(TABS):
            self.notebook.select([key for key, _label in TABS].index(tab))
        self.notebook.bind("<<NotebookTabChanged>>", lambda event: self.draw_chart())
        self.pending_chart = self.after_idle(self.draw_first_chart)   # once it's on screen

    # --- Month, summary, and charts ----------------------------------------------

    def add_month_picker(self, parent):
        line = tk.Frame(parent, background=widgets.BACKGROUND)
        line.pack(fill="x", pady=(6, 10))
        tk.Label(line, text="Month:", font=widgets.BOLD, background=widgets.BACKGROUND,
                 foreground=widgets.TEXT).pack(side="left")
        self.month_choice = tk.StringVar(value=statements.month_label(self.month))
        ttk.Combobox(line, textvariable=self.month_choice, state="readonly", font=widgets.BODY,
                     width=10, values=[statements.month_label(m)
                                       for m in reversed(self.months)]).pack(side="left", padx=8)
        tk.Label(line, text=f"({month_note(self.month, self.complete)})", font=widgets.SMALL,
                 background=widgets.BACKGROUND, foreground=widgets.MUTED).pack(side="left")
        self.month_choice.trace_add("write", lambda *_args: self.change_month())

    def change_month(self):
        """Show the page again for the month chosen in the drop-down."""
        labels = [statements.month_label(month) for month in self.months]
        chosen = self.month_choice.get()
        if chosen in labels:
            self.app.show_page("performance", month=self.months[labels.index(chosen)],
                               tab=self.current_tab())

    def current_tab(self):
        """The key of the tab that's showing, e.g. "budget"."""
        return TABS[self.notebook.index("current")][0]

    def destroy(self):
        """Close the page, first cancelling a chart that's waiting to be drawn."""
        if self.pending_chart is not None:
            self.after_cancel(self.pending_chart)
        super().destroy()

    def draw_first_chart(self):
        """The scheduled first drawing (see __init__): no longer waiting, so draw it now."""
        self.pending_chart = None
        self.draw_chart()

    def draw_chart(self):
        """Draw the showing tab's chart the first time the tab is opened."""
        if not self.winfo_exists():
            return                          # the page was closed before this ran
        key = self.current_tab()
        if key in self.drawn or key not in self.charts:
            return
        self.drawn.add(key)
        holder, make = self.charts[key]
        from cashpilot import charts        # loaded only when needed (it takes about a second)
        widgets.chart_image(holder, make(charts), self.app.chart_width()).pack(anchor="w",
                                                                                pady=(12, 0))

    def add_summary(self, parent):
        """The short version: the few numbers that matter most for the month."""
        box = widgets.panel(parent)
        box.pack(fill="x")
        label = statements.month_label(self.month)
        pl = statements.monthly_pl(self.transactions, self.types, self.month)
        widgets.text(box, f"{label} in short", font=widgets.HEADING, pady=(0, 6))
        if pl["transaction_count"] == 0:
            widgets.text(box, f"No transactions in {label}.")
            return
        widgets.text(box, "Revenue: " + revenue_change_text(self.transactions, self.types,
                                                             self.month, pl))
        net_margin = ui.format_pct(pl["net_margin_pct"])
        widgets.text(box, f"Net cash income: {ui.format_money(pl['net_cash_income'])} "
                          f"(net margin {net_margin})", pady=(0, 6))
        for level, text in margin_lines(pl, self.data["profile"]):
            widgets.level_line(box, level, text, pady=2)
        level, text = budget_line(self.budget_rows())
        widgets.level_line(box, level, text, pady=2)
        if pl["uncategorized_in"] or pl["uncategorized_out"]:
            note = tk.Frame(box, background=widgets.SURFACE)
            note.pack(fill="x", pady=(8, 0))
            widgets.WrapLabel(note, text="Uncategorized transactions aren't counted above until "
                                         "you sort them.", color=widgets.MUTED).pack(
                side="left", fill="x", expand=True)
            ttk.Button(note, text="Sort them",
                       command=lambda: self.app.go_to("transactions")).pack(side="left")

    def budget_rows(self):
        """Budget vs actual for the month, or None if there's no budget yet."""
        if not self.data["budget"]:
            return None
        return statements.budget_vs_actual(self.transactions, self.types, self.data["budget"],
                                           self.month, self.data["settings"])

    # --- Tab: Profit & loss --------------------------------------------------------

    def build_pl_tab(self, tab):
        label = statements.month_label(self.month)
        pl = statements.monthly_pl(self.transactions, self.types, self.month)
        if pl["transaction_count"] == 0:
            widgets.text(tab, f"No transactions in {label}, so there's nothing to show.")
            return
        previous = statements.previous_month(self.month)
        before = statements.monthly_pl(self.transactions, self.types, previous)
        if before["transaction_count"] == 0:
            before = None                   # no data for last month: show this month only
        if self.month not in self.complete:
            widgets.level_line(tab, "warning", f"Your data doesn't cover all of {label}, so "
                                               "this month is incomplete.", pady=(0, 8))
        headings = ["", label]
        if before is not None:
            headings += [statements.month_label(previous), "Change", "%"]
        widgets.grid_table(tab, headings, pl_rows(pl, before)).pack(fill="x")
        widgets.text(tab, "Memo: cash that moved but isn't part of operating profit",
                     font=widgets.BOLD, pady=(14, 4))
        widgets.grid_table(tab, headings, memo_rows(pl, before)).pack(fill="x")
        if pl["uncategorized_in"] or pl["uncategorized_out"]:
            money = []
            if pl["uncategorized_in"]:
                money.append(f"in {ui.format_money(pl['uncategorized_in'])}")
            if pl["uncategorized_out"]:
                money.append(f"out {ui.format_money(pl['uncategorized_out'])}")
            widgets.text(tab, f"Uncategorized, not in the P&L yet: money {', '.join(money)}.",
                         color=widgets.MUTED, pady=(8, 0))
        widgets.text(tab, "Cash basis: money is counted when it went in or out of the bank. "
                          "Transfers between your own accounts are left out.",
                     font=widgets.SMALL, color=widgets.MUTED, pady=(8, 0))
        holder = tk.Frame(tab, background=widgets.SURFACE)
        holder.pack(fill="x")
        self.charts["pl"] = (holder, lambda charts: charts.expense_breakdown_chart(pl))

    # --- Tab: Budget vs actual (and the budget editor) -------------------------------

    def build_budget_tab(self, tab):
        if self.editing:
            self.build_budget_editor(tab)
            return
        rows = self.budget_rows()
        if rows is None:
            widgets.text(tab, "No budget yet.", font=widgets.BOLD)
            widgets.text(tab, "A budget is what you plan to earn and spend each month. CashPilot "
                              "can fill one in from your recent months for you to check.",
                         pady=(2, 10))
            ttk.Button(tab, text="Set up my budget", style="Primary.TButton",
                       command=lambda: self.open_editor()).pack(anchor="w")
            return
        settings = self.data["settings"]
        level, text = budget_line(rows)
        widgets.level_line(tab, level, text, font=widgets.BOLD)
        widgets.text(tab, f"Costs are over budget when more than "
                          f"{ui.format_value(settings['budget_overrun_pct'])}% over. Revenue is "
                          f"below budget when more than "
                          f"{ui.format_value(settings['revenue_shortfall_pct'])}% under.",
                     font=widgets.SMALL, color=widgets.MUTED, pady=(4, 10))
        widgets.grid_table(tab, ["Category", "Budget", "Actual", "Difference", "Status"],
                           budget_table_rows(rows)).pack(fill="x")
        buttons = tk.Frame(tab, background=widgets.SURFACE)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Edit budget", command=self.open_editor).pack(side="left")
        widgets.help_button(buttons, ["budget", "variance"], self.app.show_info).pack(
            side="left", padx=8)
        holder = tk.Frame(tab, background=widgets.SURFACE)
        holder.pack(fill="x")
        self.charts["budget"] = (holder,
                                 lambda charts: charts.budget_vs_actual_chart(rows, self.month))

    def open_editor(self):
        self.app.show_page("performance", month=self.month, tab="budget", editing=True)

    def recent_months(self):
        """The last 3 complete months, used for suggestions and averages."""
        return self.complete[-statements.BUDGET_SUGGESTION_MONTHS:]

    def build_budget_editor(self, tab):
        """A typing box for every category's monthly budget, with suggestions and % changes."""
        types = self.types
        names = [name for name, type_name in types.items() if type_name in statements.BUDGET_TYPES]
        names.sort(key=lambda name: types[name] != "revenue")     # revenue first, then costs
        recent = self.recent_months()
        totals = statements.category_totals(self.transactions, recent) if recent else {}

        widgets.text(tab, "Edit your monthly budget", font=widgets.HEADING)
        widgets.text(tab, "Type what you plan to earn or spend in a typical month. Leave a box "
                          "empty (or 0) for no budget.", color=widgets.MUTED, pady=(2, 8))
        fill_button = ttk.Button(tab, text="Fill in suggestions from your recent months",
                                 command=self.fill_suggestions)
        fill_button.pack(anchor="w")
        if not recent:
            fill_button.state(["disabled"])
        tools = tk.Frame(tab, background=widgets.SURFACE)
        tools.pack(fill="x", pady=(8, 0))
        tk.Label(tools, text="Change all by %:  revenue", font=widgets.BODY,
                 background=widgets.SURFACE, foreground=widgets.TEXT).pack(side="left",
                                                                           padx=(0, 4))
        self.revenue_pct = tk.StringVar(value="0")
        ttk.Entry(tools, textvariable=self.revenue_pct, width=5, font=widgets.BODY).pack(
            side="left")
        tk.Label(tools, text="spending", font=widgets.BODY, background=widgets.SURFACE,
                 foreground=widgets.TEXT).pack(side="left", padx=(8, 4))
        self.spending_pct = tk.StringVar(value="0")
        ttk.Entry(tools, textvariable=self.spending_pct, width=5, font=widgets.BODY).pack(
            side="left")
        ttk.Button(tools, text="Apply", command=self.apply_pct).pack(side="left", padx=6)
        self.editor_note = widgets.text(tab, "", font=widgets.SMALL, color=widgets.MUTED,
                                        pady=(6, 6))

        table = tk.Frame(tab, background=widgets.SURFACE)
        table.pack(fill="x")
        table.columnconfigure(0, weight=1)
        average_heading = "Recent average" if recent else ""
        for column, heading in enumerate(["Category", "Counts as", average_heading,
                                          "Monthly budget, $"]):
            tk.Label(table, text=heading, font=widgets.SMALL_BOLD, foreground=widgets.MUTED,
                     background=widgets.SURFACE, anchor="w" if column < 2 else "e").grid(
                row=0, column=column, sticky="ew", padx=(0 if column == 0 else 12, 0))
        self.budget_boxes = {}
        budget = self.data["budget"]
        for row, name in enumerate(names, start=1):
            type_name = types[name]
            tk.Label(table, text=name, font=widgets.BODY, background=widgets.SURFACE,
                     foreground=widgets.TEXT, anchor="w").grid(row=row, column=0, sticky="ew")
            tk.Label(table, text=categorizer.TYPE_LABELS[type_name], font=widgets.SMALL,
                     background=widgets.SURFACE, foreground=widgets.MUTED, anchor="w").grid(
                row=row, column=1, sticky="ew", padx=(12, 0))
            if recent:
                average = totals.get(name, 0.0) / len(recent)
                if type_name != "revenue":
                    average = -average
                tk.Label(table, text=ui.format_money(average), font=widgets.BODY,
                         background=widgets.SURFACE, foreground=widgets.MUTED, anchor="e").grid(
                    row=row, column=2, sticky="ew", padx=(12, 0))
            box = tk.StringVar(value=amount_text(budget[name]) if name in budget else "")
            ttk.Entry(table, textvariable=box, width=10, font=widgets.BODY,
                      justify="right").grid(row=row, column=3, sticky="e", padx=(12, 0), pady=1)
            self.budget_boxes[name] = box
        if not budget and recent:
            self.fill_suggestions()         # no budget yet: start from the suggestions

        buttons = tk.Frame(tab, background=widgets.SURFACE)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Save budget", style="Primary.TButton",
                   command=self.save_budget).pack(side="left")
        ttk.Button(buttons, text="Cancel", command=lambda: self.app.show_page(
            "performance", month=self.month, tab="budget")).pack(side="left", padx=8)

    def fill_suggestions(self):
        """Fill every box with the average of the last 3 complete months (capex left empty)."""
        recent = self.recent_months()
        suggested = statements.suggest_budget(self.transactions, self.types, recent)
        for name, box in self.budget_boxes.items():
            box.set(amount_text(suggested[name]) if name in suggested else "")
        self.editor_note.configure(
            text=f"Filled in from the average of {statements.month_label(recent[0])} to "
                 f"{statements.month_label(recent[-1])}. Check them, then save.")

    def read_boxes(self):
        """The budget typed in the boxes. Returns (budget, problems)."""
        budget, problems = {}, []
        for name, box in self.budget_boxes.items():
            text = box.get().strip()
            if not text:
                continue
            amount = ui.parse_number(text)
            if amount is None:
                problems.append(f"{name}: \"{text}\" isn't a number.")
            elif amount < 0:
                problems.append(f"{name}: a budget can't be below $0.")
            elif amount > 0:
                budget[name] = round(amount, 2)
        return budget, problems

    def apply_pct(self):
        """Raise or lower every box by the two percentages."""
        budget, problems = self.read_boxes()
        percentages = []
        for label, box in (("Revenue %", self.revenue_pct), ("Spending %", self.spending_pct)):
            value = ui.parse_number(box.get()) if box.get().strip() else 0.0
            if value is None or not -100 <= value <= 1000:
                problems.append(f"{label} must be a number from -100 to 1000.")
            percentages.append(value)
        if problems:
            self.app.show_error("Please check the budget", "\n".join(problems))
            return
        adjusted = statements.adjust_budget(budget, self.types, *percentages)
        for name, box in self.budget_boxes.items():
            box.set(amount_text(adjusted[name]) if name in adjusted else "")
        self.editor_note.configure(text=f"Changed revenue by {percentages[0]:+g}% and spending "
                                        f"by {percentages[1]:+g}%. Check them, then save.")

    def save_budget(self):
        """Save the typed budget (and record what changed in the activity history)."""
        budget, problems = self.read_boxes()
        if problems:
            self.app.show_error("Please check the budget", "\n".join(problems))
            return
        old = self.data["budget"]
        if budget == {name: round(amount, 2) for name, amount in old.items()}:
            message = "No changes to save: your budget is the same."
        else:
            statements.save_budget(self.data["folder"], budget, self.types,
                                   budget_changes_text(old, budget))
            message = "Budget saved."
        self.app.show_page("performance", month=self.month, tab="budget", message=message)

    # --- Tab: Trend ---------------------------------------------------------------------

    def build_trend_tab(self, tab):
        months = [month for month in self.complete if month <= self.month][-TREND_MONTHS:]
        if not months:
            widgets.text(tab, f"There are no complete months up to "
                              f"{statements.month_label(self.month)} yet.")
            return
        rows = statements.trend(self.transactions, self.types, months)
        positive = len([row for row in rows if row["net_cash_income"] > 0])
        highest = max(rows, key=lambda row: row["revenue"])
        lowest = min(rows, key=lambda row: row["revenue"])
        widgets.text(tab, f"{statements.month_label(months[0])} to "
                          f"{statements.month_label(months[-1])}: net cash income was positive "
                          f"in {positive} of {len(rows)} months. Highest revenue: "
                          f"{statements.month_label(highest['month'])} "
                          f"({ui.format_money(highest['revenue'])}). Lowest: "
                          f"{statements.month_label(lowest['month'])} "
                          f"({ui.format_money(lowest['revenue'])}).", pady=(0, 10))
        table_rows = [([statements.month_label(row["month"]), ui.format_money(row["revenue"]),
                        ui.format_money(row["expenses"]),
                        ui.format_money(row["net_cash_income"])], None) for row in rows]
        count = len(rows)
        table_rows.append((["Average",
                            ui.format_money(sum(row["revenue"] for row in rows) / count),
                            ui.format_money(sum(row["expenses"] for row in rows) / count),
                            ui.format_money(sum(row["net_cash_income"] for row in rows) / count)],
                           "bold"))
        widgets.grid_table(tab, ["Month", "Revenue", "Expenses", "Net cash income"],
                           table_rows).pack(fill="x")
        widgets.text(tab, "Expenses = cost of goods sold + operating expenses + loan payments. "
                          "Equipment purchases and owner draws aren't included.",
                     font=widgets.SMALL, color=widgets.MUTED, pady=(8, 0))
        holder = tk.Frame(tab, background=widgets.SURFACE)
        holder.pack(fill="x")
        self.charts["trend"] = (holder, lambda charts: charts.revenue_vs_expenses_chart(rows))

    # --- Tab: Industry KPIs ---------------------------------------------------------------

    def build_kpi_tab(self, tab):
        label = statements.month_label(self.month)
        pl = statements.monthly_pl(self.transactions, self.types, self.month)
        if pl["transaction_count"] == 0:
            widgets.text(tab, f"No transactions in {label}, so there's nothing to show.")
            return
        widgets.text(tab, "Margins vs your targets", font=widgets.BOLD, pady=(0, 4))
        for level, text in margin_lines(pl, self.data["profile"]):
            widgets.level_line(tab, level, text, pady=2)
        widgets.text(tab, f"Industry KPIs ({self.data['template']['name']})", font=widgets.BOLD,
                     pady=(14, 4))
        position = forecast.cash_position(self.data["profile"], self.transactions, self.types,
                                          self.data["settings"], self.month)
        for kpi in statements.kpis(self.transactions, self.types, self.data["template"],
                                   self.month, self.data["settings"], position):
            widgets.text(tab, f"{kpi['label']}: {kpi_value_text(kpi)}", font=widgets.BOLD,
                         pady=(8, 0))
            widgets.text(tab, kpi["description"], color=widgets.MUTED)
            if kpi["note"]:
                widgets.text(tab, f"({kpi['note']})", font=widgets.SMALL, color=widgets.MUTED)

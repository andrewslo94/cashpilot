"""
The "What if...?" page (Feature 7: the stress test).

  - The current pace first: cash, average month, runway, and the cushion.
  - Preset scenarios: one button each (Revenue -10%, -20%, -30%, Largest
    customer leaves, Rent +10%, Payroll +15%, a one-time emergency expense,
    Interest rates +2 points).
  - Build your own: change revenue by a %, up to three cost categories by a
    %, add a one-time cost and a new monthly cost.
  - Each result shows what changes, the current pace next to the scenario
    (net cash income, net cash flow, runway, cushion, running out, debt
    coverage, cash at the end), a plain-English summary with its level, any
    notes, the assumptions, and a Save button. Nothing in your data changes.
  - Saved scenarios (they also appear in the reports).

The math is in cashpilot/scenarios.py (the same code the terminal version
and the reports use); this page only reads the choices and shows results.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import decisions, forecast, scenarios, statements
from cashpilot import ui_helpers as ui
from cashpilot.storage import StorageError
from gui import widgets
from gui.decision_lab import format_dscr, format_runway, read_number
from gui.performance_page import signed_money

TABS = [("presets", "Preset scenarios"), ("custom", "Build your own"),
        ("saved", "Saved scenarios")]
COST_ROWS = 3                      # cost categories that can be changed in a custom scenario
NO_CATEGORY = "(choose a category)"

# "Build your own": (key, question, example). The examples show which way the
# signs go, so a drop isn't typed as a rise by mistake.
CUSTOM_QUESTIONS = [("name", "Short name", "e.g. Slow winter"),
                    ("revenue_pct", "Change in revenue, %", "-10 = 10% less; 5 = 5% more"),
                    ("one_time", "One-time cost paid now, $", "e.g. 8000 for a repair"),
                    ("monthly", "New cost every month, $", "e.g. 1200 for a lease")]
CATEGORY_HINT = "Choose a category and type the change: 15 means 15% more, -10 means 10% less."
HELP_TERMS = ["stress_test", "net_cash_flow", "runway", "cash_cushion", "dscr"]


def scenario_level(metrics, settings):
    """
    How serious a scenario's result is: running out of cash is critical;
    otherwise the more serious of the runway and cushion levels ("good" if
    neither). The same rule as the terminal version's scenario_level.
    """
    if metrics["zero_cash"] is not None:
        return "critical"
    levels = [forecast.runway_level(metrics, settings),
              forecast.cushion_level({"cushion_breach": metrics["cushion_breach"]})]
    for level in ("critical", "warning"):
        if level in levels:
            return level
    return "good"


def month_or_not(found, months):
    """A month for the table, or "not in 12 months"."""
    if found is None:
        return f"not in {months} months"
    return statements.month_label(found["month"])


def comparison_rows(result):
    """Current pace vs the scenario, as table rows."""
    before, after = result["baseline"], result["scenario"]
    months = len(after["endings"])
    labels = ["Net cash income a month", "Net cash flow a month", "Runway",
              f"Below the cushion ({ui.format_money(after['cushion'])})", "Cash runs out",
              "Debt coverage (DSCR)", "Cash at the end of the forecast"]
    columns = []
    for metrics in (before, after):
        columns.append([signed_money(metrics["net_cash_income"]),
                        signed_money(metrics["net_cash_flow"]),
                        format_runway(metrics["runway_months"]),
                        month_or_not(metrics["cushion_breach"], months),
                        month_or_not(metrics["zero_cash"], months),
                        format_dscr(metrics["dscr"], "no debt"),
                        ui.format_money(metrics["ending_cash"])])
    return [([label, columns[0][number], columns[1][number]], None)
            for number, label in enumerate(labels)]


def show_result(parent, result, assumptions, settings):
    """One scenario's result: what changes, the comparison, the summary, notes, assumptions."""
    widgets.text(parent, result["name"], font=widgets.HEADING)
    widgets.text(parent, "What changes", font=widgets.BOLD, pady=(8, 2))
    for line in result["changes"] or ["Nothing in your current numbers."]:
        widgets.text(parent, "- " + line)
    widgets.grid_table(parent, ["", "Current pace", "Scenario"],
                       comparison_rows(result)).pack(fill="x", pady=(10, 0))
    widgets.level_line(parent, scenario_level(result["scenario"], settings), result["summary"],
                       font=widgets.BOLD, pady=(12, 0))
    for note in result["notes"]:
        widgets.text(parent, note, color=widgets.MUTED, pady=(8, 0))
    widgets.text(parent, "Assumptions", font=widgets.BOLD, pady=(12, 2))
    for line in assumptions:
        widgets.text(parent, "- " + line, font=widgets.SMALL, color=widgets.MUTED, pady=1)


class WhatIfPage(tk.Frame):
    """What if...? Presets, your own scenario, and saved scenarios."""

    def __init__(self, parent, app, data, tab=None, message=None):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.data = data
        self.base = scenarios.baseline(data["profile"], data["transactions"], data["types"],
                                       data["settings"])
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        title = tk.Frame(content, background=widgets.BACKGROUND)
        title.pack(fill="x")
        tk.Label(title, text="What if...?", font=widgets.TITLE, background=widgets.BACKGROUND,
                 foreground=widgets.TEXT).pack(side="left")
        widgets.help_button(title, HELP_TERMS, app.show_info).pack(side="left", padx=12)
        widgets.text(content, "See how a shock would change your cash, runway, and debt "
                              "coverage. Nothing in your data is changed.", color=widgets.MUTED,
                     pady=(4, 8))
        if message:
            widgets.level_line(content, "good", message, font=widgets.BOLD, pady=(0, 8))
        if self.base is None:
            widgets.text(content, "CashPilot needs at least one complete month of transactions "
                                  "before it can run scenarios.", font=widgets.BOLD, pady=(4, 8))
            ttk.Button(content, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
        else:
            base = self.base
            widgets.text(content, f"Current pace: cash {ui.format_money(base['cash'])}; net cash "
                                  f"flow {signed_money(base['net_cash_flow'])} a month; runway "
                                  f"{format_runway(base['forecast']['runway_months'])}; safety "
                                  f"cushion {ui.format_money(base['cushion'])}.", pady=(0, 8))

        self.notebook = ttk.Notebook(content)
        self.notebook.pack(fill="x")
        shown = [key for key, _label in TABS if self.base is not None or key == "saved"]
        for key, label in TABS:
            if key not in shown:
                continue                     # without data, only saved scenarios can be shown
            frame = tk.Frame(self.notebook, background=widgets.SURFACE, padx=16, pady=14)
            self.notebook.add(frame, text=label)
            if key == "presets":
                self.build_presets(frame)
            elif key == "custom":
                self.build_custom(frame)
            else:
                self.build_saved(frame)
        if tab in shown:
            self.notebook.select(shown.index(tab))

    # --- Running and saving -------------------------------------------------------------

    def run(self, adjustments, holder):
        """Run a scenario and show its result (with a Save button) in `holder`."""
        proposed_loan = scenarios.latest_proposed_loan(
            decisions.load_decisions(self.data["folder"]))
        self.result = scenarios.run_scenario(self.base, adjustments, proposed_loan)
        self.assumptions = scenarios.scenario_assumptions(self.base, self.data["settings"])
        for child in holder.winfo_children():
            child.destroy()
        box = widgets.panel(holder)
        box.pack(fill="x", pady=(12, 0))
        show_result(box, self.result, self.assumptions, self.data["settings"])
        ttk.Button(box, text="Save this scenario (for your reports)",
                   command=self.save).pack(anchor="w", pady=(12, 0))

    def save(self):
        scenarios.save_scenario(self.data["folder"],
                                scenarios.scenario_record(self.result, self.assumptions))
        self.app.show_page("what_if", tab="saved", message=f"Saved \"{self.result['name']}\". "
                                                           "It's in your reports too.")

    # --- Preset scenarios ---------------------------------------------------------------

    def build_presets(self, tab):
        widgets.text(tab, "Choose a scenario to see what it would do. For the emergency "
                          "expense, type its amount in the box first (e.g. 10000).",
                     color=widgets.MUTED, pady=(0, 8))
        grid = tk.Frame(tab, background=widgets.SURFACE)
        grid.pack(fill="x")
        self.emergency_amount = tk.StringVar()
        # One button per line: two columns didn't fit in the smallest window.
        for row, (key, label) in enumerate(scenarios.PRESETS.items()):
            cell = tk.Frame(grid, background=widgets.SURFACE)
            cell.grid(row=row, column=0, sticky="w", pady=3)
            ttk.Button(cell, text=label, width=28,
                       command=lambda key=key: self.run_preset(key)).pack(side="left")
            if key == "emergency":
                tk.Label(cell, text="$", font=widgets.BODY, background=widgets.SURFACE,
                         foreground=widgets.TEXT).pack(side="left", padx=(6, 2))
                ttk.Entry(cell, textvariable=self.emergency_amount, width=9,
                          font=widgets.BODY).pack(side="left")
        self.preset_result = tk.Frame(tab, background=widgets.SURFACE)
        self.preset_result.pack(fill="x")

    def run_preset(self, key):
        amount = None
        if key == "emergency":
            problems = []
            amount = read_number(self.emergency_amount, "Emergency expense", problems)
            if problems:
                self.app.show_error("Please check your answers",
                                    "Type the emergency expense's amount in the box next to its "
                                    "button.\n" + "\n".join(problems))
                return
        # A preset that can't run here (e.g. no customer names) explains why.
        self.run(scenarios.preset(key, self.base, amount), self.preset_result)

    # --- Build your own ----------------------------------------------------------------

    def build_custom(self, tab):
        widgets.text(tab, "Combine any of these changes. Leave a box at 0 to skip it.",
                     color=widgets.MUTED, pady=(0, 8))
        table = tk.Frame(tab, background=widgets.SURFACE)
        table.pack(fill="x")
        self.custom = {key: tk.StringVar(value=default) for key, default in (
            ("name", "My scenario"), ("revenue_pct", "0"), ("one_time", "0"),
            ("monthly", "0"))}
        for row, (key, label, hint) in enumerate(CUSTOM_QUESTIONS):
            tk.Label(table, text=label, font=widgets.BODY, background=widgets.SURFACE,
                     foreground=widgets.TEXT, anchor="w").grid(row=row, column=0, sticky="w",
                                                               pady=2)
            ttk.Entry(table, textvariable=self.custom[key], width=14, font=widgets.BODY).grid(
                row=row, column=1, sticky="w", padx=8, pady=2)
            tk.Label(table, text=hint, font=widgets.SMALL, background=widgets.SURFACE,
                     foreground=widgets.MUTED, anchor="w").grid(row=row, column=2, sticky="w")

        widgets.text(tab, "Change a cost category by a % (optional):", font=widgets.BOLD,
                     pady=(10, 0))
        widgets.text(tab, CATEGORY_HINT, font=widgets.SMALL, color=widgets.MUTED, pady=(0, 2))
        costs = [category for category, type_name in self.base["types"].items()
                 if type_name in scenarios.COST_TYPES]
        self.cost_labels = {f"{category} (about "
                            f"{ui.format_money(self.base['costs'].get(category, 0.0))} a month)":
                            category for category in costs}
        self.cost_rows = []
        for _number in range(COST_ROWS):
            line = tk.Frame(tab, background=widgets.SURFACE)
            line.pack(fill="x", pady=2)
            category = tk.StringVar(value=NO_CATEGORY)
            ttk.Combobox(line, textvariable=category, state="readonly", font=widgets.BODY,
                         width=36, values=[NO_CATEGORY] + list(self.cost_labels)).pack(
                side="left")
            pct = tk.StringVar()
            ttk.Entry(line, textvariable=pct, width=7, font=widgets.BODY).pack(side="left",
                                                                               padx=8)
            tk.Label(line, text="%", font=widgets.BODY, background=widgets.SURFACE,
                     foreground=widgets.TEXT).pack(side="left")
            self.cost_rows.append((category, pct))
        ttk.Button(tab, text="Run my scenario", style="Primary.TButton",
                   command=self.run_custom).pack(anchor="w", pady=(10, 0))
        self.custom_result = tk.Frame(tab, background=widgets.SURFACE)
        self.custom_result.pack(fill="x")

    def run_custom(self):
        answers, problems = self.custom, []
        revenue_pct = read_number(answers["revenue_pct"], "Change in revenue", problems,
                                  default=0.0)
        one_time = read_number(answers["one_time"], "One-time cost", problems, default=0.0)
        monthly = read_number(answers["monthly"], "New monthly cost", problems, default=0.0)
        category_pct = {}
        for category, pct in self.cost_rows:
            chosen = category.get() != NO_CATEGORY
            if not chosen and not pct.get().strip():
                continue
            if not chosen:
                problems.append(f"Choose the category for the {pct.get().strip()}% change.")
                continue
            name = self.cost_labels[category.get()]
            value = read_number(pct, f"Change in {name}", problems)
            if value is not None:
                category_pct[name] = value
        if problems:
            self.app.show_error("Please check your answers", "\n".join(problems))
            return
        # Ranges (e.g. -100% to +1,000%) are checked by scenarios.custom.
        adjustments = scenarios.custom(answers["name"].get(), self.base, revenue_pct,
                                       category_pct, one_time, monthly)
        self.run(adjustments, self.custom_result)

    # --- Saved scenarios -----------------------------------------------------------------

    def build_saved(self, tab):
        try:
            self.records = list(reversed(scenarios.load_scenarios(self.data["folder"])))
        except StorageError as error:
            widgets.level_line(tab, "warning", str(error), font=widgets.BOLD)
            return
        if not self.records:
            widgets.text(tab, "No saved scenarios yet. Save one to see it here and in your "
                              "reports.", color=widgets.MUTED)
            return
        widgets.text(tab, "Newest first. Choose one to see it.", color=widgets.MUTED,
                     pady=(0, 6))
        self.saved_list = tk.Listbox(tab, height=min(len(self.records), 6), font=widgets.BODY,
                                     activestyle="none", exportselection=False,
                                     highlightthickness=1, highlightbackground=widgets.BORDER,
                                     relief="flat", selectbackground=widgets.ACCENT)
        for record in self.records:
            self.saved_list.insert("end", f"{record['saved_on']}  {record['name']}")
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
        record = self.records[index]
        show_result(self.saved_view, record, record["assumptions"], self.data["settings"])
        widgets.text(self.saved_view, f"Saved on {record['saved_on']}.", color=widgets.MUTED,
                     pady=(8, 0))

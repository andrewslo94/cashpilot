"""
The "Will I run out of cash?" page (Feature 4: cash forecast & runway).

  1. The answer first, in the same words as the home screen's cash card.
  2. The key numbers: cash now, the average month, burn rate and runway, the
     safety cushion, and when cash would fall below it or run out.
  3. The forecast chart, with the cushion as a dashed line.
  4. The assumptions, always shown (spec: every forecast states them).
  5. The month-by-month projection, shown when the owner asks for it.

Everything comes from cashpilot/forecast.py (the same code the terminal
version and the reports use); this page only lays it out.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import forecast, insights, statements
from cashpilot import ui_helpers as ui
from gui import widgets
from gui.performance_page import signed_money

NOT_IN_FORECAST = "Not in the next {months} months"


def runway_text(result, settings):
    """The runway in words, with its level, e.g. "5.0 months (under your 6-month warning level)"."""
    if result["runway_months"] is None:
        return "No limit: more comes in than goes out"
    level = forecast.runway_level(result, settings)
    text = f"{result['runway_months']:.1f} months"
    if level == "critical":
        text += f" (under your {settings['runway_critical_months']:g}-month critical level)"
    elif level == "warning":
        text += f" (under your {settings['runway_warning_months']:g}-month warning level)"
    return text


def number_rows(result, settings):
    """The key cash numbers as two-column table rows."""
    months = len(result["months"])
    lookback = result["lookback"]
    period = f"{statements.month_label(lookback[0])} to {statements.month_label(lookback[-1])}"
    rows = [(["Cash now", ui.format_money(result["start_cash"])], "bold"),
            (["Average month (in minus out)",
              f"{signed_money(result['average_net_cash_flow'])} ({period})"], None)]
    if result["burn_rate"] > 0:
        rows.append((["Burn rate (cash used a month)",
                      ui.format_money(result["burn_rate"])], None))
    rows.append((["Runway", runway_text(result, settings)], "bold"))
    rows.append((["Safety cushion",
                  f"{ui.format_money(result['cushion'])} "
                  f"({settings['min_cash_cushion_months']:g} months of running costs)"], None))
    breach = result["cushion_breach"]
    if breach is None:
        below = NOT_IN_FORECAST.format(months=months)
    else:
        below = statements.month_label(breach["month"])
        if result["below_cushion_now"]:
            below += " (it's already below now)"
    rows.append((["Falls below the cushion", below], None))
    zero = result["zero_cash"]
    rows.append((["Runs out of cash",
                  NOT_IN_FORECAST.format(months=months) if zero is None
                  else statements.month_label(zero["month"])], None))
    last = result["months"][-1]
    rows.append(([f"Cash at the end of {statements.month_label(last['month'])}",
                  ui.format_money(last["ending_cash"])], None))
    return rows


def projection_rows(result):
    """The month-by-month projection, with months below the cushion or $0 marked."""
    rows = []
    for row in result["months"]:
        if row["ending_cash"] < 0:
            note = "below $0"
        elif row["ending_cash"] < result["cushion"]:
            note = "below cushion"
        else:
            note = ""
        rows.append(([statements.month_label(row["month"]), ui.format_money(row["cash_in"]),
                      ui.format_money(row["cash_out"]), signed_money(row["net"]),
                      ui.format_money(row["ending_cash"]), note], None))
    return rows


class CashPage(tk.Frame):
    """Will I run out of cash? The forecast, runway, and cushion, answer first."""

    def __init__(self, parent, app, data):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.pending_chart = None      # a chart waiting to be drawn (see destroy)
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        title = tk.Frame(content, background=widgets.BACKGROUND)
        title.pack(fill="x")
        tk.Label(title, text="Will I run out of cash?", font=widgets.TITLE,
                 background=widgets.BACKGROUND, foreground=widgets.TEXT).pack(side="left")
        widgets.help_button(title, ["forecast", "runway", "burn_rate", "cash_cushion",
                                    "net_cash_flow"], app.show_info).pack(side="left", padx=12)

        profile, transactions = data["profile"], data["transactions"]
        types, settings = data["types"], data["settings"]
        self.result = forecast.build_forecast(profile, transactions, types, settings)
        if self.result is None:
            widgets.text(content, "CashPilot needs at least one complete month of transactions "
                                  "to make a forecast.", font=widgets.BOLD, pady=(12, 8))
            ttk.Button(content, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
            return

        # 1. The answer (the same words as the home screen's card).
        month = statements.latest_complete_month(transactions)
        card = insights.cash_card(profile, transactions, types, settings, month)
        answer = widgets.panel(content)
        answer.pack(fill="x", pady=(12, 0))
        widgets.level_line(answer, card["level"], card["headline"], font=widgets.HEADING)
        widgets.text(answer, card["detail"], color=widgets.MUTED, pady=(6, 0))

        # 2. The key numbers.
        numbers = widgets.panel(content)
        numbers.pack(fill="x", pady=(12, 0))
        widgets.text(numbers, "The numbers", font=widgets.HEADING, pady=(0, 6))
        widgets.grid_table(numbers, None, number_rows(self.result, settings)).pack(fill="x")

        # 3. The chart (drawn once the page is on screen; it takes a moment).
        chart_box = widgets.panel(content)
        chart_box.pack(fill="x", pady=(12, 0))
        widgets.text(chart_box, "Projected cash, month by month", font=widgets.HEADING)
        self.chart_holder = tk.Frame(chart_box, background=widgets.SURFACE)
        self.chart_holder.pack(fill="x")
        self.chart_note = widgets.text(self.chart_holder, "Drawing the chart...",
                                       color=widgets.MUTED, pady=(6, 0))
        self.pending_chart = self.after_idle(self.draw_first_chart)

        # 4. The assumptions (always shown).
        assumptions = widgets.panel(content)
        assumptions.pack(fill="x", pady=(12, 0))
        widgets.text(assumptions, "Assumptions behind this forecast", font=widgets.HEADING,
                     pady=(0, 4))
        for line in self.result["assumptions"]:
            widgets.text(assumptions, "- " + line, pady=1)

        # 5. Month by month (on request).
        table_box = widgets.panel(content)
        table_box.pack(fill="x", pady=(12, 0))
        self.table_button = ttk.Button(table_box, text="Show month by month",
                                       command=self.toggle_months)
        self.table_button.pack(anchor="w")
        self.table_holder = tk.Frame(table_box, background=widgets.SURFACE)
        self.table_holder.pack(fill="x")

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
        """Replace "Drawing the chart..." with the forecast chart."""
        if not self.winfo_exists() or self.chart_note is None:
            return                          # the page was closed, or it's already drawn
        from cashpilot import charts        # loaded only when needed (it takes about a second)
        self.chart_note.destroy()
        self.chart_note = None
        widgets.chart_image(self.chart_holder, charts.cash_forecast_chart(self.result),
                            self.app.chart_width()).pack(anchor="w", pady=(8, 0))

    def toggle_months(self):
        """Show or hide the month-by-month projection."""
        if self.table_holder.winfo_children():
            for child in self.table_holder.winfo_children():
                child.destroy()
            self.table_button.configure(text="Show month by month")
            return
        widgets.grid_table(self.table_holder,
                           ["Month", "Cash in", "Cash out", "Net", "Cash at month end", ""],
                           projection_rows(self.result)).pack(fill="x", pady=(10, 0))
        self.table_button.configure(text="Hide month by month")

"""
The "Activity history" page (the audit log, spec section 4).

Everything CashPilot has changed for this business, newest first: imports,
rules, category changes, budgets, flag reviews, saved decisions and
scenarios, reports, and settings. A drop-down shows one kind at a time.

The entries come from the business's audit_log.csv (cashpilot/storage.py).
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import storage
from cashpilot.storage import StorageError
from gui import widgets

ENTRIES_SHOWN = 40           # newest entries shown before "Show older entries"
ALL_ACTIVITY = "All activity"

# Friendly names for each kind of activity: the same as main.ACTION_LABELS
# (a test checks they match).
ACTION_LABELS = {
    "business_created": "Business created",
    "import": "Import",
    "rule_created": "Rule created",
    "category_assigned": "Categorized",
    "budget_saved": "Budget saved",
    "flag_reviewed": "Flag reviewed",
    "decision_saved": "Decision saved",
    "scenario_saved": "Scenario saved",
    "report_generated": "Report generated",
    "settings_changed": "Settings changed",
}


def entry_heading(row):
    """An entry's first line, e.g. "2026-12-04 10:52  Budget saved"."""
    return f"{row['timestamp'][:16]}  {ACTION_LABELS.get(row['action'], row['action'])}"


class ActivityPage(tk.Frame):
    """Activity history: what CashPilot changed, newest first, with a filter."""

    def __init__(self, parent, app, data, kind=ALL_ACTIVITY, show_all=False):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        widgets.text(content, "Activity history", font=widgets.TITLE)
        widgets.text(content, "Everything CashPilot has changed for this business, newest first. "
                              "It's saved with your business, so you can always see what was "
                              "done and when.", color=widgets.MUTED, pady=(4, 10))
        try:
            rows = list(reversed(storage.read_audit_log(data["folder"])))
        except StorageError as error:
            widgets.level_line(content, "warning", str(error), font=widgets.BOLD)
            return
        if not rows:
            widgets.text(content, "No activity recorded yet.", font=widgets.BOLD)
            return

        kinds = [ACTION_LABELS[action] for action in ACTION_LABELS
                 if any(row["action"] == action for row in rows)]
        line = tk.Frame(content, background=widgets.BACKGROUND)
        line.pack(fill="x", pady=(0, 10))
        tk.Label(line, text="Show:", font=widgets.BOLD, background=widgets.BACKGROUND,
                 foreground=widgets.TEXT).pack(side="left")
        self.kind = tk.StringVar(value=kind if kind in kinds else ALL_ACTIVITY)
        ttk.Combobox(line, textvariable=self.kind, state="readonly", font=widgets.BODY,
                     width=20, values=[ALL_ACTIVITY] + kinds).pack(side="left", padx=8)
        self.kind.trace_add("write", lambda *_args: app.show_page("activity",
                                                                  kind=self.kind.get()))
        if self.kind.get() != ALL_ACTIVITY:
            rows = [row for row in rows
                    if ACTION_LABELS.get(row["action"], row["action"]) == self.kind.get()]
        count = f"{len(rows)} {'entry' if len(rows) == 1 else 'entries'}"
        tk.Label(line, text=count, font=widgets.SMALL, background=widgets.BACKGROUND,
                 foreground=widgets.MUTED).pack(side="left")

        box = widgets.panel(content)
        box.pack(fill="x")
        shown = rows if show_all else rows[:ENTRIES_SHOWN]
        for row in shown:
            widgets.text(box, entry_heading(row), font=widgets.BOLD, pady=(6, 0))
            widgets.text(box, row["details"], color=widgets.MUTED)
        if len(rows) > len(shown):
            ttk.Button(content, text=f"Show {len(rows) - len(shown)} older entries",
                       command=lambda: app.show_page("activity", kind=self.kind.get(),
                                                     show_all=True)).pack(anchor="w",
                                                                          pady=(10, 0))

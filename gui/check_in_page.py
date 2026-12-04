"""
The "Monthly check-in" page: CashPilot's monthly routine as a short
checklist (usability fix #8), so the owner always knows what to do next:

  1. Bring in your latest bank transactions
  2. Sort any uncategorized transactions
  3. See how the month went
  4. Compare with your budget
  5. Check how long your cash will last
  6. Deal with what needs your attention
  7. Share a report, if someone needs one

Each step shows its status (DONE, TO DO, LOOK, OPTIONAL, or LATER), one line
about it, and a button to the page where it's done. The statuses come from
cashpilot/insights.check_in, which works them out from the data alone.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import insights, storage
from cashpilot.storage import StorageError
from gui import widgets

# How each status is shown: (word on the badge, level color from widgets.LEVELS).
STATUS_BADGES = {"done": ("DONE", "good"), "to_do": ("TO DO", "warning"),
                 "look": ("LOOK", "info"), "optional": ("OPTIONAL", "none"),
                 "waiting": ("LATER", "none")}

# The button on each step, by the page it opens.
STEP_BUTTONS = {"import": "Import", "transactions": "Sort", "performance": "See the month",
                "budget": "See the budget", "cash": "See the forecast",
                "attention": "See the list", "share": "Make a report"}


def progress_text(steps):
    """The line at the top, e.g. "3 of 4 steps done." or "You're up to date for this month."."""
    done, total = insights.check_in_progress(steps)
    if total and done == total:
        return "You're up to date for this month."
    return f"{done} of {total} steps done."


class CheckInPage(tk.Frame):
    """Monthly check-in: the routine as a checklist, with a button for each step."""

    def __init__(self, parent, app, data):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        widgets.text(content, "Monthly check-in", font=widgets.TITLE)
        widgets.text(content, "Once a month, after your bank statement is ready, go through these "
                              "steps. Most take a minute. CashPilot ticks off the ones that are "
                              "done.", color=widgets.MUTED, pady=(4, 10))
        try:
            audit_rows = storage.read_audit_log(data["folder"])
        except StorageError:
            audit_rows = []                 # without the history, "made a report" just shows
        self.steps = insights.check_in(data["profile"], data["transactions"], data["types"],
                                       data["budget"], data["settings"], data["open_flags"],
                                       audit_rows)
        done, total = insights.check_in_progress(self.steps)
        level = "good" if total and done == total else "info"
        widgets.level_line(content, level, progress_text(self.steps), font=widgets.BOLD,
                           pady=(0, 10))

        for number, step in enumerate(self.steps, start=1):
            box = widgets.panel(content, padding=12)
            box.pack(fill="x", pady=(0, 8))
            word, color_level = STATUS_BADGES[step["status"]]
            tk.Label(box, text=word, font=widgets.SMALL_BOLD, foreground="white",
                     background=widgets.LEVELS[color_level][1], padx=6, pady=1, width=9).pack(
                side="left", anchor="n", padx=(0, 10))
            ttk.Button(box, text=STEP_BUTTONS[step["action"]],
                       command=lambda action=step["action"]: app.go_to(action)).pack(
                side="right", anchor="n", padx=(10, 0))
            words = tk.Frame(box, background=widgets.SURFACE)
            words.pack(side="left", fill="x", expand=True)
            widgets.text(words, f"{number}. {step['title']}", font=widgets.BOLD)
            widgets.text(words, step["detail"], color=widgets.MUTED)

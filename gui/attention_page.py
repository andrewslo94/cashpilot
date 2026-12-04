"""
The "What needs my attention?" page (Feature 5: risk & controls).

  - A one-line summary first: how many open flags of each level, and how
    many the owner has already reviewed (those stay hidden until their
    numbers change).
  - Then each open flag, most serious first: its level, title, and area.
    "Open" shows what was found, why it matters, and what to consider, plus
    the owner's earlier review, and three buttons to review it:
    Reviewed - OK (hide it), Needs action (keep it), or Dismiss (hide it),
    with an optional note.
  - Finally, any checks that couldn't run and why (e.g. no customer names).

The checks themselves are in cashpilot/risk.py (the same code the terminal
version and the reports use); this page only shows them and saves reviews.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import insights, risk, statements
from gui import widgets

MAX_NOTE_LENGTH = 200

# The review buttons: (decision saved by risk.review_flag, button text).
REVIEW_BUTTONS = [("reviewed_ok", "Reviewed - OK (hide it)"),
                  ("needs_action", "Needs action (keep it on the list)"),
                  ("dismissed", "Dismiss (hide it)")]


def summary_line(open_flags, hidden):
    """The page's first line, as (level, text)."""
    counts = insights.flag_counts(open_flags)
    if open_flags:
        for level in risk.SEVERITY_ORDER:          # the most serious level that has a flag
            if counts[level]:
                break
        text = f"Open flags: {insights.status_text(counts)}."
    else:
        level, text = "good", "No open flags. Everything CashPilot checked looks fine."
    if hidden:
        text += (f" {insights.plural(hidden, 'reviewed flag')} "
                 f"{'is' if hidden == 1 else 'are'} hidden; a reviewed flag comes back if its "
                 "numbers change.")
    return level, text


def review_text(review):
    """The owner's earlier review of a flag, e.g. 'You marked this "Needs action" on ...'."""
    text = f"You marked this \"{risk.REVIEW_LABELS[review['decision']]}\" on {review['date']}."
    if review["note"]:
        text += f" Your note: \"{review['note']}\""
    return text


class AttentionPage(tk.Frame):
    """What needs my attention? The open risk flags, each with a way to review it."""

    def __init__(self, parent, app, data, message=None):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.data = data
        self.details = {}               # flag id -> the frame showing its details (when open)
        self.notes = {}                 # flag id -> the note typed for its review
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        title = tk.Frame(content, background=widgets.BACKGROUND)
        title.pack(fill="x")
        tk.Label(title, text="What needs my attention?", font=widgets.TITLE,
                 background=widgets.BACKGROUND, foreground=widgets.TEXT).pack(side="left")
        widgets.help_button(title, ["flag"], app.show_info).pack(side="left", padx=12)

        check = data["check"]
        if check["month"] is None:
            widgets.text(content, risk.NEED_DATA_NOTE, font=widgets.BOLD, pady=(12, 8))
            ttk.Button(content, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
            return
        widgets.text(content, f"Checked {statements.month_label(check['month'])} (margins, "
                              f"spending spikes, budget) and {risk.period_text(check['lookback'])}"
                              " (payments, customers and suppliers, debt coverage), plus your "
                              "cash forecast.", color=widgets.MUTED, pady=(4, 10))
        if message:
            widgets.level_line(content, "good", message, font=widgets.BOLD, pady=(0, 8))
        level, text = summary_line(data["open_flags"], data["hidden_flags"])
        widgets.level_line(content, level, text, font=widgets.BOLD, pady=(0, 10))

        for flag in data["open_flags"]:
            self.add_flag(content, flag)

        if check["unavailable"]:
            box = widgets.panel(content)
            box.pack(fill="x", pady=(12, 0))
            widgets.text(box, "Couldn't check", font=widgets.HEADING, pady=(0, 4))
            for note in check["unavailable"]:
                widgets.text(box, "- " + note, color=widgets.MUTED, pady=1)

    def add_flag(self, parent, flag):
        """One flag: a summary line with an Open button; the details appear below it."""
        box = widgets.panel(parent, padding=12)
        box.pack(fill="x", pady=(0, 8))
        line = tk.Frame(box, background=widgets.SURFACE)
        line.pack(fill="x")
        widgets.badge(line, flag["severity"]).pack(side="left", anchor="n", padx=(0, 8))
        title = flag["title"]
        if flag["review"] and flag["review"]["decision"] == "needs_action":
            title += "  (Needs action)"
        words = tk.Frame(line, background=widgets.SURFACE)
        words.pack(side="left", fill="x", expand=True)
        widgets.text(words, title, font=widgets.BOLD)
        widgets.text(words, flag["area"], font=widgets.SMALL, color=widgets.MUTED)
        button = ttk.Button(line, text="Open")
        button.configure(command=lambda: self.toggle(box, flag, button))
        button.pack(side="left", anchor="n", padx=(8, 0))

    def toggle(self, box, flag, button):
        """Show or hide one flag's details and review buttons."""
        if flag["id"] in self.details:
            self.details.pop(flag["id"]).destroy()
            button.configure(text="Open")
            return
        button.configure(text="Close")
        details = tk.Frame(box, background=widgets.SURFACE)
        details.pack(fill="x", pady=(10, 0))
        self.details[flag["id"]] = details
        for heading, text in (("What was found", flag["found"]), ("Why it matters", flag["why"]),
                              ("What to consider", flag["safeguard"])):
            widgets.text(details, heading, font=widgets.BOLD, pady=(6, 0))
            widgets.text(details, text)
        if flag["review"]:
            widgets.text(details, review_text(flag["review"]), color=widgets.MUTED, pady=(8, 0))

        widgets.text(details, "Your review", font=widgets.BOLD, pady=(12, 2))
        note_line = tk.Frame(details, background=widgets.SURFACE)
        note_line.pack(fill="x")
        tk.Label(note_line, text="Note (optional):", font=widgets.BODY,
                 background=widgets.SURFACE, foreground=widgets.TEXT).pack(side="left")
        note = tk.StringVar()
        ttk.Entry(note_line, textvariable=note, font=widgets.BODY).pack(
            side="left", fill="x", expand=True, padx=(8, 0))
        self.notes[flag["id"]] = note
        buttons = tk.Frame(details, background=widgets.SURFACE)
        buttons.pack(fill="x", pady=(8, 0))
        for decision, text in REVIEW_BUTTONS:
            ttk.Button(buttons, text=text,
                       command=lambda decision=decision: self.review(flag, decision)).pack(
                side="top", anchor="w", pady=2)

    def review(self, flag, decision):
        """Save the owner's review of a flag, then show the page again."""
        note = self.notes[flag["id"]].get().strip()
        if len(note) > MAX_NOTE_LENGTH:
            self.app.show_error("Please shorten the note",
                                f"Please keep the note to {MAX_NOTE_LENGTH} characters or fewer "
                                f"(it has {len(note)}).")
            return
        risk.review_flag(self.data["folder"], flag, decision, note)
        self.app.show_page("attention", message=f"Saved: {risk.REVIEW_LABELS[decision]} for "
                                                f"\"{flag['title']}\".")

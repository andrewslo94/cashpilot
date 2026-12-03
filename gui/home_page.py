"""
The home screen, the first thing an owner sees after opening a business:
  1. "3 things to know" (spec section 6.10) and "Next steps", side by side
  2. "Your business at a glance": four traffic-light cards that answer the
     owner's questions in plain sentences, each with a button to the page
     that has the details and a "What's this?" button for the terms used.

Everything shown comes from cashpilot/insights.py; this file only lays it out.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import insights, statements
from gui import widgets

# The terms each card's "What's this?" button explains (keys in cashpilot/glossary.py).
CARD_TERMS = {
    "cash": ["runway", "burn_rate", "cash_cushion"],
    "profit": ["net_cash_income", "gross_margin", "net_margin", "cash_basis"],
    "budget": ["budget", "variance"],
    "attention": ["flag"],
}

# The button on each card, and on each next step, by the page it opens.
CARD_BUTTONS = {
    "import": "Import a bank file",
    "cash": "See the cash forecast",
    "performance": "See how you're doing",
    "budget": "See the budget",
    "attention": "See the list",
}
STEP_BUTTONS = {
    "import": "Import",
    "transactions": "Sort them",
    "attention": "Look now",
    "budget": "Set a budget",
    "share": "Make a report",
}


def data_range_text(data):
    """One line about the data, e.g. "1,315 transactions from 2025-06-01 to 2026-11-30."."""
    transactions = data["transactions"]
    if not transactions:
        return "No transactions yet."
    dates = [transaction["date"] for transaction in transactions]
    text = (f"{insights.plural(len(transactions), 'transaction')} from {min(dates)} to "
            f"{max(dates)}.")
    month = statements.latest_complete_month(transactions)
    if month is not None:
        text += f" Figures are for {statements.month_label(month)}, the latest complete month."
    return text


class HomePage(tk.Frame):
    """The home screen for an open business."""

    def __init__(self, parent, app, data):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=24)
        content.pack(fill="both", expand=True)

        heading = tk.Frame(content, background=widgets.BACKGROUND)
        heading.pack(fill="x")
        tk.Label(heading, text=data["profile"]["business_name"], font=widgets.TITLE,
                 background=widgets.BACKGROUND, foreground=widgets.TEXT).pack(side="left")
        if data["profile"].get("is_sample"):
            tk.Label(heading, text="SIMULATED SAMPLE DATA", font=widgets.SMALL_BOLD,
                     foreground="white", background=widgets.MUTED, padx=6, pady=1).pack(
                side="left", padx=12)
        widgets.text(content, data_range_text(data), color=widgets.MUTED, pady=(2, 16))

        top = tk.Frame(content, background=widgets.BACKGROUND)
        top.pack(fill="x")
        top.columnconfigure(0, weight=3, uniform="top")
        top.columnconfigure(1, weight=2, uniform="top")
        self.add_three_things(top, data).grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.add_next_steps(top, data).grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        widgets.text(content, "Your business at a glance", font=widgets.HEADING, pady=(22, 8))
        cards = tk.Frame(content, background=widgets.BACKGROUND)
        cards.pack(fill="x")
        cards.columnconfigure(0, weight=1, uniform="cards")
        cards.columnconfigure(1, weight=1, uniform="cards")
        health = insights.health_cards(data["profile"], data["transactions"], data["types"],
                                       data["budget"], data["settings"], data["open_flags"])
        for number, card in enumerate(health):
            row, column = divmod(number, 2)
            self.add_card(cards, card).grid(row=row, column=column, sticky="nsew",
                                            padx=(0 if column == 0 else 8, 8 if column == 0 else 0),
                                            pady=8)

        widgets.text(content, app.DISCLAIMER, font=widgets.SMALL, color=widgets.MUTED,
                     pady=(18, 0))

    def add_three_things(self, parent, data):
        """The "3 things to know" box, ranked by severity and dollar impact."""
        box = widgets.panel(parent)
        widgets.text(box, "3 things to know", font=widgets.HEADING, pady=(0, 6))
        if statements.latest_complete_month(data["transactions"]) is None:
            widgets.text(box, "CashPilot needs at least one complete month of transactions to "
                              "check your numbers.", color=widgets.MUTED)
            return box
        good_news = insights.positives(data["profile"], data["transactions"], data["types"],
                                       data["budget"], data["settings"])
        result = insights.three_things(data["open_flags"], good_news)
        if result["headline"]:
            line = tk.Frame(box, background=widgets.SURFACE)
            line.pack(fill="x", pady=(4, 0))
            widgets.badge(line, "good").pack(side="left", anchor="n", padx=(0, 8))
            widgets.WrapLabel(line, text=result["headline"], font=widgets.BOLD).pack(
                side="left", fill="x", expand=True)
        for number, item in enumerate(result["items"], start=1):
            line = tk.Frame(box, background=widgets.SURFACE)
            line.pack(fill="x", pady=(8, 0))
            widgets.badge(line, item["level"]).pack(side="left", anchor="n", padx=(0, 8))
            words = tk.Frame(line, background=widgets.SURFACE)
            words.pack(side="left", fill="x", expand=True)
            widgets.text(words, f"{number}. {item['text']}", font=widgets.BOLD)
            if item["detail"]:
                widgets.text(words, item["detail"], font=widgets.SMALL, color=widgets.MUTED)
        return box

    def add_next_steps(self, parent, data):
        """A short to-do list for the monthly routine, each with a button."""
        box = widgets.panel(parent)
        widgets.text(box, "Next steps", font=widgets.HEADING, pady=(0, 6))
        steps = insights.next_steps(data["profile"], data["transactions"], data["budget"],
                                    data["open_flags"])
        for step in steps:
            widgets.text(box, step["text"], pady=(8, 2))
            ttk.Button(box, text=STEP_BUTTONS[step["action"]],
                       command=lambda action=step["action"]: self.app.go_to(action)).pack(
                anchor="w")
        return box

    def add_card(self, parent, card):
        """One traffic-light card: a colored edge, the level word, the answer, and buttons."""
        _word, color = widgets.LEVELS[card["level"]]
        outer = tk.Frame(parent, background=widgets.SURFACE, highlightbackground=widgets.BORDER,
                         highlightthickness=1)
        tk.Frame(outer, background=color, width=6).pack(side="left", fill="y")
        box = tk.Frame(outer, background=widgets.SURFACE, padx=16, pady=14)
        box.pack(side="left", fill="both", expand=True)

        top = tk.Frame(box, background=widgets.SURFACE)
        top.pack(fill="x")
        widgets.badge(top, card["level"]).pack(side="left", anchor="n")
        widgets.help_button(top, CARD_TERMS[card["key"]], self.app.show_info).pack(
            side="right", anchor="n")
        widgets.text(box, card["title"], font=widgets.SMALL_BOLD, color=widgets.MUTED,
                     pady=(8, 0))
        widgets.text(box, card["headline"], font=widgets.BOLD, pady=(4, 4))
        widgets.text(box, card["detail"], color=widgets.MUTED)
        ttk.Button(box, text=CARD_BUTTONS[card["action"]],
                   command=lambda: self.app.go_to(card["action"])).pack(anchor="w",
                                                                        pady=(12, 0))
        return outer

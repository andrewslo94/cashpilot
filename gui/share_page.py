"""
The "Share a report" page (Feature 8: stakeholder reports).

  - Three kinds of report, each with who it's for and what's inside, and a
    "Make this report" button (or "Make all three").
  - After making one, an "Open" button shows it in the web browser, where it
    can be printed, saved as a PDF, or attached to an email.
  - "Reports you've made" lists the saved reports, newest first, each with
    its own "Open" button.

The reports are built by cashpilot/reports.py (the same code the terminal
version uses). It loads the chart libraries, which takes about a second, so
it's only loaded when a report is made.
"""

import tkinter as tk
from tkinter import ttk

from cashpilot import statements, storage
from gui import widgets

REPORTS_LISTED = 12          # saved reports shown, newest first

# The same names as reports.AUDIENCES (a test checks they match). They're
# copied here so this page can open without loading the chart libraries.
AUDIENCES = {"owner": "Owner report", "lender": "Lender report",
             "investor": "Investor / board report"}

# What's in each report, in plain words.
CONTENTS = {
    "owner": "For you. 3 things to know, profit and loss, budget vs actual, cash forecast and "
             "runway, open risks, and your saved decisions and what-ifs.",
    "lender": "For a bank or lender. Your business overview, revenue and cash flow, existing "
              "debt and debt coverage, your cash cushion, stress tests, and whether you could "
              "afford a proposed loan (if you saved one).",
    "investor": "For investors or a board. 3 things to know, growth, margins, burn rate and "
                "runway, key metrics, top risks, use of funds, and the outlook.",
}


def display_path(path):
    """A file's location, starting at the CashPilot folder when it's inside it."""
    try:
        return str(path.relative_to(storage.PROJECT_ROOT))
    except ValueError:            # somewhere else (like a test's temporary folder)
        return str(path)


def saved_reports(folder):
    """
    The business's saved reports, newest first: a list of (path, label), e.g.
    (…/2026-12-04_owner.html, "Owner report, 2026-12-04").
    """
    reports_folder = folder / storage.REPORTS_FOLDER
    if not reports_folder.exists():
        return []
    found = []
    for path in reports_folder.glob("*.html"):
        made_on, _underscore, audience = path.stem.partition("_")
        label = f"{AUDIENCES.get(audience, path.stem)}, {made_on}"
        found.append((path, label))
    found.sort(key=lambda item: item[0].stat().st_mtime, reverse=True)
    return found


class SharePage(tk.Frame):
    """Make an owner, lender, or investor report and open it in the browser."""

    def __init__(self, parent, app, data, made=None):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.folder = data["folder"]
        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=20)
        content.pack(fill="both", expand=True)

        widgets.text(content, "Share a report", font=widgets.TITLE)
        widgets.text(content, "Each report is one web page you can open in any browser, print, "
                              "save as a PDF, or email. It includes charts, the assumptions "
                              "behind the numbers, and the disclaimer.", color=widgets.MUTED,
                     pady=(4, 12))
        if statements.latest_complete_month(data["transactions"]) is None:
            widgets.text(content, "A report needs at least one complete month of transactions.",
                         font=widgets.BOLD, pady=(0, 8))
            ttk.Button(content, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
            return

        if made:
            box = widgets.panel(content)
            box.pack(fill="x", pady=(0, 12))
            names = ", ".join(AUDIENCES[audience].lower() for audience, _path in made)
            widgets.level_line(box, "good", f"Saved the {names}.", font=widgets.BOLD)
            for audience, path in made:
                self.add_report_line(box, path, AUDIENCES[audience])

        for audience in AUDIENCES:
            box = widgets.panel(content)
            box.pack(fill="x", pady=(0, 8))
            widgets.text(box, AUDIENCES[audience], font=widgets.HEADING)
            widgets.text(box, CONTENTS[audience], color=widgets.MUTED, pady=(2, 8))
            ttk.Button(box, text="Make this report", style="Primary.TButton",
                       command=lambda audience=audience: self.make([audience])).pack(anchor="w")
        ttk.Button(content, text="Make all three", command=lambda: self.make(list(AUDIENCES))).pack(
            anchor="w", pady=(4, 0))
        self.status = widgets.text(content, "", color=widgets.MUTED, pady=(6, 0))

        saved = saved_reports(self.folder)
        if saved:
            box = widgets.panel(content)
            box.pack(fill="x", pady=(12, 0))
            widgets.text(box, "Reports you've made", font=widgets.HEADING, pady=(0, 4))
            for path, label in saved[:REPORTS_LISTED]:
                self.add_report_line(box, path, label)
            if len(saved) > REPORTS_LISTED:
                widgets.text(box, f"...and {len(saved) - REPORTS_LISTED} older ones in "
                                  f"{display_path(self.folder / storage.REPORTS_FOLDER)}.",
                             font=widgets.SMALL, color=widgets.MUTED)

    def add_report_line(self, parent, path, label):
        """One saved report: its name, where it is, and an Open button."""
        line = tk.Frame(parent, background=widgets.SURFACE)
        line.pack(fill="x", pady=(6, 0))
        ttk.Button(line, text="Open", command=lambda: self.app.open_in_browser(path)).pack(
            side="left", anchor="n")
        words = tk.Frame(line, background=widgets.SURFACE)
        words.pack(side="left", fill="x", expand=True, padx=(10, 0))
        widgets.text(words, label)
        widgets.text(words, display_path(path), font=widgets.SMALL, color=widgets.MUTED)

    def make(self, audiences):
        """Make the chosen reports, then show the page again with buttons to open them."""
        self.status.configure(text="Making the report... (this takes a few seconds)")
        self.update_idletasks()                    # show the message before the wait
        from cashpilot import reports              # loaded only when needed (about a second)
        made = []
        try:
            for audience in audiences:
                made.append((audience, reports.generate_report(self.folder, audience)))
        except reports.ReportError as error:
            self.status.configure(text="")
            self.app.show_error("That report couldn't be made", str(error))
            return
        self.app.show_page("share", made=made)

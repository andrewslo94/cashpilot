"""
The "Import a bank file" page, in three steps, so nothing is saved until
the owner has looked:
  0. "What your file should look like": an example file shown as a
     spreadsheet would show it (the first rows of the sample coffee shop's
     file), the few rules a file must follow, and a button that saves the
     example as a CSV file. It's open when the business has no transactions
     yet, and closed (one click to open) once it has some.
  1. Choose the CSV file (a normal file picker, no typing paths).
  2. Match your columns: CashPilot guesses which column holds the date,
     description, and amount from their names. The owner checks each guess
     next to an example from the file, and changes any that are wrong.
  3. Check before saving: what's ready to import, what was skipped and why,
     then "Import". Afterwards, a button leads to sorting anything the rules
     couldn't categorize.

All the checking is done by cashpilot/importer.py (the same code the
terminal version uses); this page only shows it.
"""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from cashpilot import categorizer, importer, storage
from cashpilot import ui_helpers as ui
from cashpilot.importer import ImportFileError
from gui import widgets

NOT_USED = "(not in this file)"
PROBLEM_ROWS_SHOWN = 25      # skipped rows listed on screen (the rest are counted)
EXAMPLE_LENGTH = 40          # longest example value shown next to a column choice

INTRO = ("Download your transactions from your bank's website as a CSV file (look for "
         "\"Export\" or \"Download\" and choose CSV). CashPilot checks every row and shows you "
         "what it found before saving anything. Importing the same file twice never counts a "
         "transaction twice.")

# "What your file should look like": the words around the example file.
EXAMPLE_HEADING = "What your file should look like"
EXAMPLE_INTRO = ("A CSV file with one row for each transaction and the column names in row 1. "
                 "These are the first rows of the sample coffee shop's file (SIMULATED data), "
                 "as Excel or Numbers would show them:")
EXAMPLE_RULES = [
    "Every row needs a date, a description, and an amount. The customer or vendor's name "
    "(counterparty) is optional.",
    "Money in is a positive number, like 1540.65. Money out has a minus sign, like -4800.00. "
    "A file with separate Money in and Money out columns (or Credit and Debit) works too.",
    "Dates like 2026-11-03 or 11/03/2026. Amounts may include $ and commas, like $1,540.65.",
    "Your bank's column names don't have to match these. CashPilot recognizes common names, "
    "like \"Transaction Date\" or \"Memo\", and in the next step you can match any column "
    "yourself.",
]
EXAMPLE_SAVE_NOTE = ("Saves these rows as a CSV file. Open it in Excel or Numbers to see the "
                     "layout, or replace the rows with your own transactions and import it.")
EXAMPLE_FILE_NAME = "CashPilot example.csv"
HEADER_FILL = "#F3F4F6"      # the grey of a spreadsheet's column names and row numbers


def file_table(parent, header, rows):
    """
    A small file shown as a spreadsheet shows it: row numbers down the left,
    the column names in row 1, and a thin line around every cell. Amounts are
    right-aligned, like numbers in a spreadsheet.
    """
    table = tk.Frame(parent, background=widgets.BORDER)    # the lines between cells
    for row, cells in enumerate([header] + rows):
        top = 1 if row == 0 else 0
        tk.Label(table, text=str(row + 1), font=widgets.SMALL, foreground=widgets.MUTED,
                 background=HEADER_FILL, padx=6).grid(row=row, column=0, sticky="nsew",
                                                      padx=1, pady=(top, 1))
        for column, cell in enumerate(cells, start=1):
            is_number = row > 0 and header[column - 1] == "amount"
            tk.Label(table, text=cell, font=widgets.SMALL_BOLD if row == 0 else widgets.SMALL,
                     foreground=widgets.TEXT,
                     background=HEADER_FILL if row == 0 else widgets.SURFACE,
                     anchor="e" if is_number else "w", padx=6).grid(
                row=row, column=column, sticky="nsew", padx=(0, 1), pady=(top, 1))
    return table


def column_labels(header):
    """A name for each column: its heading, plus its number if the heading is blank or repeated."""
    labels = []
    for position, name in enumerate(header):
        number = position + 1
        if not name:
            labels.append(f"Column {number} (no name)")
        elif header.count(name) > 1:
            labels.append(f"{name} (column {number})")
        else:
            labels.append(name)
    return labels


def example_value(rows, position):
    """The first non-blank value in a column among the preview rows, shortened if long."""
    for cells in rows:
        if position < len(cells) and cells[position].strip():
            value = cells[position].strip()
            if len(value) > EXAMPLE_LENGTH:
                value = value[:EXAMPLE_LENGTH - 3] + "..."
            return f"e.g. {value}"
    return "(empty in the first rows)"


def quoted(text):
    """An original value from the file in quotes, or (blank)."""
    return f"\"{text.strip()}\"" if text.strip() else "(blank)"


def problem_row_text(item, in_out_columns):
    """One skipped row: what's wrong, and what the file says."""
    values = item["values"]
    if in_out_columns:
        amount = f"money {values['amount']}"          # e.g. "money in (blank), out abc"
    else:
        amount = f"amount {quoted(values['amount'])}"
    return (f"Row {item['row']}: {'; '.join(item['problems'])}. In the file: date "
            f"{quoted(values['date'])}, description {quoted(values['description'])}, {amount}.")


class ImportPage(tk.Frame):
    """Import a bank CSV file: choose it, match its columns, check it, save it."""

    def __init__(self, parent, app, data):
        super().__init__(parent, background=widgets.BACKGROUND)
        self.app = app
        self.data = data
        self.path = None
        self.header = []
        self.preview_rows = []
        self.choices = {}               # field -> drop-down's selected text
        self.examples = {}              # field -> label showing an example value
        self.report = None
        # A checkbox on a white panel needs a white background in the "clam" look.
        ttk.Style(self).configure("Panel.TCheckbutton", background=widgets.SURFACE,
                                  font=widgets.BODY)

        page = widgets.ScrollableFrame(self)
        page.pack(fill="both", expand=True)
        content = tk.Frame(page.inner, background=widgets.BACKGROUND, padx=28, pady=24)
        content.pack(fill="both", expand=True)
        widgets.text(content, "Import a bank file", font=widgets.TITLE)
        widgets.text(content, INTRO, color=widgets.MUTED, pady=(4, 12))
        ttk.Button(content, text="Choose a CSV file...", style="Primary.TButton",
                   command=self.choose_file).pack(anchor="w")
        self.build_example(content, show=not data["transactions"])
        self.steps = tk.Frame(content, background=widgets.BACKGROUND)
        self.steps.pack(fill="x", pady=(16, 0))

    # --- Step 0: what a file should look like -----------------------------------

    def build_example(self, parent, show):
        """The "What your file should look like" panel, open or closed."""
        box = widgets.panel(parent)
        box.pack(fill="x", pady=(16, 0))
        top = tk.Frame(box, background=widgets.SURFACE)
        top.pack(fill="x")
        self.example_button = ttk.Button(top, command=self.toggle_example)
        self.example_button.pack(side="right", anchor="n", padx=(10, 0))
        widgets.text(top, EXAMPLE_HEADING, font=widgets.HEADING)

        self.example_body = tk.Frame(box, background=widgets.SURFACE)
        self.example_table = None
        try:
            header, rows = importer.example_rows()
        except ImportFileError as error:        # the sample file is missing or damaged
            widgets.text(self.example_body, f"The example couldn't be shown: {error} See the "
                                            "README's section on bank files.",
                         color=widgets.MUTED, pady=(6, 0))
        else:
            widgets.text(self.example_body, EXAMPLE_INTRO, color=widgets.MUTED, pady=(4, 8))
            self.example_table = file_table(self.example_body, header, rows)
            self.example_table.pack(anchor="w")
            for rule in EXAMPLE_RULES:
                widgets.text(self.example_body, f"•  {rule}", pady=(6, 0))
            save = tk.Frame(self.example_body, background=widgets.SURFACE)
            save.pack(fill="x", pady=(12, 0))
            ttk.Button(save, text="Save an example file...",
                       command=self.save_example_file).pack(side="left", anchor="n")
            widgets.WrapLabel(save, text=EXAMPLE_SAVE_NOTE, font=widgets.SMALL,
                              color=widgets.MUTED).pack(side="left", fill="x", expand=True,
                                                        padx=(10, 0))
            self.example_saved = tk.Frame(self.example_body, background=widgets.SURFACE)
            self.example_saved.pack(fill="x")
        self.example_shown = not show            # toggle_example flips it to `show`
        self.toggle_example()

    def toggle_example(self):
        """Open or close the example."""
        self.example_shown = not self.example_shown
        if self.example_shown:
            self.example_body.pack(fill="x")
            self.example_button.configure(text="Hide example")
        else:
            self.example_body.pack_forget()
            self.example_button.configure(text="Show example")

    def ask_save_file(self):
        """
        The save dialog for the example file. Returns the chosen path, or "" if
        cancelled. (The tests replace it, like app.ask_open_file.)
        """
        documents = Path.home() / "Documents"
        return filedialog.asksaveasfilename(
            parent=self, title="Save an example file", initialfile=EXAMPLE_FILE_NAME,
            initialdir=str(documents if documents.is_dir() else Path.home()),
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")])

    def save_example_file(self):
        """Save the example rows as a CSV file where the owner chooses."""
        chosen = self.ask_save_file()
        if not chosen:
            return                                  # the owner closed the save dialog
        path = Path(chosen)
        try:
            count = importer.write_example_file(path)
        except ImportFileError as error:
            self.app.show_error("The example file couldn't be saved", str(error))
            return
        except OSError as error:
            self.app.show_error("The example file couldn't be saved",
                                f"{path.name}: {error.strerror or error}.")
            return
        for child in self.example_saved.winfo_children():
            child.destroy()
        widgets.level_line(self.example_saved, "good",
                           f"Saved {path.name} ({count} example rows) in {path.parent}.",
                           font=widgets.BOLD, pady=(10, 0))

    # --- Step 1: choose the file ----------------------------------------------

    def choose_file(self):
        """Ask for a file, read its first rows, and show the column matching."""
        chosen = self.app.ask_open_file()
        if not chosen:
            return                                  # the owner closed the file picker
        header, rows = importer.read_preview(chosen)   # file problems -> a friendly message
        self.path = Path(chosen)
        self.header = header
        self.preview_rows = rows
        self.report = None
        if self.example_shown:
            self.toggle_example()       # close the example, so the next step is in view
        self.show_columns()

    # --- Step 2: match the columns ---------------------------------------------

    def show_columns(self):
        """One drop-down per field, set to CashPilot's guess, with an example from the file."""
        for child in self.steps.winfo_children():
            child.destroy()
        box = widgets.panel(self.steps)
        box.pack(fill="x")
        widgets.text(box, f"Match your columns: {self.path.name}", font=widgets.HEADING)
        widgets.text(box, "CashPilot matched these by their names. Check each one against the "
                          "example from your file, and change any that look wrong. Use either "
                          "one Amount column or Money in and Money out columns.",
                     color=widgets.MUTED, pady=(2, 10))

        labels = column_labels(self.header)
        guesses, _repeated = importer.guess_columns(self.header)
        table = tk.Frame(box, background=widgets.SURFACE)
        table.pack(fill="x")
        table.columnconfigure(2, weight=1)
        self.choices = {}
        self.examples = {}
        for row, field in enumerate(importer.FIELDS):
            tk.Label(table, text=importer.FIELD_LABELS[field], font=widgets.BOLD,
                     background=widgets.SURFACE, foreground=widgets.TEXT, anchor="w",
                     justify="left", wraplength=180).grid(row=row, column=0, sticky="w",
                                                          pady=3, padx=(0, 12))
            choice = tk.StringVar(value=labels[guesses[field]] if field in guesses else NOT_USED)
            ttk.Combobox(table, textvariable=choice, state="readonly", font=widgets.BODY,
                         width=20, values=[NOT_USED] + labels).grid(row=row, column=1,
                                                                    sticky="w", pady=3)
            example = widgets.WrapLabel(table, font=widgets.SMALL, color=widgets.MUTED,
                                        wraplength=200)
            example.grid(row=row, column=2, sticky="ew", padx=(12, 0))
            self.choices[field] = choice
            self.examples[field] = example
            choice.trace_add("write", lambda *_args, field=field: self.show_example(field))
            self.show_example(field)

        self.money_out_positive = tk.BooleanVar(value=False)
        ttk.Checkbutton(box, style="Panel.TCheckbutton", variable=self.money_out_positive,
                        text="In this file, money going out is a positive number (common in "
                             "credit card files)").pack(anchor="w", pady=(10, 0))
        ttk.Button(box, text="Check the file", style="Primary.TButton",
                   command=self.check_file).pack(anchor="w", pady=(12, 0))
        self.results = tk.Frame(self.steps, background=widgets.BACKGROUND)
        self.results.pack(fill="x", pady=(16, 0))

    def show_example(self, field):
        """Show an example value from the column chosen for this field."""
        position = self.chosen_position(field)
        text = "" if position is None else example_value(self.preview_rows, position)
        self.examples[field].configure(text=text)

    def chosen_position(self, field):
        """The column position chosen for a field, or None if it's not in the file."""
        labels = column_labels(self.header)
        text = self.choices[field].get()
        return labels.index(text) if text in labels else None

    def chosen_columns(self):
        """{field: column position} for every field the owner matched to a column."""
        columns = {}
        for field in importer.FIELDS:
            position = self.chosen_position(field)
            if position is not None:
                columns[field] = position
        return columns

    # --- Step 3: check, then save ----------------------------------------------

    def check_file(self):
        """Check every row with the chosen columns, and show what was found (nothing saved)."""
        columns = self.chosen_columns()
        problems = importer.column_problems(columns, len(self.header))
        if problems:
            self.app.show_error("Please check the columns", "\n".join(problems))
            return
        rules = categorizer.all_rules(self.data["folder"], self.data["template"])
        self.report = importer.check_file(self.path, self.data["transactions"], rules,
                                          columns=columns,
                                          money_out_positive=self.money_out_positive.get())
        self.show_report()

    def show_report(self):
        """The import summary, the skipped rows, and the Import button."""
        report = self.report
        for child in self.results.winfo_children():
            child.destroy()
        box = widgets.panel(self.results)
        box.pack(fill="x")
        widgets.text(box, "Check before saving", font=widgets.HEADING, pady=(0, 6))
        new_count = len(report["transactions"])
        lines = [f"Rows read: {report['rows_read']:,}",
                 f"Ready to import: {new_count:,}"]
        if new_count:
            lines += [f"Dates: {report['first_date']} to {report['last_date']}",
                      f"Money in: {ui.format_money(report['total_in'], cents=True)}",
                      f"Money out: {ui.format_money(report['total_out'], cents=True)}",
                      f"Categorized by your rules: {report['categorized']:,}. "
                      f"Left to sort: {report['uncategorized']:,}."]
        lines.append(f"Skipped: {report['skipped']:,}")
        for problem, count in report["problem_counts"].items():
            lines.append(f"    {count:,} row{'' if count == 1 else 's'}: {problem}")
        if report["duplicates"]:
            lines.append(f"    {report['duplicates']:,} already saved, or repeated in this file")
        for line in lines:
            widgets.text(box, line)
        if report["ignored_columns"]:
            widgets.text(box, "Columns not used: " + ", ".join(report["ignored_columns"]),
                         color=widgets.MUTED, pady=(6, 0))

        if report["problem_rows"]:
            widgets.text(box, "Rows skipped because of a problem (row 1 is the column names, "
                              "as in a spreadsheet):", font=widgets.BOLD, pady=(12, 2))
            in_out_columns = "amount" not in report["columns"]
            for item in report["problem_rows"][:PROBLEM_ROWS_SHOWN]:
                widgets.text(box, problem_row_text(item, in_out_columns), font=widgets.SMALL)
            hidden = len(report["problem_rows"]) - PROBLEM_ROWS_SHOWN
            if hidden > 0:
                widgets.text(box, f"...and {hidden:,} more.", font=widgets.SMALL)

        buttons = tk.Frame(box, background=widgets.SURFACE)
        buttons.pack(fill="x", pady=(14, 0))
        if new_count:
            ttk.Button(buttons, text=f"Import {new_count:,} new transaction"
                                     f"{'' if new_count == 1 else 's'}",
                       style="Primary.TButton", command=self.save).pack(side="left")
        else:
            widgets.text(box, "Nothing new to import, so there's nothing to save.",
                         font=widgets.BOLD, pady=(4, 0))

    def save(self):
        """Save the checked transactions, then offer the next step."""
        saved = importer.save_import(self.data["folder"], self.report)
        uncategorized = self.report["uncategorized"]
        file_name = self.report["file_name"]
        self.data["transactions"] = storage.load_transactions(self.data["folder"])
        self.report = None
        for child in self.steps.winfo_children():
            child.destroy()
        box = widgets.panel(self.steps)
        box.pack(fill="x")
        widgets.text(box, f"Saved {saved:,} transaction{'' if saved == 1 else 's'} from "
                          f"{file_name}.", font=widgets.HEADING)
        buttons = tk.Frame(box, background=widgets.SURFACE)
        if uncategorized:
            widgets.text(box, f"{uncategorized:,} didn't match any rule. Sort them so they "
                              "count in your numbers.", pady=(6, 0))
            buttons.pack(fill="x", pady=(12, 0))
            ttk.Button(buttons, text="Sort them now", style="Primary.TButton",
                       command=lambda: self.app.go_to("transactions")).pack(side="left")
        else:
            widgets.text(box, "Every new transaction was sorted into a category by your rules.",
                         pady=(6, 0))
            buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Go to Home",
                   command=lambda: self.app.show_page("home")).pack(
            side="left", padx=(8 if uncategorized else 0, 0))

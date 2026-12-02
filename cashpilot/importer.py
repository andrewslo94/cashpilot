"""
Importing bank transactions from a CSV file (Feature 2, part 1).

An import has two steps, so the owner can look before anything is saved:
  1. check_file() reads the CSV, checks every row, and sorts the new
     transactions into categories with the business's rules (categorizer.py).
     It saves nothing. It returns an "import report": what can be imported,
     how much was categorized, and what was skipped and why.
  2. save_import() adds the new transactions to the business's
     transactions.csv and records the import in the audit log.

The file format (also in the README):
  - Required columns: date, description, amount. Optional: counterparty, account.
    Column names may use any capitals and extra spaces (" AMOUNT " works).
    Other columns are ignored.
  - amount: positive = money in, negative = money out. "$1,234.56" and the
    accounting style "(45.00)" for a negative amount are accepted.
  - date: YYYY-MM-DD or MM/DD/YYYY.

Problems never crash the program:
  - A problem with the whole file (not found, not a .csv, empty, a required
    column missing) raises ImportFileError, and nothing is imported.
  - A problem with one row (missing or invalid date, blank description,
    missing, non-numeric, or zero amount) skips that row. The report lists it
    with its row number and original values.
  - An exact repeat (same date, description, and amount) of a transaction
    already saved, or of an earlier row in the same file, is skipped and
    counted, so importing the same file twice doesn't count anything twice.

Transactions that no rule matches are saved as "Uncategorized", and the owner
sorts them on the "Review uncategorized" screen.
"""

import csv
import io
import math
import re
from pathlib import Path

from cashpilot import categorizer, storage
from cashpilot.categorizer import UNCATEGORIZED
from cashpilot.ui_helpers import parse_date   # same date formats as typed dates

REQUIRED_COLUMNS = ["date", "description", "amount"]
OPTIONAL_COLUMNS = ["counterparty", "account"]

# Text encodings to try, in order. Most files are UTF-8 ("utf-8-sig" also
# removes the invisible marker Excel adds at the start). Older Windows
# programs save files as "cp1252".
ENCODINGS = ["utf-8-sig", "cp1252"]

# Row problems, in the order they are checked and listed.
MISSING_DATE = "missing date"
INVALID_DATE = "invalid date"
BLANK_DESCRIPTION = "blank description"
MISSING_AMOUNT = "missing amount"
NOT_A_NUMBER = "amount is not a number"
ZERO_AMOUNT = "zero amount"
ROW_PROBLEMS = [MISSING_DATE, INVALID_DATE, BLANK_DESCRIPTION,
                MISSING_AMOUNT, NOT_A_NUMBER, ZERO_AMOUNT]

# A number with commas between groups of three digits, like "1,234.56".
# Anything else with a comma (like the European "1.234,56") is rejected rather
# than guessed at.
THOUSANDS_PATTERN = re.compile(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?")


class ImportFileError(Exception):
    """A problem with the whole file, so nothing can be imported."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def path_from_text(text):
    """
    Turn a typed file location into a Path. It handles what a file dragged
    into the terminal looks like: quotes around it, and "\\ " for each space
    on a Mac. "~" means your home folder.
    """
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
    return Path(text.replace("\\ ", " ")).expanduser()


def clean_column_name(name):
    """Column names ignore capitals and extra spaces: " AMOUNT " -> "amount"."""
    return name.strip().lower()


def parse_amount(text):
    """
    Turn an amount from a bank file into a number rounded to cents.
    "$1,234.56" -> 1234.56, "-45" -> -45.0, "(45.00)" -> -45.0.
    Returns None if it isn't a number.
    """
    cleaned = text.strip().replace("$", "").replace(" ", "")
    is_negative = cleaned.startswith("(") and cleaned.endswith(")")   # accounting style
    if is_negative:
        cleaned = cleaned[1:-1]
    if "," in cleaned:
        if not THOUSANDS_PATTERN.fullmatch(cleaned):
            return None
        cleaned = cleaned.replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return None
    if not math.isfinite(value):          # rejects "inf" and "nan"
        return None
    if is_negative:
        value = -value
    return round(value, 2)


def duplicate_key(transaction):
    """What makes two transactions exact duplicates: same date, description, and amount."""
    return (transaction["date"], transaction["description"], round(transaction["amount"], 2))


# ---------------------------------------------------------------------------
# Reading the file
# ---------------------------------------------------------------------------

def decode_text(raw_bytes):
    """Turn the file's bytes into text, trying each encoding. Returns None if none work."""
    for encoding in ENCODINGS:
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            pass
    return None


def read_file_text(path):
    """Read the whole file as text. Raises ImportFileError for file problems."""
    if not path.exists():
        raise ImportFileError(f"File not found: {path.absolute()}. Check the spelling "
                              "and the folder.")
    if path.is_dir():
        raise ImportFileError(f"{path} is a folder, not a file.")
    if path.suffix.lower() != ".csv":
        raise ImportFileError(f"{path.name} is not a .csv file. In Excel or Numbers, export "
                              "or save your bank data as CSV first.")
    try:
        raw_bytes = path.read_bytes()
    except OSError as error:
        raise ImportFileError(f"Couldn't open {path.name}: {error.strerror}.") from error
    text = decode_text(raw_bytes)
    if text is None or "\x00" in text:     # "\x00" only appears in non-text files
        raise ImportFileError(f"{path.name} doesn't look like a text CSV file. Export it "
                              "from your bank or spreadsheet as CSV and try again.")
    if not text.strip():
        raise ImportFileError(f"{path.name} is empty.")
    return text


def read_rows(text, file_name):
    """
    Split CSV text into rows. Returns a list of (row number, list of cells),
    skipping rows where every cell is blank. Row numbers match the file opened
    in a spreadsheet: the header is row 1.
    """
    reader = csv.reader(io.StringIO(text))
    rows = []
    try:
        for cells in reader:
            if any(cell.strip() for cell in cells):
                rows.append((reader.line_num, cells))
    except csv.Error as error:
        raise ImportFileError(f"{file_name} couldn't be read as a CSV file ({error}).") from error
    return rows


def find_columns(header, file_name):
    """
    Match the header row to CashPilot's column names. Returns
    ({column name: position in the row}, [names of ignored columns]).
    Raises ImportFileError if a required column is missing or a name appears twice.
    """
    positions = {}
    ignored = []
    for position, raw_name in enumerate(header):
        name = clean_column_name(raw_name)
        if name in REQUIRED_COLUMNS or name in OPTIONAL_COLUMNS:
            if name in positions:
                raise ImportFileError(f"{file_name} has more than one '{name}' column, so "
                                      "CashPilot can't tell which one to use.")
            positions[name] = position
        elif name:
            ignored.append(raw_name.strip())

    missing = [name for name in REQUIRED_COLUMNS if name not in positions]
    if missing:
        found = ", ".join(cell.strip() for cell in header if cell.strip())
        raise ImportFileError(
            f"{file_name} is missing the required column(s): {', '.join(missing)}. "
            f"The first row should hold the column names, but it has: {found}. "
            "Required: date, description, amount. Optional: counterparty, account.")
    return positions, ignored


def row_values(cells, positions):
    """Pick one row's original text by column name. Missing cells count as blank."""
    values = {}
    for name in REQUIRED_COLUMNS + OPTIONAL_COLUMNS:
        position = positions.get(name)
        if position is not None and position < len(cells):
            values[name] = cells[position]
        else:
            values[name] = ""
    return values


def check_row(values):
    """
    Check one row (a dictionary of column name -> original text).
    Returns (transaction, []) if the row is fine, or (None, list of problems).
    """
    problems = []

    date_text = values["date"].strip()
    date = parse_date(date_text) if date_text else None
    if not date_text:
        problems.append(MISSING_DATE)
    elif date is None:
        problems.append(INVALID_DATE)

    description = values["description"].strip()
    if not description:
        problems.append(BLANK_DESCRIPTION)

    amount_text = values["amount"].strip()
    amount = parse_amount(amount_text) if amount_text else None
    if not amount_text:
        problems.append(MISSING_AMOUNT)
    elif amount is None:
        problems.append(NOT_A_NUMBER)
    elif amount == 0:
        problems.append(ZERO_AMOUNT)

    if problems:
        return None, problems
    transaction = {
        "date": date,
        "description": description,
        "amount": amount,
        "counterparty": values["counterparty"].strip(),
        "account": values["account"].strip(),
        "category": UNCATEGORIZED,
    }
    return transaction, []


# ---------------------------------------------------------------------------
# The two import steps
# ---------------------------------------------------------------------------

def check_file(path, existing_transactions, rules=None):
    """
    Read a bank CSV, check every row, and categorize the new transactions.
    Saves nothing.

    `existing_transactions` are the business's saved transactions, used to
    skip duplicates. `rules` are the category rules to use, in order (from
    categorizer.all_rules); with no rules, every transaction stays Uncategorized.
    Returns the import report, a dictionary with:
      file_name, rows_read, transactions (the new ones, ready to save),
      categorized and uncategorized (how many of them),
      problem_rows (each with "row", "problems", and original "values"),
      problem_counts ({problem: number of rows}), duplicates, skipped,
      ignored_columns, first_date, last_date, total_in, total_out.
    Raises ImportFileError if the file as a whole can't be imported.
    """
    path = Path(path)
    rows = read_rows(read_file_text(path), path.name)
    if not rows:
        raise ImportFileError(f"{path.name} is empty.")
    _header_number, header = rows[0]
    positions, ignored = find_columns(header, path.name)
    data_rows = rows[1:]
    if not data_rows:
        raise ImportFileError(f"{path.name} has column names but no transactions.")

    seen = {duplicate_key(transaction) for transaction in existing_transactions}
    transactions = []
    problem_rows = []
    duplicates = 0
    for row_number, cells in data_rows:
        values = row_values(cells, positions)
        transaction, problems = check_row(values)
        if problems:
            problem_rows.append({"row": row_number, "problems": problems, "values": values})
        elif duplicate_key(transaction) in seen:
            duplicates += 1
        else:
            seen.add(duplicate_key(transaction))
            transactions.append(transaction)
    categorized = categorizer.categorize(transactions, rules or [])

    # How many rows had each problem (a row with two problems counts under both).
    counts = {problem: 0 for problem in ROW_PROBLEMS}
    for problem_row in problem_rows:
        for problem in problem_row["problems"]:
            counts[problem] += 1
    problem_counts = {problem: count for problem, count in counts.items() if count > 0}

    dates = [transaction["date"] for transaction in transactions]
    return {
        "file_name": path.name,
        "rows_read": len(data_rows),
        "transactions": transactions,
        "categorized": categorized,
        "uncategorized": len(transactions) - categorized,
        "problem_rows": problem_rows,
        "problem_counts": problem_counts,
        "duplicates": duplicates,
        "skipped": len(problem_rows) + duplicates,
        "ignored_columns": ignored,
        "first_date": min(dates) if dates else None,
        "last_date": max(dates) if dates else None,
        "total_in": sum(t["amount"] for t in transactions if t["amount"] > 0),
        "total_out": -sum(t["amount"] for t in transactions if t["amount"] < 0),
    }


def describe_import(report):
    """One-line description of an import, for the audit log."""
    text = (f"Imported {len(report['transactions']):,} of {report['rows_read']:,} rows from "
            f"{report['file_name']} ({report['first_date']} to {report['last_date']})")
    if report["skipped"]:
        text += (f"; skipped {report['skipped']:,} (with problems: "
                 f"{len(report['problem_rows']):,}, duplicates: {report['duplicates']:,})")
    return text


def save_import(folder, report):
    """
    Add a checked file's new transactions to the business's saved transactions
    and record the import in the audit log. Transactions are kept in date
    order. Returns how many were added (0 means nothing was saved or logged).
    """
    new_transactions = report["transactions"]
    if not new_transactions:
        return 0
    combined = storage.load_transactions(folder) + new_transactions
    # Sort by date. Transactions on the same date keep their original order.
    combined.sort(key=lambda transaction: transaction["date"])
    storage.save_transactions(folder, combined)
    storage.append_audit(folder, "import", describe_import(report))
    return len(new_transactions)

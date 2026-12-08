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
  - Required columns: date, description, and amount. Optional: counterparty
    (the customer or vendor) and account. Other columns are ignored.
  - Column names may use any capitals, spaces, and punctuation (" AMOUNT " and
    "Amount ($)" both work), and common bank names are recognized too, like
    "Posting Date", "Memo", or "Payee" (COLUMN_NAMES below).
  - Instead of one amount column, a file may have separate money in and money
    out columns, like many banks' "Credit" and "Debit" or "Deposits" and
    "Withdrawals". The amount is then money in minus money out.
  - amount: positive = money in, negative = money out. "$1,234.56" and the
    accounting style "(45.00)" for a negative amount are accepted. Some files
    (often credit cards) show money going out as positive numbers instead;
    check_file(money_out_positive=True) flips the signs for those.
  - date: YYYY-MM-DD or MM/DD/YYYY.
  - If the names can't be matched automatically, the owner can choose which
    column holds what (check_file's `columns`); the windowed app does this.
  - example_rows() and write_example_file() give an example of a good file,
    taken from the sample coffee shop's data, for the windowed app to show.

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

# What CashPilot reads from each row. A file needs date, description, and
# either "amount" or one or both of "money_in" and "money_out".
FIELDS = ["date", "description", "amount", "money_in", "money_out", "counterparty", "account"]

# How each field is shown to the owner when matching columns.
FIELD_LABELS = {
    "date": "Date",
    "description": "Description",
    "amount": "Amount (money in +, money out -)",
    "money_in": "Money in (credits, deposits)",
    "money_out": "Money out (debits, withdrawals)",
    "counterparty": "Customer or vendor name (optional)",
    "account": "Account (optional)",
}

# Column names recognized for each field, after clean_column_name(). When a
# file has more than one of them, the one earlier in the list is used. No
# name appears under two fields (a test checks this).
COLUMN_NAMES = {
    "date": ["date", "transaction date", "trans date", "posted date", "posting date",
             "post date", "value date", "booking date"],
    "description": ["description", "transaction description", "memo", "memo description",
                    "narrative", "transaction details"],
    "amount": ["amount", "transaction amount", "amount usd", "net amount"],
    "money_in": ["money in", "credit", "credits", "credit amount", "deposit", "deposits",
                 "deposit amount", "paid in"],
    "money_out": ["money out", "debit", "debits", "debit amount", "withdrawal", "withdrawals",
                  "withdrawal amount", "paid out"],
    "counterparty": ["counterparty", "payee", "payer", "payee payer", "name", "merchant",
                     "vendor", "customer"],
    "account": ["account", "account name", "account number", "account no"],
}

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

# The example of a good file, shown on the windowed app's import page and
# saved by its "Save an example file" button: the first rows of the sample
# coffee shop's file (SIMULATED data), keeping the columns most owners need.
# Taking them from the sample file means the example is never made up, and it
# always imports cleanly (a test checks this).
EXAMPLE_SOURCE = storage.SAMPLE_DATA_DIR / "riverbend_coffee_transactions.csv"
EXAMPLE_COLUMNS = ["date", "description", "amount", "counterparty"]
EXAMPLE_ROW_COUNT = 8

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
    """
    Column names ignore capitals, spaces, and punctuation:
    " AMOUNT " -> "amount", "Trans. Date" -> "trans date", "Amount ($)" -> "amount".
    """
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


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


def read_preview(path, count=3):
    """
    The file's column names and its first few rows, so the owner can see
    what each column holds before choosing. Returns (header, rows), where
    each row is a list of cells. Raises ImportFileError for file problems.
    """
    path = Path(path)
    rows = read_rows(read_file_text(path), path.name)
    if not rows:
        raise ImportFileError(f"{path.name} is empty.")
    return [cell.strip() for cell in rows[0][1]], [cells for _number, cells in rows[1:count + 1]]


def example_rows(source=EXAMPLE_SOURCE, count=EXAMPLE_ROW_COUNT):
    """
    An example of a file CashPilot can import, as (column names, rows): the
    first `count` rows of the sample coffee shop's file, with only the
    EXAMPLE_COLUMNS. Raises ImportFileError if that file can't be read or
    doesn't have those columns.
    """
    header, rows = read_preview(source, count)
    missing = [name for name in EXAMPLE_COLUMNS if name not in header]
    if missing:
        raise ImportFileError(f"{Path(source).name} has no '{missing[0]}' column.")
    positions = [header.index(name) for name in EXAMPLE_COLUMNS]
    return list(EXAMPLE_COLUMNS), [[cells[position].strip() if position < len(cells) else ""
                                    for position in positions] for cells in rows]


def write_example_file(destination, source=EXAMPLE_SOURCE, count=EXAMPLE_ROW_COUNT):
    """
    Save the example (example_rows) as a CSV file at `destination`, for the
    owner to open in Excel or Numbers: to see the layout, or to replace the
    rows with their own transactions. Returns the number of example rows.
    Raises ImportFileError if the sample file can't be read, and OSError if
    the new file can't be written (for example, a folder without permission).
    """
    header, rows = example_rows(source, count)
    with open(destination, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)
    return len(rows)


def guess_columns(header):
    """
    Match a file's column names to CashPilot's fields using COLUMN_NAMES.
    Returns ({field: column position}, {field: name found in more than one
    column}). A file with an amount column doesn't use money in / money out.
    """
    names = [clean_column_name(cell) for cell in header]
    positions = {}
    repeated = {}
    for field, known_names in COLUMN_NAMES.items():
        for known in known_names:                 # earlier names in the list win
            found = [position for position, name in enumerate(names) if name == known]
            if found:
                positions[field] = found[0]
                if len(found) > 1:
                    repeated[field] = known
                break
    if "amount" in positions:
        for field in ("money_in", "money_out"):
            positions.pop(field, None)
            repeated.pop(field, None)
    return positions, repeated


def column_problems(columns, column_count):
    """
    Problems with a choice of columns ({field: position}), as a list of
    plain messages. An empty list means the choice can be used.
    """
    problems = []
    if "date" not in columns:
        problems.append("Choose the column that holds the date.")
    if "description" not in columns:
        problems.append("Choose the column that holds the description.")
    has_amount = "amount" in columns
    has_in_out = "money_in" in columns or "money_out" in columns
    if not has_amount and not has_in_out:
        problems.append("Choose an Amount column, or Money in and Money out columns.")
    elif has_amount and has_in_out:
        problems.append("Choose either one Amount column or Money in and Money out columns, "
                        "not both.")
    positions = list(columns.values())
    if len(set(positions)) < len(positions):
        problems.append("Each column can only be used once.")
    if any(not 0 <= position < column_count for position in positions):
        problems.append("A chosen column isn't in this file.")
    return problems


def automatic_columns(header, file_name):
    """
    The columns to use when the owner hasn't chosen them: matched by name.
    Raises ImportFileError if a required column is missing or a name appears twice.
    """
    positions, repeated = guess_columns(header)
    if repeated:
        name = list(repeated.values())[0]
        raise ImportFileError(f"{file_name} has more than one '{name}' column, so "
                              "CashPilot can't tell which one to use.")
    missing = [field for field in ("date", "description") if field not in positions]
    if not {"amount", "money_in", "money_out"} & set(positions):
        missing.append("amount")
    if missing:
        found = ", ".join(cell.strip() for cell in header if cell.strip())
        raise ImportFileError(
            f"{file_name} is missing the required column(s): {', '.join(missing)}. "
            f"The first row should hold the column names, but it has: {found}. "
            "Required: date, description, and amount (or separate money in and money out "
            "columns, like Credit and Debit). Optional: counterparty, account. In the windowed "
            "app (python app.py), you can choose which column holds what.")
    return positions


def row_values(cells, positions):
    """
    Pick one row's original text for each field. Missing cells count as
    blank. For a file with money in / money out columns, "amount" shows both
    (like "in (blank), out 45.00"), so a skipped row's report shows them.
    """
    values = {}
    for field in FIELDS:
        position = positions.get(field)
        values[field] = cells[position] if position is not None and position < len(cells) else ""
    if "amount" not in positions:
        values["amount"] = (f"in {values['money_in'].strip() or '(blank)'}, "
                            f"out {values['money_out'].strip() or '(blank)'}")
    return values


def single_amount(text, money_out_positive):
    """Read one amount column. Returns (amount, None) or (None, the problem)."""
    text = text.strip()
    if not text:
        return None, MISSING_AMOUNT
    amount = parse_amount(text)
    if amount is None:
        return None, NOT_A_NUMBER
    if amount == 0:
        return None, ZERO_AMOUNT
    return (-amount if money_out_positive else amount), None


def in_out_amount(in_text, out_text):
    """
    Read money in and money out columns: amount = money in - money out. The
    signs in these columns are ignored ("-45.00" in a Debit column is 45 out).
    Returns (amount, None) or (None, the problem).
    """
    in_text, out_text = in_text.strip(), out_text.strip()
    if not in_text and not out_text:
        return None, MISSING_AMOUNT
    money_in = parse_amount(in_text) if in_text else 0.0
    money_out = parse_amount(out_text) if out_text else 0.0
    if money_in is None or money_out is None:
        return None, NOT_A_NUMBER
    amount = round(abs(money_in) - abs(money_out), 2)
    if amount == 0:
        return None, ZERO_AMOUNT
    return amount, None


def check_row(values, in_out_columns=False, money_out_positive=False):
    """
    Check one row (a dictionary of field -> original text).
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

    if in_out_columns:
        amount, problem = in_out_amount(values["money_in"], values["money_out"])
    else:
        amount, problem = single_amount(values["amount"], money_out_positive)
    if problem:
        problems.append(problem)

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

def check_file(path, existing_transactions, rules=None, columns=None, money_out_positive=False):
    """
    Read a bank CSV, check every row, and categorize the new transactions.
    Saves nothing.

    `existing_transactions` are the business's saved transactions, used to
    skip duplicates. `rules` are the category rules to use, in order (from
    categorizer.all_rules); with no rules, every transaction stays Uncategorized.
    `columns` is the owner's choice of columns ({field: position}); without
    it, columns are matched by name. `money_out_positive` flips the signs of
    an amount column for files that show money going out as positive numbers.
    Returns the import report, a dictionary with:
      file_name, rows_read, transactions (the new ones, ready to save),
      categorized and uncategorized (how many of them),
      problem_rows (each with "row", "problems", and original "values"),
      problem_counts ({problem: number of rows}), duplicates, skipped,
      ignored_columns, columns ({field: column name used}), columns_chosen
      (True if the owner chose them), money_out_positive, first_date,
      last_date, total_in, total_out.
    Raises ImportFileError if the file as a whole can't be imported.
    """
    path = Path(path)
    rows = read_rows(read_file_text(path), path.name)
    if not rows:
        raise ImportFileError(f"{path.name} is empty.")
    _header_number, header = rows[0]
    if columns is None:
        positions = automatic_columns(header, path.name)
    else:
        problems = column_problems(columns, len(header))
        if problems:
            raise ImportFileError(" ".join(problems))
        positions = dict(columns)
    in_out_columns = "amount" not in positions
    used = set(positions.values())
    ignored = [name.strip() for position, name in enumerate(header)
               if position not in used and name.strip()]
    data_rows = rows[1:]
    if not data_rows:
        raise ImportFileError(f"{path.name} has column names but no transactions.")

    seen = {duplicate_key(transaction) for transaction in existing_transactions}
    transactions = []
    problem_rows = []
    duplicates = 0
    for row_number, cells in data_rows:
        values = row_values(cells, positions)
        transaction, problems = check_row(values, in_out_columns, money_out_positive)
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
        "columns": {field: header[position].strip() for field, position in positions.items()},
        "columns_chosen": columns is not None,
        "money_out_positive": money_out_positive,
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
    if report.get("columns_chosen"):
        chosen = ", ".join(f"{field} = {name}" for field, name in report["columns"].items())
        text += f"; columns chosen: {chosen}"
    if report.get("money_out_positive"):
        text += "; money out was shown as positive in the file"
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

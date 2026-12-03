"""
Storage: where CashPilot keeps its files, and how it reads and writes them.

Each business has its own folder, businesses/<slug>/ (spec section 7). It
holds profile.json, budget.json, transactions.csv, rules.json, flag_reviews.json,
decisions.json, scenarios.json, audit_log.csv, and the reports folder.

This module only handles files. It never asks the user anything or prints
anything, so it can be tested on its own.
"""

import csv
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Where things live
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
SAMPLE_DATA_DIR = PROJECT_ROOT / "sample_data"
SAMPLE_PROFILES_DIR = SAMPLE_DATA_DIR / "sample_profiles"
BUSINESSES_DIR = PROJECT_ROOT / "businesses"

# File names inside each business folder
PROFILE_FILE = "profile.json"
BUDGET_FILE = "budget.json"
TRANSACTIONS_FILE = "transactions.csv"
RULES_FILE = "rules.json"
FLAG_REVIEWS_FILE = "flag_reviews.json"
DECISIONS_FILE = "decisions.json"
SCENARIOS_FILE = "scenarios.json"
AUDIT_LOG_FILE = "audit_log.csv"
REPORTS_FOLDER = "reports"

# The columns of a business's saved transactions.csv (cleaned by the importer).
TRANSACTION_COLUMNS = ["date", "description", "amount", "counterparty", "account", "category"]

# The audit log's columns, and every action it may record (spec section 4,
# plus "business_created" and "category_assigned").
AUDIT_COLUMNS = ["timestamp", "action", "details"]
AUDIT_ACTIONS = [
    "business_created", "import", "rule_created", "category_assigned", "budget_saved",
    "flag_reviewed", "decision_saved", "scenario_saved", "report_generated",
    "settings_changed",
]


class StorageError(Exception):
    """A file problem CashPilot expects and can explain, such as a damaged file."""


# ---------------------------------------------------------------------------
# JSON files
# ---------------------------------------------------------------------------

def read_json(path, default=None):
    """
    Read a JSON file and return its contents.

    If the file doesn't exist, returns `default`. Raises StorageError if the
    file exists but can't be read or isn't valid JSON.
    """
    path = Path(path)
    if not path.exists():
        return default
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as error:
        raise StorageError(f"{path.name} is damaged and can't be read "
                           f"(problem on line {error.lineno}).") from error
    except OSError as error:
        raise StorageError(f"Couldn't open {path.name}: {error.strerror}.") from error


def write_json(path, data):
    """
    Save data to a JSON file.

    The data goes into a temporary file first, which then replaces the real
    file in one step. If the program stops halfway, the old file is still intact.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")
    try:
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
            file.write("\n")
        temp_path.replace(path)
    except OSError as error:
        raise StorageError(f"Couldn't save {path.name}: {error.strerror}.") from error


def load_config(config_path=CONFIG_PATH):
    """Read the global default settings from config.json."""
    config = read_json(config_path)
    if not isinstance(config, dict):
        raise StorageError("config.json is missing or not in the expected format. "
                           "It belongs in the main CashPilot folder.")
    return config


# ---------------------------------------------------------------------------
# Business folders
# ---------------------------------------------------------------------------

def slugify(name):
    """
    Turn a business name into a safe folder name: lowercase letters, numbers,
    and underscores. Example: "Riverbend Coffee Co." becomes "riverbend_coffee_co".
    """
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def business_folder(slug, businesses_dir=BUSINESSES_DIR):
    """Return the folder path for a business."""
    return Path(businesses_dir) / slug


def list_businesses(businesses_dir=BUSINESSES_DIR):
    """
    Return every saved business as a list of dictionaries with "slug",
    "business_name", "is_sample", and "readable", sorted by name.

    A folder whose profile.json is damaged is still listed (readable=False),
    so the user sees it and gets a clear message if they try to open it.
    """
    businesses_dir = Path(businesses_dir)
    if not businesses_dir.exists():
        return []
    found = []
    for folder in businesses_dir.iterdir():
        if not (folder / PROFILE_FILE).exists():
            continue
        try:
            profile = read_json(folder / PROFILE_FILE)
        except StorageError:
            profile = None
        if isinstance(profile, dict) and isinstance(profile.get("business_name"), str):
            found.append({"slug": folder.name, "business_name": profile["business_name"],
                          "is_sample": bool(profile.get("is_sample")), "readable": True})
        else:
            found.append({"slug": folder.name, "business_name": f"{folder.name} (can't read profile)",
                          "is_sample": False, "readable": False})
    return sorted(found, key=lambda business: business["business_name"].lower())


def delete_business_folder(folder, businesses_dir=BUSINESSES_DIR):
    """
    Delete one business's folder and everything in it.

    As a safety check, refuses to delete anything that isn't directly inside
    the businesses folder.
    """
    folder = Path(folder).resolve()
    if folder.parent != Path(businesses_dir).resolve() or not folder.is_dir():
        raise StorageError("CashPilot only deletes business folders inside the businesses folder.")
    shutil.rmtree(folder)


# ---------------------------------------------------------------------------
# Saved transactions (one CSV file per business)
# ---------------------------------------------------------------------------

def load_transactions(folder):
    """
    Return a business's saved transactions as a list of dictionaries, one per
    transaction, with the keys in TRANSACTION_COLUMNS. Each amount is a number
    (positive = money in, negative = money out). Returns [] if none are saved yet.

    Raises StorageError if the file is damaged (for example, after being
    edited by hand), so later calculations never use bad numbers.
    """
    path = Path(folder) / TRANSACTIONS_FILE
    if not path.exists():
        return []
    try:
        with open(path, encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            rows = list(reader)
            columns = reader.fieldnames or []
    except (OSError, csv.Error, UnicodeDecodeError) as error:
        raise StorageError(f"Couldn't read {TRANSACTIONS_FILE}: {error}.") from error

    missing = [column for column in TRANSACTION_COLUMNS if column not in columns]
    if missing:
        raise StorageError(f"{TRANSACTIONS_FILE} is damaged: it has no "
                           f"{', '.join(missing)} column.")
    transactions = []
    for row_number, row in enumerate(rows, start=2):     # row 1 is the header
        try:
            datetime.strptime(row["date"] or "", "%Y-%m-%d")
            amount = float(row["amount"])
        except (TypeError, ValueError):
            raise StorageError(f"{TRANSACTIONS_FILE} is damaged: row {row_number} has an "
                               f"invalid date or amount. Fix that row in {path}") from None
        # "or ''" turns a missing value (None) into blank text.
        transaction = {column: row[column] or "" for column in TRANSACTION_COLUMNS}
        transaction["amount"] = amount
        transactions.append(transaction)
    return transactions


def save_transactions(folder, transactions):
    """
    Save a business's complete list of transactions to transactions.csv,
    replacing the old file. Amounts are written with 2 decimals.

    Like write_json, it writes a temporary file first, so a crash can't leave
    a half-written file.
    """
    path = Path(folder) / TRANSACTIONS_FILE
    temp_path = path.with_name(path.name + ".tmp")
    try:
        with open(temp_path, "w", encoding="utf-8", newline="") as file:
            # extrasaction="ignore": any extra keys a transaction has are not saved.
            writer = csv.DictWriter(file, fieldnames=TRANSACTION_COLUMNS,
                                    extrasaction="ignore", lineterminator="\n")
            writer.writeheader()
            for transaction in transactions:
                row = dict(transaction)
                row["amount"] = f"{transaction['amount']:.2f}"
                writer.writerow(row)
        temp_path.replace(path)
    except OSError as error:
        raise StorageError(f"Couldn't save {TRANSACTIONS_FILE}: {error.strerror}.") from error


# ---------------------------------------------------------------------------
# Audit log (one CSV file per business)
# ---------------------------------------------------------------------------

def append_audit(folder, action, details, now=None):
    """
    Add one row to a business's audit log: when it happened, what kind of
    action it was, and the details. `now` lets tests use a fixed time.
    """
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    timestamp = (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    path = Path(folder) / AUDIT_LOG_FILE
    is_new_file = not path.exists()
    try:
        with open(path, "a", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            if is_new_file:
                writer.writerow(AUDIT_COLUMNS)
            writer.writerow([timestamp, action, details])
    except OSError as error:
        raise StorageError(f"Couldn't write to the activity history: {error.strerror}.") from error


def read_audit_log(folder):
    """Return the audit log as a list of dictionaries, oldest first ([] if none yet)."""
    path = Path(folder) / AUDIT_LOG_FILE
    if not path.exists():
        return []
    try:
        with open(path, encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))
    except (OSError, csv.Error) as error:
        raise StorageError(f"Couldn't read the activity history: {error}.") from error

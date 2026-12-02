"""
Business profiles, industry templates, and settings (Feature 1).

A profile is a plain dictionary saved as profile.json in the business's folder.
Its format is in CLAUDE.md section 15.1, item 12. This module can:
  - list and load the industry templates
  - build and check new profiles (every value is validated)
  - create a business, open it, or load one of the sample businesses
    (with its budget and transactions)
  - work out the settings to use (config.json defaults + the business's overrides)
  - change profile values and loans, recording each change in the audit log

Problems the user can fix (a bad value, a name already in use) raise
ProfileError, which lists every problem in plain English.
"""

import copy
import math
import shutil
from datetime import datetime
from pathlib import Path

from cashpilot import categorizer, importer, storage

# The sample businesses, in the order the menu shows them.
SAMPLE_SLUGS = ["riverbend_coffee", "nimbus_labs", "brightpath_agency"]

# Profile values the user may change later in Settings: field -> label.
EDITABLE_FIELDS = {
    "business_name": "Business name",
    "opening_cash": "Opening cash balance",
    "opening_cash_date": "Opening cash date",
    "target_gross_margin_pct": "Target gross margin (%)",
    "target_net_margin_pct": "Target net margin (%)",
}

# Every setting in config.json: key -> (label, "int" or "float", lowest, highest).
# A business can override any of them in its profile's "settings".
SETTING_RULES = {
    "forecast_lookback_months": ("Forecast lookback (months)", "int", 1, 12),
    "forecast_horizon_months": ("Forecast horizon (months)", "int", 1, 36),
    "monthly_growth_rate": ("Monthly revenue growth (decimal: 0.02 = 2%)", "float", -0.5, 0.5),
    "min_cash_cushion_months": ("Minimum cash cushion (months of expenses)", "float", 0, 24),
    "budget_overrun_pct": ("Budget overrun alert (%)", "float", 0, 100),
    "revenue_shortfall_pct": ("Revenue shortfall alert (%)", "float", 0, 100),
    "spike_pct": ("Spending spike alert (% above 3-month average)", "float", 0, 1000),
    "spike_min_dollars": ("Spending spike minimum increase ($)", "float", 0, 1_000_000),
    "duplicate_window_days": ("Duplicate payment window (days)", "int", 0, 31),
    "large_payment_threshold": ("Large payment / approval threshold ($)", "float", 1, 1_000_000_000),
    "customer_concentration_warning_pct": ("Customer concentration warning (%)", "float", 0, 100),
    "customer_concentration_critical_pct": ("Customer concentration critical (%)", "float", 0, 100),
    "vendor_concentration_pct": ("Vendor concentration alert (%)", "float", 0, 100),
    "min_dscr": ("Minimum debt coverage ratio (DSCR)", "float", 0, 10),
    "max_loan_payment_pct_of_inflow": ("Max loan payment (% of monthly operating inflow)",
                                       "float", 0, 100),
    "max_payback_months": ("Max payback period (months)", "int", 1, 600),
    "default_discount_rate": ("Discount rate for decisions (% per year)", "float", 0, 100),
    "payroll_burden_pct": ("Payroll burden for new hires (%)", "float", 0, 100),
    "uncategorized_outflow_pct": ("Uncategorized spending alert (%)", "float", 0, 100),
    "runway_critical_months": ("Runway critical below (months)", "float", 0, 60),
    "runway_warning_months": ("Runway warning below (months)", "float", 0, 60),
}


class ProfileError(Exception):
    """One or more problems the user can fix. `problems` is a list of messages."""

    def __init__(self, problems):
        if isinstance(problems, str):
            problems = [problems]
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


# ---------------------------------------------------------------------------
# Small checks
# ---------------------------------------------------------------------------

def is_number(value):
    """True for a real int or float (not True/False, not infinity or NaN)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def is_whole_number(value):
    """True for a number with nothing after the decimal point, like 12 or 12.0."""
    return is_number(value) and value == int(value)


def plain(value):
    """Write a value simply for the audit log: 60.0 -> "60", 7.5 -> "7.5"."""
    if is_number(value) and value == int(value):
        return str(int(value))
    return str(value)


def is_valid_date(text):
    """True if text is a real calendar date written YYYY-MM-DD."""
    if not isinstance(text, str):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Industry templates
# ---------------------------------------------------------------------------

def list_templates(templates_dir=storage.TEMPLATES_DIR):
    """
    Return the available templates as dictionaries with "template_id",
    "name", and "description". The general template comes last because it's
    the fallback.
    """
    templates = []
    for path in Path(templates_dir).glob("*.json"):
        template = storage.read_json(path)
        templates.append({"template_id": template["template_id"], "name": template["name"],
                          "description": template["description"]})
    templates.sort(key=lambda t: (t["template_id"] == "general_small_business", t["name"].lower()))
    return templates


def load_template(template_id, templates_dir=storage.TEMPLATES_DIR):
    """Return one full template (categories, rules, targets, KPIs)."""
    template = storage.read_json(Path(templates_dir) / f"{template_id}.json")
    if template is None:
        raise ProfileError(f"There is no industry template called '{template_id}'.")
    return template


# ---------------------------------------------------------------------------
# Checking profiles, loans, and settings
# ---------------------------------------------------------------------------

def find_loan_problems(loan):
    """Return a list of problems with one loan ([] if it's fine)."""
    if not isinstance(loan, dict):
        return ["must be a set of loan details."]
    problems = []
    name = loan.get("name")
    if not isinstance(name, str) or not name.strip():
        problems.append("name can't be blank.")
    balance = loan.get("balance")
    if not is_number(balance) or balance <= 0:
        problems.append("balance must be more than $0.")
    rate = loan.get("annual_rate_pct")
    if not is_number(rate) or not 0 <= rate <= 100:
        problems.append("annual interest rate must be from 0 to 100 (%).")
    payment = loan.get("monthly_payment")
    if not is_number(payment) or payment <= 0:
        problems.append("monthly payment must be more than $0.")
    elif is_number(balance) and is_number(rate) and payment <= balance * rate / 100 / 12:
        problems.append("monthly payment doesn't cover the monthly interest, "
                        "so the loan would never be paid off.")
    months = loan.get("remaining_months")
    if not is_whole_number(months) or not 1 <= months <= 600:
        problems.append("remaining months must be a whole number from 1 to 600.")
    if not isinstance(loan.get("is_variable"), bool):
        problems.append("variable rate must be yes or no.")
    return problems


def find_setting_problems(settings):
    """
    Check setting values against SETTING_RULES. Works for config.json and for
    a business's own overrides. Returns a list of problems ([] if all fine).
    """
    problems = []
    for key, value in settings.items():
        if key not in SETTING_RULES:
            problems.append(f"Unknown setting '{key}'.")
            continue
        label, kind, lowest, highest = SETTING_RULES[key]
        right_kind = is_whole_number(value) if kind == "int" else is_number(value)
        if not right_kind or not lowest <= value <= highest:
            kind_text = "a whole number" if kind == "int" else "a number"
            problems.append(f"{label} must be {kind_text} from {lowest:,} to {highest:,}.")
    return problems


def find_profile_problems(profile):
    """Return a list of every problem in a profile ([] if it's valid)."""
    if not isinstance(profile, dict):
        return ["The profile is not in the expected format."]
    problems = []

    name = profile.get("business_name")
    if not isinstance(name, str) or not name.strip():
        problems.append("Business name can't be blank.")
    elif not storage.slugify(name):
        problems.append("Business name needs at least one letter or number.")

    slug = profile.get("slug")
    if not isinstance(slug, str) or not slug or storage.slugify(slug) != slug:
        problems.append("The business's folder name (slug) is missing or invalid.")

    template_id = profile.get("template_id")
    if not isinstance(template_id, str) or not template_id:
        problems.append("Industry template is missing.")

    cash = profile.get("opening_cash")
    if not is_number(cash) or cash < 0:
        problems.append("Opening cash must be a number, $0 or more.")
    if not is_valid_date(profile.get("opening_cash_date")):
        problems.append("Opening cash date must be a real date written YYYY-MM-DD.")

    for key, label in (("target_gross_margin_pct", "Target gross margin"),
                       ("target_net_margin_pct", "Target net margin")):
        value = profile.get(key)
        if not is_number(value) or not 0 <= value <= 100:
            problems.append(f"{label} must be a percentage from 0 to 100.")

    loans = profile.get("loans")
    if not isinstance(loans, list):
        problems.append("Loans must be a list.")
    else:
        for number, loan in enumerate(loans, start=1):
            problems += [f"Loan {number}: {problem}" for problem in find_loan_problems(loan)]

    settings = profile.get("settings")
    if not isinstance(settings, dict):
        problems.append("Settings must be a set of name/value pairs.")
    else:
        problems += find_setting_problems(settings)
    return problems


def check_profile(profile):
    """Raise ProfileError listing every problem, or do nothing if the profile is valid."""
    problems = find_profile_problems(profile)
    if problems:
        raise ProfileError(problems)


def effective_settings(profile, config):
    """
    Return the settings CashPilot should use for this business: the config.json
    defaults, with any of the business's own overrides replacing them.
    """
    settings = dict(config)
    settings.update(profile.get("settings", {}))
    problems = find_setting_problems(settings)
    for key in SETTING_RULES:
        if key not in settings:
            problems.append(f"Setting '{key}' is missing from config.json.")
    if not problems:
        if settings["runway_warning_months"] < settings["runway_critical_months"]:
            problems.append("Runway warning level must be at least the critical level.")
        if (settings["customer_concentration_critical_pct"]
                < settings["customer_concentration_warning_pct"]):
            problems.append("Customer concentration critical level must be at least the "
                            "warning level.")
    if problems:
        raise ProfileError(problems)
    return settings


# ---------------------------------------------------------------------------
# Building, saving, and loading profiles
# ---------------------------------------------------------------------------

def new_loan(name, balance, annual_rate_pct, monthly_payment, remaining_months,
             is_variable=False):
    """Build a loan dictionary. Raises ProfileError if any value is invalid."""
    loan = {
        "name": name.strip() if isinstance(name, str) else name,
        "balance": balance,
        "annual_rate_pct": annual_rate_pct,
        "monthly_payment": monthly_payment,
        "remaining_months": remaining_months,
        "is_variable": is_variable,
    }
    problems = find_loan_problems(loan)
    if problems:
        raise ProfileError([f"Loan: {problem}" for problem in problems])
    return loan


def new_profile(business_name, template_id, opening_cash, opening_cash_date,
                target_gross_margin_pct=None, target_net_margin_pct=None,
                settings=None, loans=None, templates_dir=storage.TEMPLATES_DIR):
    """
    Build a new profile dictionary. Margin targets default to the template's.
    Raises ProfileError listing every problem if any value is invalid.
    """
    template = load_template(template_id, templates_dir)
    targets = template["default_targets"]
    name = business_name.strip() if isinstance(business_name, str) else business_name
    profile = {
        "business_name": name,
        "slug": storage.slugify(name) if isinstance(name, str) else "",
        "template_id": template_id,
        "is_sample": False,
        "opening_cash": opening_cash,
        "opening_cash_date": opening_cash_date,
        "target_gross_margin_pct": (targets["target_gross_margin_pct"]
                                    if target_gross_margin_pct is None
                                    else target_gross_margin_pct),
        "target_net_margin_pct": (targets["target_net_margin_pct"]
                                  if target_net_margin_pct is None
                                  else target_net_margin_pct),
        "loans": list(loans or []),
        "settings": dict(settings or {}),
    }
    check_profile(profile)
    return profile


def save_profile(folder, profile):
    """Check a profile and save it as profile.json in the business's folder."""
    check_profile(profile)
    storage.write_json(Path(folder) / storage.PROFILE_FILE, profile)


def load_profile(folder):
    """Read and check a business's profile.json."""
    profile = storage.read_json(Path(folder) / storage.PROFILE_FILE)
    if profile is None:
        raise ProfileError("This business has no profile.json file.")
    check_profile(profile)
    return profile


# ---------------------------------------------------------------------------
# Creating businesses and loading samples
# ---------------------------------------------------------------------------

def name_problem(name, businesses_dir=storage.BUSINESSES_DIR, own_slug=None):
    """
    Return a message if this name can't be used, or None if it's fine.
    `own_slug` lets a business keep its own name when it's renamed.
    """
    if not isinstance(name, str) or not name.strip():
        return "Business name can't be blank."
    slug = storage.slugify(name)
    if not slug:
        return "Business name needs at least one letter or number."
    if slug != own_slug and storage.business_folder(slug, businesses_dir).exists():
        return f"A business with a name like '{name.strip()}' already exists. Choose another name."
    return None


def create_business(profile, businesses_dir=storage.BUSINESSES_DIR):
    """
    Create a new business folder with its profile and record it in the
    audit log. Returns the folder path.
    """
    check_profile(profile)
    folder = storage.business_folder(profile["slug"], businesses_dir)
    if folder.exists():
        raise ProfileError(f"A business with a name like '{profile['business_name']}' "
                           "already exists. Choose a different name or open that business.")
    (folder / storage.REPORTS_FOLDER).mkdir(parents=True)
    save_profile(folder, profile)
    storage.append_audit(folder, "business_created",
                         f"Created '{profile['business_name']}' with the "
                         f"'{profile['template_id']}' template")
    return folder


def list_sample_businesses(sample_profiles_dir=storage.SAMPLE_PROFILES_DIR):
    """Return the sample businesses as dictionaries with "slug", "business_name", "template_id"."""
    samples = []
    for slug in SAMPLE_SLUGS:
        profile = storage.read_json(Path(sample_profiles_dir) / slug / storage.PROFILE_FILE)
        if isinstance(profile, dict):
            samples.append({"slug": slug, "business_name": profile["business_name"],
                            "template_id": profile["template_id"]})
    return samples


def sample_is_loaded(slug, businesses_dir=storage.BUSINESSES_DIR):
    """True if this sample business already has a folder."""
    return storage.business_folder(slug, businesses_dir).exists()


def load_sample_business(slug, businesses_dir=storage.BUSINESSES_DIR,
                         sample_profiles_dir=storage.SAMPLE_PROFILES_DIR,
                         sample_data_dir=storage.SAMPLE_DATA_DIR, reset=False):
    """
    Copy a sample business's profile and budget into its own business folder,
    and import its transactions from sample_data/. Returns the folder path.

    If the sample is already loaded, reset=True replaces it with a fresh copy,
    erasing any changes. It never replaces a folder that isn't a sample.
    """
    source = Path(sample_profiles_dir) / slug
    if not (source / storage.PROFILE_FILE).exists():
        raise ProfileError(f"Sample business '{slug}' wasn't found in sample_data/sample_profiles/.")

    folder = storage.business_folder(slug, businesses_dir)
    if folder.exists():
        if not reset:
            raise ProfileError("This sample business is already loaded. Open it, or reset it "
                               "to the original sample.")
        existing = storage.read_json(folder / storage.PROFILE_FILE, default={})
        if not (isinstance(existing, dict) and existing.get("is_sample")):
            raise ProfileError(f"A business folder named '{slug}' exists and isn't a sample, "
                               "so CashPilot won't replace it.")
        storage.delete_business_folder(folder, businesses_dir)

    (folder / storage.REPORTS_FOLDER).mkdir(parents=True)
    shutil.copyfile(source / storage.PROFILE_FILE, folder / storage.PROFILE_FILE)
    if (source / storage.BUDGET_FILE).exists():
        shutil.copyfile(source / storage.BUDGET_FILE, folder / storage.BUDGET_FILE)
    profile = load_profile(folder)   # checks the copied profile
    count = import_sample_transactions(folder, profile, sample_data_dir, businesses_dir)
    storage.append_audit(folder, "business_created",
                         f"Loaded sample business '{profile['business_name']}' "
                         f"(SIMULATED SAMPLE DATA) with its sample budget and "
                         f"{count:,} transactions")
    return folder


def import_sample_transactions(folder, profile, sample_data_dir, businesses_dir):
    """
    Import the transactions file named in a sample's profile, sorted into
    categories by its template's rules, and return how many were saved.

    The sample files are clean, so a skipped row means the file was changed or
    damaged. Then the half-loaded sample folder is removed and ProfileError
    explains how to fix it: all or nothing.
    """
    path = Path(sample_data_dir) / profile["sample_data_file"]
    rules = categorizer.all_rules(folder, load_template(profile["template_id"]))
    try:
        report = importer.check_file(path, [], rules)
        problem = (f"{report['skipped']} row(s) in the file had problems."
                   if report["skipped"] else None)
    except importer.ImportFileError as error:
        problem = str(error)
    if problem:
        storage.delete_business_folder(folder, businesses_dir)
        raise ProfileError(f"The sample's transactions couldn't be loaded. {problem} To "
                           "re-create the sample files, run: "
                           "python scripts/generate_sample_data.py")
    storage.save_transactions(folder, report["transactions"])
    return len(report["transactions"])


# ---------------------------------------------------------------------------
# Changing a profile later (Settings)
# ---------------------------------------------------------------------------

def update_profile(folder, profile, changes, config=None):
    """
    Apply changes, check them, save, and record them in the audit log.

    `changes` maps names to new values. A name can be one of EDITABLE_FIELDS,
    or a setting from SETTING_RULES (saved as this business's override; the
    value None removes the override so the config.json default is used again).
    If `config` is given, the combined settings are checked too (for example,
    the runway warning level can't drop below the critical level).
    Returns the updated profile. If any value is invalid, nothing is saved.
    Renaming a business doesn't rename its folder.
    """
    updated = copy.deepcopy(profile)
    descriptions = []
    for key, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        if key in EDITABLE_FIELDS:
            old_value = updated.get(key)
            updated[key] = value
            label = EDITABLE_FIELDS[key]
        elif key in SETTING_RULES:
            old_value = updated["settings"].get(key, "default")
            if value is None:
                updated["settings"].pop(key, None)
                value = "default"
            else:
                updated["settings"][key] = value
            label = SETTING_RULES[key][0]
        else:
            raise ProfileError(f"'{key}' can't be changed in Settings.")
        if old_value != value:
            descriptions.append(f"{label}: {plain(old_value)} -> {plain(value)}")

    if not descriptions:
        return updated
    check_profile(updated)
    if config is not None:
        effective_settings(updated, config)
    save_profile(folder, updated)
    storage.append_audit(folder, "settings_changed", "; ".join(descriptions))
    return updated


def add_loan(folder, profile, loan):
    """Add a loan to the profile, save it, and record it. Returns the updated profile."""
    updated = copy.deepcopy(profile)
    updated["loans"].append(loan)
    save_profile(folder, updated)
    storage.append_audit(folder, "settings_changed",
                         f"Added loan '{loan['name']}' (balance ${loan['balance']:,.2f}, "
                         f"{plain(loan['annual_rate_pct'])}% interest)")
    return updated


def remove_loan(folder, profile, index):
    """Remove the loan at a position in the list (0 = first). Returns the updated profile."""
    if not 0 <= index < len(profile["loans"]):
        raise ProfileError("There is no loan with that number.")
    updated = copy.deepcopy(profile)
    removed = updated["loans"].pop(index)
    save_profile(folder, updated)
    storage.append_audit(folder, "settings_changed", f"Removed loan '{removed['name']}'")
    return updated

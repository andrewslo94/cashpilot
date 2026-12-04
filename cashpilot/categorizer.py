"""
Categorizing transactions (Feature 2, part 2): the rules engine.

Every transaction gets one category from the business's industry template,
such as "Rent" or "Card Sales". Each category has a type (revenue, cogs,
payroll, and so on), which later steps use to build the P&L and forecasts.

How rules work (CLAUDE.md section 15.1, item 10):
  - A rule is a keyword and a category, for example
    {"keyword": "SYSCO", "category": "Ingredients & Supplies"}.
  - The keyword must appear at the start of a word in the description,
    ignoring capitals: "RENT" matches "RENT" and "RENTAL" but not "PARENT".
  - The business's own rules (rules.json, newest first) are checked before
    the template's rules. The first rule that matches wins.
  - If no rule matches, the transaction stays "Uncategorized" so the owner
    can review it.

Rules only fill in transactions that are still Uncategorized. A category
that is already set, by a rule or by the owner, is never overwritten. The
owner can change any transaction's category themselves (change_category).

The functions that change saved data (apply_rules_to_saved, create_rule,
assign_group, change_category) record what they did in the audit log.
"""

import re
from pathlib import Path

from cashpilot import storage

# Every category type CashPilot understands: spec Feature 2, plus "financing"
# (CLAUDE.md section 15.1, item 1).
CATEGORY_TYPES = [
    "revenue", "cogs", "operating_expense", "payroll", "debt_service",
    "capital_expenditure", "owner_draw", "tax", "transfer", "financing",
    "uncategorized",
]

# The category for transactions no rule matches. Every template has it.
UNCATEGORIZED = "Uncategorized"

# Each type in plain words, shown next to category names when the owner picks
# one. The same wording as main.TYPE_LABELS (a test checks they match).
TYPE_LABELS = {
    "revenue": "sales income",
    "cogs": "cost of goods sold",
    "operating_expense": "operating expense",
    "payroll": "payroll",
    "tax": "tax",
    "debt_service": "loan payment",
    "capital_expenditure": "equipment or other big purchase",
    "owner_draw": "money the owner takes out",
    "financing": "investment or loan money received",
    "transfer": "move between your own accounts",
    "uncategorized": "not sorted yet",
}

CHANGES_LISTED = 3           # changed transactions described one by one in the audit log

GROUP_KEY_WORDS = 3          # similar descriptions are grouped by up to 3 first words
MIN_KEYWORD_LENGTH = 2
MAX_KEYWORD_LENGTH = 50

DAMAGED_RULES_MESSAGE = (f"{storage.RULES_FILE} is damaged: it should hold a list of rules, "
                         "each with a keyword and a category.")


class RuleError(Exception):
    """A rule or category choice that can't be used. The message explains why."""


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def keyword_matches(keyword, description):
    """
    True if the keyword appears in the description at the start of a word,
    ignoring capitals. "RENT" matches "RENTAL" but not "PARENT" or "CURRENT".

    The pattern is a regular expression: "\\b" means "the start of a word",
    and re.escape() makes characters like "&" or "*" in the keyword count as
    plain text.
    """
    pattern = r"\b" + re.escape(keyword)
    return re.search(pattern, description, flags=re.IGNORECASE) is not None


def find_category(description, rules):
    """Return the category of the first rule whose keyword matches, or UNCATEGORIZED."""
    for rule in rules:
        if keyword_matches(rule["keyword"], description):
            return rule["category"]
    return UNCATEGORIZED


def matching_transactions(keyword, transactions):
    """Return the transactions whose description this keyword matches."""
    return [t for t in transactions if keyword_matches(keyword, t["description"])]


def transaction_key(transaction):
    """
    What identifies one saved transaction: its date, description, and amount.
    The importer never saves two with the same key (it skips exact repeats).
    """
    return (transaction["date"], transaction["description"], round(transaction["amount"], 2))


def keyword_reach(keyword, chosen, transactions):
    """
    What a new rule's keyword would match, so the owner can see it before
    saving: `chosen` are the transactions the owner is sorting now, and
    `transactions` are all the saved ones. Returns a dictionary with:
      chosen (how many were chosen), matched (how many of those it matches),
      others (other Uncategorized transactions it would sort too),
      already (how many other transactions it matches that already have a
      category; they keep it, but future imports would follow the rule), and
      exact (True if it matches all the chosen ones and nothing else).
    """
    chosen_keys = {transaction_key(t) for t in chosen}
    matched = 0
    others = []
    already = 0
    for transaction in matching_transactions(keyword, transactions):
        if transaction_key(transaction) in chosen_keys:
            matched += 1
        elif transaction["category"] == UNCATEGORIZED:
            others.append(transaction)
        else:
            already += 1
    return {"chosen": len(chosen), "matched": matched, "others": others, "already": already,
            "exact": matched == len(chosen) and not others and not already}


# ---------------------------------------------------------------------------
# Categories and rules
# ---------------------------------------------------------------------------

def category_types(template):
    """Return {category name: type} for a template's categories."""
    return {category["name"]: category["type"] for category in template["categories"]}


def pickable_categories(template):
    """The categories an owner can choose when reviewing (all but Uncategorized)."""
    return [category for category in template["categories"]
            if category["type"] != "uncategorized"]


def clean_keyword(text):
    """Tidy a typed keyword: single spaces and capitals. " amzn  mktp " -> "AMZN MKTP"."""
    return " ".join(text.split()).upper()


def keyword_problem(keyword):
    """Return a message if a (cleaned) keyword can't be used in a rule, or None if it's fine."""
    if len(keyword) < MIN_KEYWORD_LENGTH:
        return f"A keyword needs at least {MIN_KEYWORD_LENGTH} characters."
    if len(keyword) > MAX_KEYWORD_LENGTH:
        return f"Please keep the keyword to {MAX_KEYWORD_LENGTH} characters or fewer."
    if not keyword[0].isalnum():
        return "A keyword must start with a letter or a number."
    return None


def check_category(category, template):
    """Raise RuleError unless the category is one the owner can choose."""
    types = category_types(template)
    if category not in types:
        raise RuleError(f"'{category}' isn't one of this business's categories.")
    if types[category] == "uncategorized":
        raise RuleError(f"Choose a real category, not {UNCATEGORIZED}.")


def load_custom_rules(folder):
    """
    Return the business's own rules from rules.json, newest first
    ([] if it has none yet). Raises StorageError if the file is damaged.
    """
    data = storage.read_json(Path(folder) / storage.RULES_FILE, default={"rules": []})
    rules = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules, list):
        raise storage.StorageError(DAMAGED_RULES_MESSAGE)
    for rule in rules:
        if not (isinstance(rule, dict) and isinstance(rule.get("keyword"), str)
                and isinstance(rule.get("category"), str)):
            raise storage.StorageError(DAMAGED_RULES_MESSAGE)
    return rules


def all_rules(folder, template):
    """
    Return every rule in the order they are checked: the business's own rules
    first, then the template's. Raises StorageError if one of the business's
    rules names a category that isn't in its template.
    """
    custom_rules = load_custom_rules(folder)
    types = category_types(template)
    for rule in custom_rules:
        if rule["category"] not in types:
            raise storage.StorageError(
                f"{storage.RULES_FILE} has a rule for '{rule['keyword']}' with the category "
                f"'{rule['category']}', which isn't one of this business's categories.")
    return custom_rules + template["rules"]


# ---------------------------------------------------------------------------
# Categorizing
# ---------------------------------------------------------------------------

def categorize(transactions, rules):
    """
    Give each Uncategorized transaction the category of the first matching
    rule. Transactions that already have a category are left alone.

    The transactions are changed in place (the same list is updated, nothing
    is copied). Returns how many got a category.
    """
    count = 0
    for transaction in transactions:
        if transaction["category"] != UNCATEGORIZED:
            continue
        category = find_category(transaction["description"], rules)
        if category != UNCATEGORIZED:
            transaction["category"] = category
            count += 1
    return count


def apply_rules_to_saved(folder, template):
    """
    Run all the rules on the business's saved transactions that are still
    Uncategorized, for example ones imported before a rule existed. Saves the
    changes, records them in the audit log, and returns how many changed.
    """
    transactions = storage.load_transactions(folder)
    count = categorize(transactions, all_rules(folder, template))
    if count:
        storage.save_transactions(folder, transactions)
        storage.append_audit(folder, "category_assigned",
                             f"Rules categorized {count:,} saved transactions that were "
                             f"{UNCATEGORIZED}")
    return count


# ---------------------------------------------------------------------------
# Reviewing uncategorized transactions
# ---------------------------------------------------------------------------

def group_key(description):
    """
    A short name shared by similar descriptions: the first words (up to 3),
    stopping before any word with a digit, because reference numbers change
    every time. "AMZN MKTP US*2K41L0" -> "AMZN MKTP", "CHECK 1047" -> "CHECK".
    """
    words = []
    for word in description.upper().split():
        if len(words) == GROUP_KEY_WORDS or any(char.isdigit() for char in word):
            break
        words.append(word)
    if not words:                       # the first word has a digit, e.g. "#1047 PAYMENT"
        return description.upper().strip()
    return " ".join(words)


def group_uncategorized(transactions):
    """
    Group the Uncategorized transactions by group_key(). Returns a list of
    groups, the largest dollar amount first. Each group is a dictionary with:
    key, transactions, money_in, money_out (a positive number), first_date,
    last_date.
    """
    groups = {}
    for transaction in transactions:
        if transaction["category"] != UNCATEGORIZED:
            continue
        key = group_key(transaction["description"])
        if key not in groups:
            groups[key] = {"key": key, "transactions": [], "money_in": 0.0, "money_out": 0.0}
        group = groups[key]
        group["transactions"].append(transaction)
        if transaction["amount"] > 0:
            group["money_in"] += transaction["amount"]
        else:
            group["money_out"] -= transaction["amount"]

    for group in groups.values():
        dates = [t["date"] for t in group["transactions"]]
        group["first_date"] = min(dates)
        group["last_date"] = max(dates)
    # Largest dollar amount (in + out) first; ties in alphabetical order.
    return sorted(groups.values(),
                  key=lambda group: (-(group["money_in"] + group["money_out"]), group["key"]))


def assign_group(folder, key, category, template):
    """
    Give one category to every saved Uncategorized transaction in a group,
    without saving a rule. Records it in the audit log and returns how many
    changed (0 if the group has no Uncategorized transactions).
    """
    check_category(category, template)
    transactions = storage.load_transactions(folder)
    count = 0
    for transaction in transactions:
        if (transaction["category"] == UNCATEGORIZED
                and group_key(transaction["description"]) == key):
            transaction["category"] = category
            count += 1
    if count:
        storage.save_transactions(folder, transactions)
        storage.append_audit(folder, "category_assigned",
                             f"Set {count:,} transaction(s) like '{key}' to {category} "
                             "(no rule saved)")
    return count


def create_rule(folder, keyword, category, template):
    """
    Save a new rule for this business, then use it on the saved transactions
    that are still Uncategorized. Future imports use it too.

    The new rule goes first, so it's checked before older rules. A rule with
    the same keyword is replaced. Records it in the audit log and returns how
    many saved transactions the rule categorized.
    Raises RuleError if the keyword or category can't be used.
    """
    keyword = clean_keyword(keyword)
    problem = keyword_problem(keyword)
    if problem:
        raise RuleError(problem)
    check_category(category, template)

    old_rules = load_custom_rules(folder)
    replaced = [rule for rule in old_rules if clean_keyword(rule["keyword"]) == keyword]
    kept = [rule for rule in old_rules if clean_keyword(rule["keyword"]) != keyword]
    new_rule = {"keyword": keyword, "category": category}
    storage.write_json(Path(folder) / storage.RULES_FILE, {"rules": [new_rule] + kept})

    transactions = storage.load_transactions(folder)
    count = categorize(transactions, [new_rule])
    if count:
        storage.save_transactions(folder, transactions)

    details = f"Rule '{keyword}' -> {category}"
    if replaced:
        details += f" (replaces '{keyword}' -> {replaced[0]['category']})"
    details += f"; categorized {count:,} saved transaction(s)"
    storage.append_audit(folder, "rule_created", details)
    return count


# ---------------------------------------------------------------------------
# Changing a category the owner chose (any transaction, even one already sorted)
# ---------------------------------------------------------------------------

def describe_change(transaction, old_category):
    """
    One changed transaction for the audit log, e.g.
    "2026-11-03 SYSCO FOOD SERVICES (-$412.18) from Ingredients & Supplies".
    """
    amount = transaction["amount"]
    sign = "-" if amount < 0 else ""
    return (f"{transaction['date']} {transaction['description']} "
            f"({sign}${abs(amount):,.2f}) from {old_category}")


def change_category(folder, keys, category, template):
    """
    Give the saved transactions with these keys (see transaction_key) a new
    category, even if they already have one. Rules never change it back,
    because rules only fill in Uncategorized transactions.
    Records it in the audit log and returns how many changed (transactions
    already in that category, or not found, aren't counted).
    Raises RuleError if the category can't be chosen.
    """
    check_category(category, template)
    wanted = set(keys)
    transactions = storage.load_transactions(folder)
    changed = []
    for transaction in transactions:
        if transaction_key(transaction) in wanted and transaction["category"] != category:
            changed.append(describe_change(transaction, transaction["category"]))
            transaction["category"] = category
    if changed:
        storage.save_transactions(folder, transactions)
        details = f"Changed {len(changed):,} transaction(s) to {category}: "
        details += "; ".join(changed[:CHANGES_LISTED])
        if len(changed) > CHANGES_LISTED:
            details += f"; and {len(changed) - CHANGES_LISTED:,} more"
        storage.append_audit(folder, "category_assigned", details)
    return len(changed)

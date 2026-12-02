"""
Statements (Feature 3): the monthly P&L, budget vs actual, margin targets,
trends, and industry KPIs. Also current cash and the "latest complete month".

Everything is cash-basis: it counts money when it went in or out of the bank
(spec section 2.5). The formulas follow spec sections 6.1-6.3:
  Revenue            = revenue categories (refunds paid back to customers reduce it)
  COGS               = cost-of-goods categories (refunds received reduce it)
  Gross profit       = Revenue - COGS
  Gross margin %     = Gross profit / Revenue x 100
  Operating expenses = operating_expense + payroll + tax categories
  Operating income   = Gross profit - Operating expenses
  Net cash income    = Operating income - Debt service
  Net margin %       = Net cash income / Revenue x 100
Margins are None (shown as "N/A") when there is no revenue, so nothing ever
divides by zero.

Equipment purchases (capex) and owner draws are memo lines: they use cash
but aren't operating costs. Transfers between the business's own accounts
and financing (investor or loan money received) are left out of the P&L.
Uncategorized transactions are left out too, until the owner sorts them;
they are shown as a memo line so nothing is hidden.

These are plain functions: transactions and settings go in, results come out.
Nothing here asks questions or prints, so every number can be tested.
"""

import calendar
import math
from pathlib import Path

from cashpilot import storage

# Category types that make up each part of the P&L (spec section 6.2).
OPERATING_EXPENSE_TYPES = ["operating_expense", "payroll", "tax"]

# Category types that can have a monthly budget, and the ones CashPilot
# suggests a budget for. Big one-time purchases (capex) can be budgeted by
# hand but aren't averaged into a suggested monthly budget.
BUDGET_TYPES = ["revenue", "cogs", "operating_expense", "payroll", "tax",
                "debt_service", "capital_expenditure", "owner_draw"]
SUGGESTED_BUDGET_TYPES = ["revenue", "cogs", "operating_expense", "payroll", "tax",
                          "debt_service", "owner_draw"]
BUDGET_SUGGESTION_MONTHS = 3     # spec: "trailing 3-month average actuals"

# Budget vs actual status labels (spec section 6.3).
ON_TRACK = "On track"
OVER_BUDGET = "Over budget"
UNDER_TARGET = "Under target"
NO_BUDGET = "No budget"

# A month counts as complete if the data reaches within this many days of its
# end (banks don't post on weekends or holidays). See complete_months().
MONTH_EDGE_DAYS = 3

DAMAGED_BUDGET_MESSAGE = (f"{storage.BUDGET_FILE} is damaged: it should hold a monthly budget, "
                          "a $0 or larger amount for each category.")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def is_amount(value):
    """True for a real number of $0 or more (not True/False, not infinity or NaN)."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def percent(part, whole):
    """part / whole x 100, or None when whole is $0 or less (shown as "N/A")."""
    if whole <= 0:
        return None
    return part / whole * 100


def change(current, previous):
    """
    Return (difference, % change) from previous to current. The % is measured
    against the size of the previous amount, and is None if that was $0.
    Example: change(9000, 12000) -> (-3000, -25.0).
    """
    difference = current - previous
    if previous == 0:
        return difference, None
    return difference, difference / abs(previous) * 100


def category_type(types, category):
    """
    The type of a category, using {name: type} from the template.
    A name that isn't in the template counts as uncategorized.
    """
    return types.get(category, "uncategorized")


# ---------------------------------------------------------------------------
# Months. A month is written "YYYY-MM", e.g. "2026-11".
# ---------------------------------------------------------------------------

def month_of(date_text):
    """The month of a date: "2026-11-30" -> "2026-11"."""
    return date_text[:7]


def split_month(month):
    """ "2026-11" -> (2026, 11)."""
    return int(month[:4]), int(month[5:7])


def days_in_month(month):
    """How many days the month has. calendar.monthrange also knows leap years."""
    year, number = split_month(month)
    return calendar.monthrange(year, number)[1]


def previous_month(month):
    """ "2026-01" -> "2025-12"."""
    year, number = split_month(month)
    if number == 1:
        return f"{year - 1}-12"
    return f"{year}-{number - 1:02d}"


def next_month(month):
    """ "2025-12" -> "2026-01"."""
    year, number = split_month(month)
    if number == 12:
        return f"{year + 1}-01"
    return f"{year}-{number + 1:02d}"


def month_range(first, last):
    """Every month from first to last, both included: ("2026-11", "2027-01") -> 3 months."""
    months = []
    month = first
    while month <= last:
        months.append(month)
        month = next_month(month)
    return months


def last_months(month, count):
    """The `count` months ending with `month`, oldest first."""
    months = [month]
    while len(months) < count:
        months.insert(0, previous_month(months[0]))
    return months


def month_label(month):
    """A readable month: "2026-11" -> "Nov 2026"."""
    year, number = split_month(month)
    return f"{calendar.month_abbr[number]} {year}"


def complete_months(transactions):
    """
    The months the data fully covers, oldest first (CLAUDE.md section 15.1, item 4).

    The first month counts if the data starts within its first few days, and
    the last month counts if the data reaches within MONTH_EDGE_DAYS of its
    end. Example: data from 2026-08-31 to 2026-12-02 fully covers only Sep,
    Oct, and Nov. Months in between always count, even with no transactions.
    """
    if not transactions:
        return []
    dates = sorted(transaction["date"] for transaction in transactions)
    first_month, last_month = month_of(dates[0]), month_of(dates[-1])
    if int(dates[0][8:10]) > 1 + MONTH_EDGE_DAYS:
        first_month = next_month(first_month)
    if int(dates[-1][8:10]) < days_in_month(last_month) - MONTH_EDGE_DAYS:
        last_month = previous_month(last_month)
    if first_month > last_month:
        return []
    return month_range(first_month, last_month)


def latest_complete_month(transactions):
    """The most recent month the data fully covers, or None if there isn't one."""
    months = complete_months(transactions)
    return months[-1] if months else None


# ---------------------------------------------------------------------------
# Totals by category
# ---------------------------------------------------------------------------

def category_totals(transactions, months):
    """{category: total} for the transactions in the given months. Money in is +, money out is -."""
    months = set(months)          # a set makes "is this month included?" quick to check
    totals = {}
    for transaction in transactions:
        if month_of(transaction["date"]) in months:
            category = transaction["category"]
            totals[category] = totals.get(category, 0.0) + transaction["amount"]
    return totals


def revenue_lines(totals, types):
    """Revenue by category. Money paid back to customers makes it smaller."""
    return {category: amount for category, amount in totals.items()
            if category_type(types, category) == "revenue"}


def cost_lines(totals, types, type_names):
    """
    Costs by category for the given types, as positive numbers (money out).
    A refund received makes a cost smaller.
    """
    return {category: -amount for category, amount in totals.items()
            if category_type(types, category) in type_names}


# ---------------------------------------------------------------------------
# The monthly P&L
# ---------------------------------------------------------------------------

def monthly_pl(transactions, types, month):
    """
    The cash-basis P&L for one month (formulas at the top of this file).
    Returns a dictionary. The "*_lines" entries are {category: amount}.
    A month with no transactions gives zeros (transaction_count 0) and None margins.
    """
    in_month = [t for t in transactions if month_of(t["date"]) == month]
    totals = category_totals(in_month, [month])

    revenue_by_category = revenue_lines(totals, types)
    cogs_by_category = cost_lines(totals, types, ["cogs"])
    expenses_by_category = cost_lines(totals, types, OPERATING_EXPENSE_TYPES)

    revenue = sum(revenue_by_category.values())
    cogs = sum(cogs_by_category.values())
    gross_profit = revenue - cogs
    operating_expenses = sum(expenses_by_category.values())
    operating_income = gross_profit - operating_expenses
    debt_service = sum(cost_lines(totals, types, ["debt_service"]).values())
    net_cash_income = operating_income - debt_service

    uncategorized = [t["amount"] for t in in_month
                     if category_type(types, t["category"]) == "uncategorized"]
    return {
        "month": month,
        "transaction_count": len(in_month),
        "revenue": revenue,
        "revenue_lines": revenue_by_category,
        "cogs": cogs,
        "cogs_lines": cogs_by_category,
        "gross_profit": gross_profit,
        "gross_margin_pct": percent(gross_profit, revenue),
        "operating_expenses": operating_expenses,
        "operating_expense_lines": expenses_by_category,
        "operating_income": operating_income,
        "debt_service": debt_service,
        "net_cash_income": net_cash_income,
        "net_margin_pct": percent(net_cash_income, revenue),
        # Memo lines: cash that moved but isn't part of operating profit.
        "capex": sum(cost_lines(totals, types, ["capital_expenditure"]).values()),
        "owner_draws": sum(cost_lines(totals, types, ["owner_draw"]).values()),
        "financing_in": sum(amount for category, amount in totals.items()
                            if category_type(types, category) == "financing"),
        "uncategorized_in": sum(amount for amount in uncategorized if amount > 0),
        "uncategorized_out": -sum(amount for amount in uncategorized if amount < 0),
        # All money in minus all money out, except transfers between own accounts.
        "net_cash_flow": sum(t["amount"] for t in in_month
                             if category_type(types, t["category"]) != "transfer"),
    }


def trend(transactions, types, months):
    """
    Revenue, expenses, and net cash income for each month, oldest first.
    Expenses = COGS + operating expenses + debt service, so
    revenue - expenses = net cash income.
    """
    rows = []
    for month in months:
        pl = monthly_pl(transactions, types, month)
        rows.append({
            "month": month,
            "revenue": pl["revenue"],
            "expenses": pl["cogs"] + pl["operating_expenses"] + pl["debt_service"],
            "net_cash_income": pl["net_cash_income"],
        })
    return rows


def targets_check(pl, profile):
    """
    Compare a month's margins with the owner's targets. Returns two rows
    (gross and net margin), each with label, actual_pct, target_pct, and met
    (True, False, or None when the margin is N/A because there was no revenue).
    """
    rows = []
    for label, margin_key, target_key in (
            ("Gross margin", "gross_margin_pct", "target_gross_margin_pct"),
            ("Net margin", "net_margin_pct", "target_net_margin_pct")):
        actual = pl[margin_key]
        target = profile[target_key]
        rows.append({"label": label, "actual_pct": actual, "target_pct": target,
                     "met": None if actual is None else actual >= target})
    return rows


# ---------------------------------------------------------------------------
# Current cash
# ---------------------------------------------------------------------------

def current_cash(profile, transactions, types):
    """
    Cash now = the profile's opening cash + every transaction dated after the
    opening cash date, except transfers between the business's own accounts
    (CLAUDE.md section 15.1, item 2).
    """
    cash = profile["opening_cash"]
    for transaction in transactions:
        if (transaction["date"] > profile["opening_cash_date"]
                and category_type(types, transaction["category"]) != "transfer"):
            cash += transaction["amount"]
    return cash


# ---------------------------------------------------------------------------
# Budgets (budget.json: {"monthly_budget": {category: amount}})
# ---------------------------------------------------------------------------

def load_budget(folder, types):
    """
    Return the business's monthly budget as {category: amount} ({} if there
    isn't one yet). Raises StorageError if budget.json is damaged.
    """
    data = storage.read_json(Path(folder) / storage.BUDGET_FILE, default={"monthly_budget": {}})
    budget = data.get("monthly_budget") if isinstance(data, dict) else None
    if not isinstance(budget, dict):
        raise storage.StorageError(DAMAGED_BUDGET_MESSAGE)
    for category, amount in budget.items():
        if category_type(types, category) not in BUDGET_TYPES or not is_amount(amount):
            raise storage.StorageError(f"{storage.BUDGET_FILE} is damaged: the budget for "
                                       f"'{category}' isn't valid.")
    return budget


def save_budget(folder, budget, types, details):
    """
    Save the monthly budget and record it in the audit log with `details`
    (what changed). A category with a $0 budget is removed from the budget.
    Returns the saved budget.
    """
    cleaned = {}
    for category, amount in budget.items():
        if category_type(types, category) not in BUDGET_TYPES:
            raise ValueError(f"'{category}' can't have a budget.")
        if not is_amount(amount):
            raise ValueError(f"The budget for '{category}' must be $0 or more.")
        if amount > 0:
            cleaned[category] = round(amount, 2)
    storage.write_json(Path(folder) / storage.BUDGET_FILE, {"monthly_budget": cleaned})
    storage.append_audit(folder, "budget_saved", details)
    return cleaned


def suggest_budget(transactions, types, months):
    """
    Suggest a monthly budget: each category's average over the given months
    (normally the last 3 complete months), rounded to whole dollars.
    Categories with nothing to average are left out.
    """
    totals = category_totals(transactions, months)
    suggested = {}
    for category, type_name in types.items():
        if type_name not in SUGGESTED_BUDGET_TYPES:
            continue
        total = totals.get(category, 0.0)
        if type_name != "revenue":
            total = -total                 # costs as positive numbers
        monthly = total / len(months)
        if monthly >= 0.5:                 # at least $1 after rounding
            suggested[category] = float(round(monthly))
    return suggested


def adjust_budget(budget, types, revenue_pct, expense_pct):
    """
    Raise or lower every budget by a percentage: revenue categories by
    revenue_pct, all other categories by expense_pct (e.g. -10 = 10% less).
    Results are rounded to whole dollars.
    """
    adjusted = {}
    for category, amount in budget.items():
        pct = revenue_pct if category_type(types, category) == "revenue" else expense_pct
        adjusted[category] = float(round(amount * (1 + pct / 100)))
    return adjusted


def budget_status(type_name, budget, actual, settings):
    """
    On track / Over budget / Under target / No budget (spec section 6.3):
      - a cost is Over budget if it's more than budget_overrun_pct over its budget
      - revenue is Under target if it's more than revenue_shortfall_pct below its budget
    """
    if budget is None:
        return NO_BUDGET
    if budget == 0:                       # only possible if budget.json was edited by hand
        return OVER_BUDGET if type_name != "revenue" and actual > 0 else ON_TRACK
    variance_pct = (actual - budget) / budget * 100
    if type_name == "revenue":
        return UNDER_TARGET if variance_pct < -settings["revenue_shortfall_pct"] else ON_TRACK
    return OVER_BUDGET if variance_pct > settings["budget_overrun_pct"] else ON_TRACK


def budget_vs_actual(transactions, types, budget, month, settings):
    """
    One row per category that has a budget or any money in this month:
    category, type, budget (None if not budgeted), actual, variance (actual -
    budget), variance_pct (None when there's no budget or it's $0), and status.
    Revenue categories come first, then costs, in the template's order.
    """
    totals = category_totals(transactions, [month])
    rows = []
    for category, type_name in types.items():
        if type_name not in BUDGET_TYPES:
            continue
        planned = budget.get(category)
        actual = totals.get(category, 0.0)
        if type_name != "revenue":
            actual = -actual
        if planned is None and actual == 0:
            continue
        variance = None if planned is None else actual - planned
        rows.append({
            "category": category,
            "type": type_name,
            "budget": planned,
            "actual": actual,
            "variance": variance,
            "variance_pct": variance / planned * 100 if planned else None,
            "status": budget_status(type_name, planned, actual, settings),
        })
    # Revenue first. sorted() keeps the template's order within each part.
    return sorted(rows, key=lambda row: row["type"] != "revenue")


# ---------------------------------------------------------------------------
# Customers and industry KPIs
# ---------------------------------------------------------------------------

def revenue_by_customer(transactions, types, months):
    """
    Revenue from each named customer (the counterparty) over the months.
    Revenue without a name, like card or Stripe deposits that combine many
    customers, is left out (CLAUDE.md section 15.1, item 13).
    """
    months = set(months)
    customers = {}
    for transaction in transactions:
        name = transaction["counterparty"]
        if (name and month_of(transaction["date"]) in months
                and category_type(types, transaction["category"]) == "revenue"):
            customers[name] = customers.get(name, 0.0) + transaction["amount"]
    return customers


def top_customer_share(transactions, types, months):
    """
    (name, % of all revenue) for the largest named customer over the months,
    or (None, None) if no revenue has a customer name.
    """
    customers = revenue_by_customer(transactions, types, months)
    total_revenue = sum(revenue_lines(category_totals(transactions, months), types).values())
    if not customers or total_revenue <= 0:
        return None, None
    top = max(customers, key=customers.get)        # the name with the largest amount
    return top, customers[top] / total_revenue * 100


def kpis(transactions, types, template, month, settings, cash_position=None):
    """
    The template's industry KPIs for one month. Returns a list of dictionaries
    with label, description, value (None if it can't be calculated), unit
    ("$", "%", or "months"), and note (explains the result or why it's missing).

    The burn rate and runway KPIs need cash and a forecast, which this module
    doesn't calculate. The caller passes them in as `cash_position` (from
    forecast.cash_position); without it, those two KPIs just point to the
    cash forecast screen.
    """
    pl = monthly_pl(transactions, types, month)
    revenue = pl["revenue"]
    no_revenue_note = "No revenue this month, so this can't be calculated."
    results = []
    for kpi in template["kpis"]:
        kind = kpi["kind"]
        value, unit, note = None, "%", ""
        if kind == "average_daily_revenue":
            value, unit = revenue / days_in_month(month), "$"
            note = f"{month_label(month)} revenue / {days_in_month(month)} days"
        elif kind == "type_pct_of_revenue":
            costs = sum(cost_lines(category_totals(transactions, [month]), types,
                                   [kpi["type"]]).values())
            value = percent(costs, revenue)
            note = no_revenue_note if value is None else ""
        elif kind == "category_pct_of_revenue":
            spent = -category_totals(transactions, [month]).get(kpi["category"], 0.0)
            value = percent(spent, revenue)
            note = no_revenue_note if value is None else ""
        elif kind == "revenue_growth_mom_pct":
            before = monthly_pl(transactions, types, previous_month(month))["revenue"]
            value = percent(revenue - before, before)
            note = (f"vs {month_label(previous_month(month))}" if value is not None
                    else "No revenue last month to compare with.")
        elif kind == "top_customer_share_pct":
            lookback = last_months(month, settings["forecast_lookback_months"])
            name, value = top_customer_share(transactions, types, lookback)
            note = (f"{name}, {month_label(lookback[0])} to {month_label(lookback[-1])}"
                    if name else "Needs customer names (the counterparty column) in your data.")
        elif kind in ("monthly_burn", "runway_months"):
            value, unit, note = cash_kpi(kind, cash_position)
        results.append({"label": kpi["label"], "description": kpi["description"],
                        "value": value, "unit": unit, "note": note})
    return results


def cash_kpi(kind, cash_position):
    """
    (value, unit, note) for the burn rate or runway KPI, from a cash position
    worked out by forecast.cash_position (None if there isn't one).
    """
    if cash_position is None:
        return None, "$", "See the cash forecast (option 5 on the main menu)."
    months = cash_position["months"]
    period = f"{month_label(months[0])} to {month_label(months[-1])}"
    burn = cash_position["burn_rate"]
    if kind == "monthly_burn":
        if burn == 0:
            return 0.0, "$", (f"Cash-flow positive: on average more money came in than went "
                              f"out ({period}).")
        return burn, "$", f"Average for {period}, not counting investment or loan money received."
    if cash_position["cash"] is None:
        return None, "months", ("Your cash at that time isn't known (it's before your opening "
                                "balance date).")
    if burn == 0:
        return None, "months", "Cash-flow positive: no runway limit at the current pace."
    return (cash_position["runway_months"], "months",
            f"${cash_position['cash']:,.0f} cash / ${burn:,.0f} burn a month")

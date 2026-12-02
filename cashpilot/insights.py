"""
"3 things to know" (spec section 6.10): the few items an owner should see
first, so they don't have to read every number (the Brain Fry principle).

How the 3 items are chosen:
  1. Collect the open flags (from risk.py) and the good news ("positives").
  2. Rank flags: critical, then warning, then info; biggest dollar amount
     first within each. Only one item per subject, so two flags about the same
     category (say, a spike and a budget overrun in Repairs) don't both appear.
  3. If there is anything critical or a warning: show the top 3 flags, and
     fill any empty places with positives.
     Otherwise: say "No urgent issues." and show the top positives, then any
     info flags.

Each item is a dictionary with: level ("critical", "warning", "info", or
"good"), text (one line), and detail (the flag's numbers, or None).
"""

from cashpilot import forecast, risk, statements
from cashpilot.statements import month_label

ITEM_COUNT = 3
NO_URGENT_ISSUES = "No urgent issues."


def positives(profile, transactions, types, budget, settings):
    """
    Good news from the latest complete month and the lookback months, biggest
    first. Each is {"text": ..., "amount": dollar size used for ranking}.
    """
    month = statements.latest_complete_month(transactions)
    if month is None:
        return []
    label = month_label(month)
    pl = statements.monthly_pl(transactions, types, month)
    before = statements.monthly_pl(transactions, types, statements.previous_month(month))
    found = []

    if before["revenue"] > 0 and pl["revenue"] > before["revenue"]:
        growth = (pl["revenue"] - before["revenue"]) / before["revenue"] * 100
        found.append({"text": f"Revenue up {growth:.1f}% in {label} vs "
                              f"{month_label(before['month'])} "
                              f"({risk.money(pl['revenue'])} vs {risk.money(before['revenue'])}).",
                      "amount": pl["revenue"] - before["revenue"]})

    result = forecast.build_forecast(profile, transactions, types, settings)
    if result is not None and result["average_net_cash_flow"] > 0:
        found.append({"text": f"Cash-flow positive: on average "
                              f"{risk.money(result['average_net_cash_flow'])} more came in "
                              f"than went out each month ({risk.period_text(result['lookback'])}).",
                      "amount": result["average_net_cash_flow"]})

    for label_text, margin_key, target_key in (
            ("Gross margin", "gross_margin_pct", "target_gross_margin_pct"),
            ("Net margin", "net_margin_pct", "target_net_margin_pct")):
        margin, target = pl[margin_key], profile[target_key]
        if margin is not None and margin >= target:
            found.append({"text": f"{label_text} of {margin:.1f}% in {label} meets your "
                                  f"{target:g}% target.",
                          "amount": pl["revenue"] * (margin - target) / 100})

    if budget:
        rows = statements.budget_vs_actual(transactions, types, budget, month, settings)
        budgeted_revenue = [row for row in rows
                            if row["type"] == "revenue" and row["budget"] is not None]
        planned = sum(row["budget"] for row in budgeted_revenue)
        actual = sum(row["actual"] for row in budgeted_revenue)
        if planned > 0 and actual > planned:
            found.append({"text": f"Revenue was {(actual - planned) / planned * 100:.1f}% above "
                                  f"budget in {label}.",
                          "amount": actual - planned})
        if not any(row["status"] == statements.OVER_BUDGET for row in rows):
            found.append({"text": f"Every spending category was within budget in {label}.",
                          "amount": 0.0})
    return sorted(found, key=lambda item: -item["amount"])


def flag_item(flag):
    """Turn a flag into a "3 things to know" item."""
    return {"level": flag["severity"], "text": flag["title"], "detail": flag["found"]}


def positive_item(positive):
    """Turn a positive into a "3 things to know" item."""
    return {"level": "good", "text": positive["text"], "detail": None}


def three_things(open_flags, positive_list, count=ITEM_COUNT):
    """
    Choose the items to show first (rules at the top of this file).
    Returns {"headline": "No urgent issues." or None, "items": [...]}.
    """
    distinct = []
    subjects = set()
    for flag in risk.sort_flags(open_flags):
        if flag["subject"] not in subjects:          # one item per subject
            subjects.add(flag["subject"])
            distinct.append(flag)
    urgent = [flag for flag in distinct if flag["severity"] in (risk.CRITICAL, risk.WARNING)]
    info = [flag for flag in distinct if flag["severity"] == risk.INFO]
    good = [positive_item(positive) for positive in positive_list]

    if urgent:
        items = [flag_item(flag) for flag in urgent + info] + good
        headline = None
    else:
        items = good + [flag_item(flag) for flag in info]
        headline = NO_URGENT_ISSUES
    return {"headline": headline, "items": items[:count]}


def flag_counts(open_flags):
    """How many open flags there are of each severity: {"critical": 1, "warning": 2, "info": 0}."""
    counts = {severity: 0 for severity in risk.SEVERITY_ORDER}
    for flag in open_flags:
        counts[flag["severity"]] += 1
    return counts


def status_text(counts):
    """One line for the header, e.g. "1 critical, 6 warnings, 2 info" or "No open flags"."""
    parts = []
    if counts[risk.CRITICAL]:
        parts.append(f"{counts[risk.CRITICAL]} critical")
    if counts[risk.WARNING]:
        parts.append(f"{counts[risk.WARNING]} warning" + ("" if counts[risk.WARNING] == 1 else "s"))
    if counts[risk.INFO]:
        parts.append(f"{counts[risk.INFO]} info")
    return ", ".join(parts) if parts else "No open flags"

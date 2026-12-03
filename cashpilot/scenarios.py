"""
What-if stress test (Feature 7): how would a shock change profit, cash, and
runway? (spec section 6.8)

A scenario is a set of changes applied to the baseline (the cash forecast in
forecast.py and the averages behind it):
  revenue_pct        change all revenue by a %, e.g. -20
  lose_top_customer  the largest named customer stops paying
  category_pct       change some cost categories by a %, e.g. {"Rent": 10}
  one_time_cost      a one-off payment now, e.g. an emergency repair
  monthly_cost       a new cost every month
  rate_points        interest rates go up this many points (variable-rate loans)

Each change becomes a monthly dollar amount ("monthly change"). Then CashPilot
recomputes, for the baseline and the scenario:
  average monthly net cash income (operating income - loan payments)
  average monthly net cash flow (used for runway)
  runway, the month cash falls below the cushion, the month cash runs out
  debt coverage (DSCR)
The cushion itself stays at the baseline level (it's your safety target).

Saved scenarios go to scenarios.json, so reports can include them.
"""

from datetime import date
from pathlib import Path

from cashpilot import finance_math as fm
from cashpilot import forecast, risk, statements, storage
from cashpilot.categorizer import keyword_matches
from cashpilot.risk import money, period_text
from cashpilot.statements import month_label

# Cost types a scenario may change by a %.
COST_TYPES = ["cogs", "operating_expense", "payroll", "tax"]
# Words that mark a category as rent (start of a word, like the categorizer):
# "Rent", "Office Lease", and "Office & Coworking" match; "Office Supplies" doesn't.
RENT_KEYWORDS = ["RENT", "LEASE", "COWORKING"]

# The preset scenarios (spec Feature 7), in menu order: key -> label.
PRESETS = {
    "revenue_10": "Revenue -10%",
    "revenue_20": "Revenue -20%",
    "revenue_30": "Revenue -30%",
    "top_customer": "Largest customer leaves",
    "rent_10": "Rent +10%",
    "payroll_15": "Payroll +15%",
    "emergency": "One-time emergency expense",
    "rates_2": "Interest rates +2 points",
}

DAMAGED_SCENARIOS_MESSAGE = (f"{storage.SCENARIOS_FILE} is damaged: it should hold a list of "
                             "saved scenarios.")


class ScenarioError(Exception):
    """A scenario that can't be run or has bad inputs. `problems` is a list of messages."""

    def __init__(self, problems):
        if isinstance(problems, str):
            problems = [problems]
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


# ---------------------------------------------------------------------------
# The baseline
# ---------------------------------------------------------------------------

def baseline(profile, transactions, types, settings):
    """
    Everything a scenario is measured against: the forecast and the lookback
    averages. Returns None if there isn't a complete month of data yet.
    """
    result = forecast.build_forecast(profile, transactions, types, settings)
    if result is None:
        return None
    months = result["lookback"]
    pls = [statements.monthly_pl(transactions, types, month) for month in months]
    dscr, operating_income, debt = risk.debt_service_coverage(transactions, types, months,
                                                              profile["loans"])
    totals = statements.category_totals(transactions, months)
    costs = {category: amount / len(months) for category, amount
             in statements.cost_lines(totals, types, COST_TYPES).items()}
    name, _share = statements.top_customer_share(transactions, types, months)
    customer = None
    if name is not None:
        revenue = statements.revenue_by_customer(transactions, types, months)[name]
        customer = {"name": name, "monthly_revenue": revenue / len(months)}
    return {
        "forecast": result,
        "lookback": months,
        "cash": result["start_cash"],
        "cushion": result["cushion"],
        "revenue": result["revenue_baseline"],
        "net_cash_income": sum(pl["net_cash_income"] for pl in pls) / len(months),
        "net_cash_flow": result["average_net_cash_flow"],
        "operating_income": operating_income,
        "debt_service": debt,
        "dscr": dscr,
        "costs": costs,                  # {category: average monthly cost}
        "types": types,
        "customer": customer,            # None if no revenue has a customer name
        "loans": profile["loans"],
        "growth": settings["monthly_growth_rate"],
    }


# ---------------------------------------------------------------------------
# Building scenarios
# ---------------------------------------------------------------------------

def empty_adjustments(name):
    """A scenario with no changes yet."""
    return {"name": name, "revenue_pct": 0.0, "lose_top_customer": False, "category_pct": {},
            "one_time_cost": 0.0, "monthly_cost": 0.0, "rate_points": 0.0}


def rent_categories(types):
    """The template's rent categories (see RENT_KEYWORDS)."""
    return [category for category, type_name in types.items()
            if type_name == "operating_expense"
            and any(keyword_matches(keyword, category) for keyword in RENT_KEYWORDS)]


def preset(key, base, emergency_amount=None):
    """
    The adjustments for one preset scenario (see PRESETS). Raises
    ScenarioError if it can't run for this business, explaining why.
    """
    adjustments = empty_adjustments(PRESETS[key])
    if key.startswith("revenue_"):
        adjustments["revenue_pct"] = -float(key.split("_")[1])
    elif key == "top_customer":
        if base["customer"] is None:
            raise ScenarioError("This scenario isn't available: it needs customer names (the "
                                "counterparty column) on your revenue. Deposits from card or "
                                "online payment processors combine many customers, so CashPilot "
                                "can't tell who your largest customer is.")
        adjustments["lose_top_customer"] = True
        adjustments["name"] = f"Largest customer leaves ({base['customer']['name']})"
    elif key == "rent_10":
        rent = rent_categories(base["types"])
        if not rent:
            raise ScenarioError("This scenario isn't available: your template has no rent or "
                                "lease category. Use a custom scenario instead.")
        adjustments["category_pct"] = {category: 10.0 for category in rent}
    elif key == "payroll_15":
        adjustments["category_pct"] = {category: 15.0 for category, type_name
                                       in base["types"].items() if type_name == "payroll"}
    elif key == "emergency":
        if not fm.is_finite_number(emergency_amount) or emergency_amount <= 0:
            raise ScenarioError("The emergency expense must be more than $0.")
        adjustments["one_time_cost"] = float(emergency_amount)
        adjustments["name"] = f"One-time emergency expense of {money(emergency_amount)}"
    elif key == "rates_2":
        adjustments["rate_points"] = 2.0
    return adjustments


def custom(name, base, revenue_pct=0.0, category_pct=None, one_time_cost=0.0, monthly_cost=0.0):
    """
    A custom scenario combining several changes. Raises ScenarioError listing
    every problem.
    """
    problems = []
    if not isinstance(name, str) or not name.strip():
        problems.append("Give the scenario a short name.")
    if not fm.is_finite_number(revenue_pct) or not -100 <= revenue_pct <= 1000:
        problems.append("Revenue change must be from -100% to +1,000%.")
    for category, pct in (category_pct or {}).items():
        if base["types"].get(category) not in COST_TYPES:
            problems.append(f"'{category}' isn't a cost category you can change.")
        elif not fm.is_finite_number(pct) or not -100 <= pct <= 1000:
            problems.append(f"The change for {category} must be from -100% to +1,000%.")
    if not fm.is_finite_number(one_time_cost) or one_time_cost < 0:
        problems.append("One-time cost must be $0 or more.")
    if not fm.is_finite_number(monthly_cost) or monthly_cost < 0:
        problems.append("New monthly cost must be $0 or more.")
    if problems:
        raise ScenarioError(problems)
    adjustments = empty_adjustments(name.strip())
    adjustments.update({"revenue_pct": float(revenue_pct),
                        "category_pct": dict(category_pct or {}),
                        "one_time_cost": float(one_time_cost),
                        "monthly_cost": float(monthly_cost)})
    return adjustments


# ---------------------------------------------------------------------------
# Running a scenario
# ---------------------------------------------------------------------------

def loan_payment_increases(loans, points, horizon):
    """
    Extra loan payments for each forecast month (1..horizon) if variable-rate
    loans re-price `points` higher: the remaining balance at the new rate over
    the months left. Returns (list of monthly increases, list of descriptions).
    """
    increases = [0.0] * horizon
    lines = []
    if points == 0:
        return increases, lines
    for loan in loans:
        if not loan["is_variable"]:
            continue
        new_rate = loan["annual_rate_pct"] + points
        new_payment = fm.loan_payment(loan["balance"], new_rate, loan["remaining_months"])
        extra = new_payment - loan["monthly_payment"]
        for number in range(1, min(horizon, loan["remaining_months"]) + 1):
            increases[number - 1] += extra
        lines.append(f"{loan['name']} (variable rate): {loan['annual_rate_pct']:g}% -> "
                     f"{new_rate:g}%, payment {money(loan['monthly_payment'])} -> "
                     f"{money(new_payment)} a month (+{money(extra)}).")
    return increases, lines


def describe_changes(adjustments, base, operating_changes):
    """Plain-English lines for what the scenario changes."""
    lines = []
    if adjustments["revenue_pct"]:
        lines.append(f"Revenue {adjustments['revenue_pct']:+g}%: "
                     f"{money(operating_changes['revenue'])} a month vs your average of "
                     f"{money(base['revenue'])}.")
    if adjustments["lose_top_customer"]:
        customer = base["customer"]
        lines.append(f"{customer['name']} stops paying: -{money(customer['monthly_revenue'])} of "
                     "revenue a month.")
    for category, pct in adjustments["category_pct"].items():
        average = base["costs"].get(category, 0.0)
        lines.append(f"{category} {pct:+g}%: {money(average * pct / 100)} a month on top of your "
                     f"average of {money(average)}.")
    if adjustments["monthly_cost"]:
        lines.append(f"New cost of {money(adjustments['monthly_cost'])} every month.")
    if adjustments["one_time_cost"]:
        lines.append(f"One-time cost of {money(adjustments['one_time_cost'])} paid now.")
    return lines


def metrics(cash, net_cash_income, net_cash_flow, operating_income, debt, endings, rows,
            cushion):
    """The numbers compared between the baseline and a scenario."""
    breach = next_below(endings, rows, cushion)
    zero = next_below(endings, rows, 0)
    return {
        "cash": cash,
        "cushion": cushion,
        "net_cash_income": net_cash_income,
        "net_cash_flow": net_cash_flow,
        "runway_months": forecast.runway_months(cash, forecast.burn_rate(net_cash_flow)),
        "cushion_breach": breach,
        "zero_cash": zero,
        "dscr": None if debt <= 0 else operating_income / debt,
        "ending_cash": endings[-1],
        "endings": list(endings),        # projected ending cash for each forecast month
    }


def next_below(endings, rows, level):
    """(month, months from now) of the first projected month below `level`, or None."""
    for ending, row in zip(endings, rows):        # zip walks both lists side by side
        if ending < level:
            return {"month": row["month"], "number": row["number"]}
    return None


def run_scenario(base, adjustments, proposed_loan=None):
    """
    Apply a scenario to the baseline (spec section 6.8). `proposed_loan` is the
    loan saved in the Decision lab, if any (only used for the interest-rate
    scenario). Returns a dictionary with name, changes (text), monthly_change,
    baseline and scenario (see metrics()), notes, and summary.
    """
    rows = base["forecast"]["months"]
    horizon = len(rows)

    # Monthly operating changes (from the lookback averages).
    revenue_change = base["revenue"] * adjustments["revenue_pct"] / 100
    customer_change = (-base["customer"]["monthly_revenue"]
                       if adjustments["lose_top_customer"] else 0.0)
    cost_change = sum(base["costs"].get(category, 0.0) * pct / 100
                      for category, pct in adjustments["category_pct"].items())
    operating_change = revenue_change + customer_change - cost_change - adjustments["monthly_cost"]
    debt_changes, rate_lines = loan_payment_increases(base["loans"],
                                                      adjustments["rate_points"], horizon)
    monthly_change = operating_change - debt_changes[0]

    # The projection: the same changes applied to each forecast month. Revenue
    # changes follow the forecast's growth rate; the one-time cost is paid now.
    endings = []
    added = -adjustments["one_time_cost"]
    for row in rows:
        growth = (1 + base["growth"]) ** row["number"]
        added += (revenue_change * growth + customer_change - cost_change
                  - adjustments["monthly_cost"] - debt_changes[row["number"] - 1])
        endings.append(row["ending_cash"] + added)

    baseline_metrics = metrics(base["cash"], base["net_cash_income"], base["net_cash_flow"],
                               base["operating_income"], base["debt_service"],
                               [row["ending_cash"] for row in rows], rows, base["cushion"])
    scenario_metrics = metrics(base["cash"] - adjustments["one_time_cost"],
                               base["net_cash_income"] + monthly_change,
                               base["net_cash_flow"] + monthly_change,
                               base["operating_income"] + operating_change,
                               base["debt_service"] + debt_changes[0], endings, rows,
                               base["cushion"])

    changes = describe_changes(adjustments, base,
                               {"revenue": revenue_change}) + rate_lines
    notes = []
    if adjustments["rate_points"]:
        notes += rate_notes(base, adjustments["rate_points"], proposed_loan, rate_lines)
    result = {"name": adjustments["name"], "adjustments": adjustments, "changes": changes,
              "monthly_change": monthly_change, "baseline": baseline_metrics,
              "scenario": scenario_metrics, "notes": notes}
    result["summary"] = summarize(result)
    return result


def rate_notes(base, points, proposed_loan, rate_lines):
    """Notes for the interest-rate scenario (CLAUDE.md section 15.1, item 5)."""
    notes = []
    if proposed_loan:
        old = fm.loan_payment(proposed_loan["amount"], proposed_loan["annual_rate_pct"],
                              proposed_loan["months"])
        new = fm.loan_payment(proposed_loan["amount"],
                              proposed_loan["annual_rate_pct"] + points, proposed_loan["months"])
        notes.append(f"Your saved proposed loan ({money(proposed_loan['amount'])} over "
                     f"{proposed_loan['months']} months) would cost {money(new)} a month at "
                     f"{proposed_loan['annual_rate_pct'] + points:g}% instead of {money(old)} "
                     f"at {proposed_loan['annual_rate_pct']:g}% (+{money(new - old)}). It isn't "
                     "in the numbers above because you haven't taken it.")
    if not rate_lines:
        has_loans = bool(base["loans"])
        if proposed_loan:
            notes.append("Your current loans have fixed rates, so their payments don't change."
                         if has_loans else
                         "You have no current loans, so only the proposed loan is affected.")
        else:
            notes.append(("Your loans have fixed rates" if has_loans else "You have no loans")
                         + " and there's no saved proposed loan, so higher interest rates "
                         "wouldn't change anything.")
    return notes


def describe_runway(runway):
    """Runway in words: "about 8.9 months" or "no limit"."""
    return "no limit" if runway is None else f"about {runway:.1f} months"


def describe_month(found):
    """ "Mar 2027" or "not within the forecast" for a breach or zero-cash month."""
    return "not within the forecast" if found is None else month_label(found["month"])


def summarize(result):
    """A plain-English summary of baseline vs scenario."""
    before, after = result["baseline"], result["scenario"]
    if result["monthly_change"] == 0 and before["cash"] == after["cash"]:
        return f"{result['name']}: no change to your numbers."
    changes = []
    if result["monthly_change"] != 0:
        changes.append(f"average net cash flow would go from {money(before['net_cash_flow'])} "
                       f"to {money(after['net_cash_flow'])} a month")
    if after["cash"] != before["cash"]:
        changes.append(f"cash would drop from {money(before['cash'])} to "
                       f"{money(after['cash'])} right away")
    text = (f"{result['name']}: " + " and ".join(changes) + ". Runway would go from "
            f"{describe_runway(before['runway_months'])} to "
            f"{describe_runway(after['runway_months'])}.")
    if after["cushion_breach"] and after["cushion_breach"] != before["cushion_breach"]:
        text += (f" Cash would fall below your cushion in "
                 f"{month_label(after['cushion_breach']['month'])}.")
    if after["zero_cash"] and after["zero_cash"] != before["zero_cash"]:
        text += f" Cash would run out in {month_label(after['zero_cash']['month'])}."
    if after["cushion_breach"] is None:
        text += " Cash would stay above your cushion for the whole forecast."
    return text


def scenario_assumptions(base, settings):
    """The assumptions behind every scenario, in plain English."""
    return [
        f"The baseline is your cash forecast, based on {period_text(base['lookback'])} (see "
        "the Cash forecast screen for its assumptions).",
        "Each change is worked out from your average month and applies to every month of the "
        f"{len(base['forecast']['months'])}-month forecast, starting next month.",
        "One-time costs are paid right away.",
        f"Your cash cushion stays at {money(base['cushion'])}, the level based on your current "
        "costs.",
        "Higher interest rates re-price variable-rate loans: their remaining balance at the new "
        "rate over the months left.",
        f"Debt coverage (DSCR) uses average operating income ({money(base['operating_income'])} "
        "a month now) and loan payments.",
    ]


def latest_proposed_loan(saved_decisions):
    """The proposed loan from the most recently saved funding comparison, or None."""
    for record in reversed(saved_decisions):
        if record.get("proposed_loan"):
            return record["proposed_loan"]
    return None


# ---------------------------------------------------------------------------
# Saving scenarios (scenarios.json: {"scenarios": [record, ...]})
# ---------------------------------------------------------------------------

def scenario_record(result, assumptions):
    """A saveable summary of a scenario result."""
    return {"name": result["name"], "adjustments": result["adjustments"],
            "changes": result["changes"], "monthly_change": result["monthly_change"],
            "baseline": result["baseline"], "scenario": result["scenario"],
            "notes": result["notes"], "summary": result["summary"], "assumptions": assumptions}


def load_scenarios(folder):
    """Return the saved scenarios, oldest first ([] if none yet). StorageError if damaged."""
    data = storage.read_json(Path(folder) / storage.SCENARIOS_FILE, default={"scenarios": []})
    scenarios = data.get("scenarios") if isinstance(data, dict) else None
    if not isinstance(scenarios, list):
        raise storage.StorageError(DAMAGED_SCENARIOS_MESSAGE)
    for record in scenarios:
        if not (isinstance(record, dict) and isinstance(record.get("name"), str)
                and isinstance(record.get("summary"), str)):
            raise storage.StorageError(DAMAGED_SCENARIOS_MESSAGE)
    return scenarios


def save_scenario(folder, record, today=None):
    """Add a scenario to scenarios.json, dated today, and record it in the audit log."""
    scenarios = load_scenarios(folder)
    scenarios.append(dict(record, saved_on=(today or date.today()).isoformat()))
    storage.write_json(Path(folder) / storage.SCENARIOS_FILE, {"scenarios": scenarios})
    storage.append_audit(folder, "scenario_saved", record["summary"])

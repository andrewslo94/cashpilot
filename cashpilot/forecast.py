"""
Cash forecast and runway (Feature 4): how long cash will last, and when it
might run short. The formulas follow spec section 6.4 and CLAUDE.md
section 15.1 (items 1, 3, and 8).

Two different questions, two calculations:
  1. Runway (how long cash lasts at the current pace) uses the business's
     ACTUAL average net cash flow over the lookback months: all money in and
     out, including one-time purchases, but not transfers between its own
     accounts or investment/loan money received.
       Burn rate = -(average net cash flow) when that's negative, else 0
       Runway    = current cash / burn rate   (no limit if burn is 0)
  2. The 12-month projection repeats an "average month" forward:
       - revenue = the lookback average, growing by monthly_growth_rate
       - every other repeating category = its lookback average
       - loan payments come from the profile's loans and stop when each is
         paid off (if no loans are entered, the past average payment is used)
       - one-time equipment purchases (capex), transfers, and investment or
         loan money received are NOT projected
       Ending cash(m) = Ending cash(m-1) + cash in(m) - cash out(m)

The cash cushion is the safety level the owner wants to stay above:
  Cushion = min_cash_cushion_months x average monthly operating costs
            (cost of goods + operating expenses + payroll + tax)

Every result comes with a plain-English list of the assumptions used.
"""

from cashpilot import statements
from cashpilot.statements import category_type, month_label

# Category types repeated in the projection besides revenue. Debt service is
# handled through the loans; capex, transfers, and financing aren't projected.
REPEATING_COST_TYPES = ["cogs", "operating_expense", "payroll", "tax", "owner_draw",
                        "uncategorized"]
# Types left out of net cash flow (CLAUDE.md section 15.1, item 1).
NOT_CASH_FLOW_TYPES = ["transfer", "financing"]
# "Operating outflows" for the cash cushion (CLAUDE.md section 15.1, item 8).
OPERATING_OUTFLOW_TYPES = ["cogs", "operating_expense", "payroll", "tax"]

LIMITED_DATA_MONTHS = 3        # fewer complete months than this -> "limited data" warning
CUSHION_CRITICAL_MONTHS = 2    # falling below the cushion this soon is critical (spec 6.6)


# ---------------------------------------------------------------------------
# The months used, and cash at a point in time
# ---------------------------------------------------------------------------

def lookback_months(transactions, settings, month=None):
    """
    The last `forecast_lookback_months` complete months, ending with `month`
    (default: the latest complete month). Fewer if the data is shorter.
    Returns [] if there's no complete month.
    """
    complete = statements.complete_months(transactions)
    if month is not None:
        complete = [m for m in complete if m <= month]
    return complete[-settings["forecast_lookback_months"]:]


def cash_at_month_end(profile, transactions, types, month):
    """
    Cash at the end of a month: opening cash plus the transactions after the
    opening cash date, up to the month's last day. None if the month ends
    before the opening cash date, because the balance then isn't known.
    """
    month_end = f"{month}-{statements.days_in_month(month):02d}"
    if month_end < profile["opening_cash_date"]:
        return None
    up_to_month_end = [t for t in transactions if t["date"] <= month_end]
    return statements.current_cash(profile, up_to_month_end, types)


# ---------------------------------------------------------------------------
# Averages, burn rate, runway, and cushion
# ---------------------------------------------------------------------------

def average_net_cash_flow(transactions, types, months):
    """Average monthly money in minus money out, without transfers or investment/loan money."""
    totals = statements.category_totals(transactions, months)
    net = sum(amount for category, amount in totals.items()
              if category_type(types, category) not in NOT_CASH_FLOW_TYPES)
    return net / len(months)


def burn_rate(average_net_cash_flow_amount):
    """How much cash is used up each month: -(average net cash flow) if negative, else 0."""
    return -average_net_cash_flow_amount if average_net_cash_flow_amount < 0 else 0.0


def runway_months(cash, burn):
    """Months until cash runs out at this burn rate, or None if there's no burn."""
    if burn <= 0:
        return None
    return max(cash, 0.0) / burn


def average_operating_outflows(transactions, types, months):
    """Average monthly cost of goods + operating expenses + payroll + tax."""
    totals = statements.category_totals(transactions, months)
    costs = statements.cost_lines(totals, types, OPERATING_OUTFLOW_TYPES)
    return sum(costs.values()) / len(months)


def cash_position(profile, transactions, types, settings, month):
    """
    Cash, burn rate, and runway as of the end of one month (used for the
    burn and runway KPIs). Returns None if there's no complete month to use.
    """
    months = lookback_months(transactions, settings, month)
    if not months:
        return None
    cash = cash_at_month_end(profile, transactions, types, month)
    average = average_net_cash_flow(transactions, types, months)
    burn = burn_rate(average)
    return {
        "month": month,
        "months": months,
        "cash": cash,
        "average_net_cash_flow": average,
        "burn_rate": burn,
        "runway_months": None if cash is None else runway_months(cash, burn),
    }


# ---------------------------------------------------------------------------
# The projection
# ---------------------------------------------------------------------------

def baseline(transactions, types, months):
    """
    The "average month" over the lookback. Returns (revenue, other_lines):
    average revenue, and {category: signed average} for every other repeating
    category (money in is +, money out is -).
    """
    totals = statements.category_totals(transactions, months)
    revenue = 0.0
    other_lines = {}
    for category, total in totals.items():
        type_name = category_type(types, category)
        if type_name == "revenue":
            revenue += total / len(months)
        elif type_name in REPEATING_COST_TYPES:
            other_lines[category] = total / len(months)
    return revenue, other_lines


def past_loan_payment(transactions, types, months):
    """Average monthly loan payments (debt service) over the months, as a positive number."""
    totals = statements.category_totals(transactions, months)
    return sum(statements.cost_lines(totals, types, ["debt_service"]).values()) / len(months)


def loan_payments_by_month(loans, horizon):
    """Total loan payment for each future month (1..horizon). A loan stops when it's paid off."""
    payments = []
    for number in range(1, horizon + 1):
        payments.append(sum(loan["monthly_payment"] for loan in loans
                            if number <= loan["remaining_months"]))
    return payments


def first_month_below(rows, level):
    """The first projected month whose ending cash is below `level`, or None."""
    for row in rows:
        if row["ending_cash"] < level:
            return row
    return None


def build_forecast(profile, transactions, types, settings):
    """
    The full cash forecast (formulas at the top of this file). Returns None
    if there isn't a complete month of data yet. Otherwise a dictionary with:
      lookback, limited_data, start_cash, average_net_cash_flow, burn_rate,
      runway_months, average_operating_outflows, cushion, below_cushion_now,
      revenue_baseline, other_lines, months (one row per projected month:
      number, month, cash_in, cash_out, net, ending_cash), cushion_breach and
      zero_cash (the first such row, or None), and assumptions (a list of text).
    """
    months = lookback_months(transactions, settings)
    if not months:
        return None
    start_cash = statements.current_cash(profile, transactions, types)
    horizon = settings["forecast_horizon_months"]
    growth = settings["monthly_growth_rate"]

    revenue, other_lines = baseline(transactions, types, months)
    other_in = sum(amount for amount in other_lines.values() if amount > 0)
    other_out = -sum(amount for amount in other_lines.values() if amount < 0)
    if profile["loans"]:
        payments = loan_payments_by_month(profile["loans"], horizon)
        past_payment = None
    else:
        past_payment = past_loan_payment(transactions, types, months)
        payments = [past_payment] * horizon        # the same amount every month

    rows = []
    ending = start_cash
    month = months[-1]
    for number in range(1, horizon + 1):
        month = statements.next_month(month)
        cash_in = revenue * (1 + growth) ** number + other_in
        cash_out = other_out + payments[number - 1]
        ending = ending + cash_in - cash_out
        rows.append({"number": number, "month": month, "cash_in": cash_in,
                     "cash_out": cash_out, "net": cash_in - cash_out, "ending_cash": ending})

    average = average_net_cash_flow(transactions, types, months)
    burn = burn_rate(average)
    outflows = average_operating_outflows(transactions, types, months)
    cushion = settings["min_cash_cushion_months"] * outflows
    result = {
        "lookback": months,
        "limited_data": len(statements.complete_months(transactions)) < LIMITED_DATA_MONTHS,
        "start_cash": start_cash,
        "average_net_cash_flow": average,
        "burn_rate": burn,
        "runway_months": runway_months(start_cash, burn),
        "average_operating_outflows": outflows,
        "cushion": cushion,
        "below_cushion_now": start_cash < cushion,
        "revenue_baseline": revenue,
        "other_lines": other_lines,
        "months": rows,
        "cushion_breach": first_month_below(rows, cushion),
        "zero_cash": first_month_below(rows, 0),
    }
    result["assumptions"] = forecast_assumptions(result, profile, settings, past_payment)
    return result


def forecast_assumptions(forecast, profile, settings, past_payment):
    """The assumptions behind a forecast, in plain English (spec: always shown)."""
    months = forecast["lookback"]
    if len(months) == 1:
        based_on = f"your last complete month, {month_label(months[0])}"
    else:
        based_on = (f"your last {len(months)} complete months, {month_label(months[0])} to "
                    f"{month_label(months[-1])}")
    lines = [f"Averages are based on {based_on}."]

    growth = settings["monthly_growth_rate"] * 100
    if growth == 0:
        lines.append("Revenue stays at its average (0% growth a month). You can change the growth "
                     "rate in Settings > Alert thresholds and assumptions.")
    else:
        direction = "grows" if growth > 0 else "falls"
        lines.append(f"Revenue {direction} {abs(growth):.1f}% a month from its average.")
    lines.append("Every other repeating category stays at its average. One-time equipment "
                 "purchases, transfers between your own accounts, and investment or loan money "
                 "received are not projected.")
    if any(category == "Uncategorized" for category in forecast["other_lines"]):
        lines.append("Uncategorized transactions are included at their average.")

    if profile["loans"]:
        for loan in profile["loans"]:
            lines.append(f"Loan payment: {loan['name']}, ${loan['monthly_payment']:,.2f} a month "
                         f"for {loan['remaining_months']} more months.")
    elif past_payment:
        lines.append(f"No loans are entered in your profile, so your average past loan payment "
                     f"(${past_payment:,.0f} a month) is assumed to continue.")
    else:
        lines.append("No loan payments.")

    lines.append(f"Starts from current cash of ${forecast['start_cash']:,.0f}.")
    lines.append("Burn rate and runway use your actual average net cash flow for the same months: "
                 "all money in and out, including one-time purchases, but not transfers or "
                 "investment and loan money received.")
    lines.append(f"Cash cushion = {settings['min_cash_cushion_months']:g} months x average "
                 f"operating costs of ${forecast['average_operating_outflows']:,.0f} a month "
                 "(cost of goods, operating expenses, payroll, and taxes).")
    return lines


# ---------------------------------------------------------------------------
# How serious is it? (thresholds from spec section 6.6; flags are built in Step 8)
# ---------------------------------------------------------------------------

def runway_level(forecast, settings):
    """'critical', 'warning', or 'ok' for the runway. Cash-flow positive is 'ok'."""
    runway = forecast["runway_months"]
    if runway is None:
        return "ok"
    if runway < settings["runway_critical_months"]:
        return "critical"
    if runway < settings["runway_warning_months"]:
        return "warning"
    return "ok"


def cushion_level(forecast):
    """
    'critical' if cash falls below the cushion within 2 months, 'warning' if
    later in the forecast, 'ok' if it never does.
    """
    breach = forecast["cushion_breach"]
    if breach is None:
        return "ok"
    return "critical" if breach["number"] <= CUSHION_CRITICAL_MONTHS else "warning"

"""
Decision lab (Feature 6): compare where to put money and how to pay for it.

6A. Capital allocation: compare 1 to 4 options side by side.
  - Investment or purchase: upfront cost, extra monthly money in (revenue or
    savings), extra monthly cost, useful life, optional salvage value. It can
    be paid from cash or with a new loan.
  - New hire: monthly salary + burden rate (payroll taxes and benefits), the
    monthly revenue or savings the person brings (may be 0), and a start month.
  - Debt paydown: one extra payment on an existing loan now. The monthly
    payment stays the same, so the loan ends sooner and the later payments
    are saved.
  For each: NPV, IRR, payback, cash after the upfront cost, the lowest cash in
  the next 12 months, the new runway, and the criteria check (spec section 6.7).
  NPV, IRR, and payback judge each option's OWN cash flows; a loan used to pay
  for it changes the cash, runway, and debt coverage results instead.

6B. Funding: for one amount, compare a bank loan, a line of credit (simplified:
  interest only), and equity (selling part of the company).

CashPilot never says what to do. It checks each option against the owner's own
criteria and explains the trade-offs (spec section 2.5). Every result comes
with its assumptions. Comparisons can be saved to decisions.json.
"""

from datetime import date
from pathlib import Path

from cashpilot import finance_math as fm
from cashpilot import forecast, risk, storage
from cashpilot.risk import money, period_text

MAX_OPTIONS = 4
MAX_MONTHS = 600                   # 50 years: longer than any small-business plan
MAX_AMOUNT = 1_000_000_000_000     # a sanity limit for typed amounts
RANKING_NOTE = ("Ranked by NPV, with your criteria checked for each. This is decision support, "
                "not advice.")
KIND_LABELS = {"investment": "Investment / purchase", "hire": "New hire",
               "paydown": "Debt paydown"}
DAMAGED_DECISIONS_MESSAGE = (f"{storage.DECISIONS_FILE} is damaged: it should hold a list of "
                             "saved decisions.")


class DecisionError(Exception):
    """One or more input problems the owner can fix. `problems` is a list of messages."""

    def __init__(self, problems):
        if isinstance(problems, str):
            problems = [problems]
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


# ---------------------------------------------------------------------------
# Checking inputs
# ---------------------------------------------------------------------------

def is_between(value, low, high, whole=False):
    """True if value is a real number from low to high (and a whole number if whole=True)."""
    if not fm.is_finite_number(value):
        return False
    if whole and value != int(value):
        return False
    return low <= value <= high


def loan_term_problems(amount, annual_rate_pct, months, label="Loan"):
    """Problems with a loan's amount, rate, or term ([] if they're fine)."""
    problems = []
    if not is_between(amount, 0, MAX_AMOUNT) or amount <= 0:
        problems.append(f"{label} amount must be more than $0.")
    if not is_between(annual_rate_pct, 0, 100):
        problems.append(f"{label} interest rate must be from 0% to 100%.")
    if not is_between(months, 1, MAX_MONTHS, whole=True):
        problems.append(f"{label} term must be a whole number of months from 1 to {MAX_MONTHS}.")
    return problems


def name_problem(name):
    """A message if the option has no name, or None."""
    if not isinstance(name, str) or not name.strip():
        return "Give the option a short name."
    return None


def raise_if(problems):
    """Raise DecisionError listing every problem, or do nothing if there are none."""
    problems = [problem for problem in problems if problem]
    if problems:
        raise DecisionError(problems)


# ---------------------------------------------------------------------------
# 6A: building the options
# ---------------------------------------------------------------------------

def investment_option(name, upfront, monthly_in, monthly_cost, life_months, salvage=0.0,
                      loan=None):
    """
    An investment or purchase. `loan` is None (paid from cash) or
    {"annual_rate_pct": ..., "months": ...} to borrow the whole upfront cost.
    Raises DecisionError listing every problem.
    """
    problems = [name_problem(name)]
    if not is_between(upfront, 0, MAX_AMOUNT):
        problems.append("Upfront cost must be $0 or more.")
    if not is_between(monthly_in, 0, MAX_AMOUNT):
        problems.append("Extra money in each month must be $0 or more.")
    if not is_between(monthly_cost, 0, MAX_AMOUNT):
        problems.append("Extra cost each month must be $0 or more.")
    if not is_between(life_months, 1, MAX_MONTHS, whole=True):
        problems.append(f"Useful life must be a whole number of months from 1 to {MAX_MONTHS}.")
    if not is_between(salvage, 0, MAX_AMOUNT):
        problems.append("Salvage value must be $0 or more.")
    if loan is not None:
        problems += loan_term_problems(upfront, loan.get("annual_rate_pct"), loan.get("months"),
                                       label="Loan")
    raise_if(problems)
    flow = monthly_in - monthly_cost
    return {
        "kind": "investment", "name": name.strip(), "upfront": float(upfront),
        "flows": [flow] * int(life_months), "salvage": float(salvage),
        "monthly_impact": flow, "loan": loan,
        "details": {"monthly_in": monthly_in, "monthly_cost": monthly_cost},
    }


def hire_option(name, monthly_salary, burden_pct, monthly_benefit, start_month, months,
                hiring_cost=0.0):
    """
    A new hire, looked at over `months` months. Their monthly cost is salary x
    (1 + burden %). Before `start_month` nothing happens. `monthly_benefit` is
    the revenue or savings they bring (may be 0). Raises DecisionError.
    """
    problems = [name_problem(name)]
    if not is_between(monthly_salary, 0, MAX_AMOUNT) or monthly_salary <= 0:
        problems.append("Monthly salary must be more than $0.")
    if not is_between(burden_pct, 0, 100):
        problems.append("Burden rate must be from 0% to 100%.")
    if not is_between(monthly_benefit, 0, MAX_AMOUNT):
        problems.append("Monthly revenue or savings from the hire must be $0 or more.")
    if not is_between(months, 1, MAX_MONTHS, whole=True):
        problems.append(f"Months to look at must be a whole number from 1 to {MAX_MONTHS}.")
    elif not is_between(start_month, 1, months, whole=True):
        problems.append(f"Start month must be a whole number from 1 to {months}.")
    if not is_between(hiring_cost, 0, MAX_AMOUNT):
        problems.append("One-time hiring cost must be $0 or more.")
    raise_if(problems)
    loaded_cost = monthly_salary * (1 + burden_pct / 100)
    impact = monthly_benefit - loaded_cost
    flows = [0.0 if month < start_month else impact for month in range(1, int(months) + 1)]
    return {
        "kind": "hire", "name": name.strip(), "upfront": float(hiring_cost), "flows": flows,
        "salvage": 0.0, "monthly_impact": impact, "loan": None,
        "details": {"monthly_salary": monthly_salary, "burden_pct": burden_pct,
                    "loaded_cost": loaded_cost, "monthly_benefit": monthly_benefit,
                    "start_month": int(start_month)},
    }


def paydown_option(name, loan, extra_payment):
    """
    Pay `extra_payment` off an existing loan (from the profile) now. The monthly
    payment stays the same, so the loan is paid off sooner; the payments no
    longer needed at the end are this option's cash flows.
    Raises DecisionError.
    """
    problems = [name_problem(name)]
    if not is_between(extra_payment, 0, MAX_AMOUNT) or extra_payment <= 0:
        problems.append("Extra payment must be more than $0.")
    elif extra_payment > loan["balance"] + 0.005:
        problems.append(f"Extra payment can't be more than the loan's balance "
                        f"({money(loan['balance'], cents=True)}).")
    raise_if(problems)

    rate, payment = loan["annual_rate_pct"], loan["monthly_payment"]
    original = fm.amortization_schedule(loan["balance"], rate, payment)
    remaining = loan["balance"] - extra_payment
    new = fm.amortization_schedule(remaining, rate, payment) if remaining > 0.005 else []
    flows = []
    for index, row in enumerate(original):
        new_payment = new[index]["payment"] if index < len(new) else 0.0
        flows.append(row["payment"] - new_payment)      # money no longer paid that month
    interest_saved = (sum(row["interest"] for row in original)
                      - sum(row["interest"] for row in new))
    return {
        "kind": "paydown", "name": name.strip(), "upfront": float(extra_payment),
        "flows": flows, "salvage": 0.0,
        "monthly_impact": 0.0,       # nothing changes month to month until the loan ends early
        "loan": None,
        "details": {"loan_name": loan["name"], "monthly_payment": payment,
                    "original_months": len(original), "new_months": len(new),
                    "months_saved": len(original) - len(new),
                    "interest_saved": interest_saved},
    }


# ---------------------------------------------------------------------------
# The starting point every decision is measured against
# ---------------------------------------------------------------------------

def starting_point(profile, transactions, types, settings):
    """
    The business's numbers today: cash, the forecast, the cushion, average
    operating income and debt payments (for DSCR), and average monthly
    operating inflow (revenue). None if there isn't a complete month of data.
    """
    result = forecast.build_forecast(profile, transactions, types, settings)
    if result is None:
        return None
    dscr, operating_income, debt = risk.debt_service_coverage(
        transactions, types, result["lookback"], profile["loans"])
    return {
        "cash": result["start_cash"],
        "average_net_cash_flow": result["average_net_cash_flow"],
        "runway_months": result["runway_months"],
        "cushion": result["cushion"],
        "forecast": [row["ending_cash"] for row in result["months"]],   # month 1, 2, ...
        "lookback": result["lookback"],
        "operating_income": operating_income,
        "debt_service": debt,
        "dscr": dscr,
        "operating_inflow": result["revenue_baseline"],
    }


def runway_after(cash, average_net_cash_flow):
    """Runway in months for this cash and average monthly net cash flow (None = no limit)."""
    return forecast.runway_months(cash, forecast.burn_rate(average_net_cash_flow))


# ---------------------------------------------------------------------------
# 6A: evaluating and comparing options
# ---------------------------------------------------------------------------

def option_cash_in_month(option, number, loan_payment):
    """
    The option's effect on cash in forecast month `number`: its own flow (plus
    salvage at the end of its life), less any loan payment that month.
    """
    flows = option["flows"]
    flow = flows[number - 1] if number <= len(flows) else 0.0
    if number == len(flows):
        flow += option["salvage"]
    if option["loan"] is not None and number <= option["loan"]["months"]:
        flow -= loan_payment
    return flow


def evaluate_option(option, start, settings):
    """All the numbers for one option, plus its criteria check (spec sections 6.5 and 6.7)."""
    upfront, flows, salvage = option["upfront"], option["flows"], option["salvage"]
    loan = option["loan"]
    loan_payment = (fm.loan_payment(upfront, loan["annual_rate_pct"], loan["months"])
                    if loan else 0.0)
    upfront_cash = 0.0 if loan else upfront          # a loan pays the upfront cost

    cash_after = start["cash"] - upfront_cash
    lowest_cash = cash_after
    added = 0.0
    for number, ending_cash in enumerate(start["forecast"], start=1):
        added += option_cash_in_month(option, number, loan_payment)
        lowest_cash = min(lowest_cash, ending_cash - upfront_cash + added)

    cash_impact = option["monthly_impact"] - loan_payment
    dscr_after = None
    if loan:
        dscr_after = ((start["operating_income"] + option["monthly_impact"])
                      / (start["debt_service"] + loan_payment))
    result = {
        "name": option["name"], "kind": option["kind"], "option": option,
        "upfront": upfront, "upfront_cash": upfront_cash, "loan_payment": loan_payment,
        "monthly_impact": option["monthly_impact"], "cash_impact": cash_impact,
        "npv": fm.npv(upfront, flows, settings["default_discount_rate"], salvage),
        "irr": fm.irr(upfront, flows, salvage),
        "payback_months": fm.payback_months(upfront, flows),
        "life_months": len(flows),
        "cash_after": cash_after,
        "lowest_cash": lowest_cash,
        "runway_months": runway_after(cash_after, start["average_net_cash_flow"] + cash_impact),
        "dscr_after": dscr_after,
    }
    result["criteria"] = option_criteria(result, start, settings)
    result["meets_all"] = all(row["passed"] for row in result["criteria"]
                              if row["passed"] is not None)
    return result


def option_criteria(result, start, settings):
    """
    The criteria check (spec section 6.7). Each row has label, passed (True,
    False, or None for "not applicable"), and detail (the numbers).
    """
    limit = min(result["life_months"], settings["max_payback_months"])
    payback = result["payback_months"]
    rows = [
        {"label": "NPV above $0", "passed": result["npv"] > 0,
         "detail": f"NPV {money(result['npv'])} at a {settings['default_discount_rate']:g}% "
                   "yearly discount rate"},
        {"label": f"Pays back within {limit} months", "passed": payback is not None
         and payback <= limit,
         "detail": (f"Pays back in {payback} months" if payback is not None
                    else f"Doesn't pay back within its {result['life_months']} months")},
        {"label": "Keeps cash above your cushion",
         "passed": result["lowest_cash"] >= start["cushion"],
         "detail": f"Lowest cash in the next 12 months: {money(result['lowest_cash'])} vs a "
                   f"cushion of {money(start['cushion'])}"},
    ]
    if result["dscr_after"] is None:
        rows.append({"label": f"Debt coverage (DSCR) at least {settings['min_dscr']:g}",
                     "passed": None, "detail": "Not applicable: paid from cash"})
    else:
        rows += debt_checks(result["loan_payment"], result["dscr_after"], start, settings)
    return rows


def debt_checks(monthly_cost, dscr_after, start, settings):
    """
    The two affordability checks for new debt (spec sections 6.7 and 6B):
    DSCR at least min_dscr, and the payment at most max_loan_payment_pct_of_inflow
    of average monthly operating inflow.
    """
    rows = [{"label": f"Debt coverage (DSCR) at least {settings['min_dscr']:g}",
             "passed": dscr_after >= settings["min_dscr"],
             "detail": f"DSCR would be {dscr_after:.2f} (your minimum is "
                       f"{settings['min_dscr']:g})"}]
    limit = settings["max_loan_payment_pct_of_inflow"]
    inflow = start["operating_inflow"]
    label = f"Payment at most {limit:g}% of average monthly operating inflow"
    if inflow > 0:
        share = monthly_cost / inflow * 100
        rows.append({"label": label, "passed": share <= limit,
                     "detail": f"the payment of {money(monthly_cost)} would be {share:.1f}% "
                               f"of {money(inflow)} (your maximum is {limit:g}%)"})
    else:
        rows.append({"label": label, "passed": False,
                     "detail": "There's no operating inflow (revenue) to pay it from"})
    return rows


def compare_options(options, start, settings):
    """Evaluate 1 to 4 options and return them ranked by NPV, highest first."""
    if not 1 <= len(options) <= MAX_OPTIONS:
        raise DecisionError(f"Compare from 1 to {MAX_OPTIONS} options.")
    results = [evaluate_option(option, start, settings) for option in options]
    return sorted(results, key=lambda result: -result["npv"])


def capital_assumptions(start, settings, options):
    """The assumptions behind a capital comparison, in plain English."""
    monthly = fm.monthly_discount_rate(settings["default_discount_rate"]) * 100
    lines = [
        f"Starting point: cash of {money(start['cash'])}, average net cash flow of "
        f"{money(start['average_net_cash_flow'])} a month ({period_text(start['lookback'])}), "
        f"and a cash cushion of {money(start['cushion'])}.",
        f"NPV uses your {settings['default_discount_rate']:g}% yearly discount rate "
        f"({monthly:.3f}% a month). NPV, IRR, and payback use only each option's own cash flows, "
        "not how it's paid for.",
        "Each option's monthly amounts stay the same every month (no growth or inflation).",
        "The cushion check adds each option's cash flows, and any loan payments, to your "
        f"{len(start['forecast'])}-month cash forecast.",
        "Runway uses your average net cash flow plus each option's monthly effect.",
        f"Payback must be within the option's life and at most "
        f"{settings['max_payback_months']:g} months (your setting).",
    ]
    kinds = {option["kind"] for option in options}
    if "hire" in kinds:
        lines.append("A new hire costs salary plus the burden rate for payroll taxes and "
                     f"benefits (your default is {settings['payroll_burden_pct']:g}%).")
    if "paydown" in kinds:
        lines.append("Debt paydown is one extra payment now. The monthly payment stays the "
                     "same, so the loan ends sooner.")
    if any(option["loan"] for option in options):
        lines.append(f"A loan-funded option borrows its whole upfront cost. Its debt coverage "
                     f"uses average operating income of {money(start['operating_income'])} a "
                     "month plus the option's monthly effect.")
    return lines


# ---------------------------------------------------------------------------
# 6B: funding comparison
# ---------------------------------------------------------------------------

def failed_reasons(checks):
    """The details of the checks that failed, for a plain-English summary."""
    return [row["detail"] for row in checks if row["passed"] is False]


def criteria_sentence(checks):
    """ "Meets your criteria." or "Does not meet your criteria because ..." """
    reasons = failed_reasons(checks)
    if not reasons:
        return "Meets your affordability criteria."
    return "Does not meet your criteria because: " + "; ".join(reasons) + "."


def runway_sentence(runway):
    """A sentence about runway after the funding."""
    if runway is None:
        return "Cash flow stays positive afterwards."
    return f"Runway would be about {runway:.1f} months."


def loan_funding(amount, annual_rate_pct, months, start, settings):
    """A bank or SBA-style term loan: payment, interest, DSCR, runway, and affordability."""
    raise_if(loan_term_problems(amount, annual_rate_pct, months))
    payment = fm.loan_payment(amount, annual_rate_pct, months)
    total_interest = payment * months - amount
    dscr_after = start["operating_income"] / (start["debt_service"] + payment)
    checks = debt_checks(payment, dscr_after, start, settings)
    cash_after = start["cash"] + amount
    runway = runway_after(cash_after, start["average_net_cash_flow"] - payment)
    summary = (f"The loan keeps 100% ownership but adds {money(payment)} a month in payments for "
               f"{months} months ({money(total_interest)} of interest in total). Debt coverage "
               f"(DSCR) would be {dscr_after:.2f}. {runway_sentence(runway)} "
               f"{criteria_sentence(checks)}")
    return {"name": "Bank loan", "kind": "loan", "amount": amount,
            "annual_rate_pct": annual_rate_pct, "months": months, "monthly_cost": payment,
            "total_interest": total_interest, "ownership_sold_pct": 0.0, "post_money": None,
            "cash_after": cash_after, "runway_months": runway, "dscr_after": dscr_after,
            "checks": checks, "meets_all": not failed_reasons(checks), "summary": summary}


def credit_line_funding(amount, annual_rate_pct, start, settings):
    """A line of credit, simplified: interest only on the amount drawn."""
    problems = []
    if not is_between(amount, 0, MAX_AMOUNT) or amount <= 0:
        problems.append("Line of credit amount must be more than $0.")
    if not is_between(annual_rate_pct, 0, 100):
        problems.append("Line of credit interest rate must be from 0% to 100%.")
    raise_if(problems)
    interest = fm.credit_line_interest(amount, annual_rate_pct)
    dscr_after = start["operating_income"] / (start["debt_service"] + interest)
    checks = debt_checks(interest, dscr_after, start, settings)
    cash_after = start["cash"] + amount
    runway = runway_after(cash_after, start["average_net_cash_flow"] - interest)
    summary = (f"The line of credit keeps 100% ownership and costs about {money(interest)} a "
               f"month in interest while {money(amount)} is drawn (simplified: interest only; "
               f"the {money(amount)} still has to be paid back). Debt coverage (DSCR) would be "
               f"{dscr_after:.2f}. {runway_sentence(runway)} {criteria_sentence(checks)}")
    return {"name": "Line of credit", "kind": "credit_line", "amount": amount,
            "annual_rate_pct": annual_rate_pct, "months": None, "monthly_cost": interest,
            "total_interest": None, "ownership_sold_pct": 0.0, "post_money": None,
            "cash_after": cash_after, "runway_months": runway, "dscr_after": dscr_after,
            "checks": checks, "meets_all": not failed_reasons(checks), "summary": summary}


def equity_funding(amount, pre_money, start):
    """Equity: no repayments, but part of the company is sold for good."""
    problems = []
    if not is_between(amount, 0, MAX_AMOUNT) or amount <= 0:
        problems.append("Equity amount must be more than $0.")
    if not is_between(pre_money, 0, MAX_AMOUNT) or pre_money <= 0:
        problems.append("Pre-money valuation must be more than $0.")
    raise_if(problems)
    post_money, sold_pct = fm.equity_terms(amount, pre_money)
    cash_after = start["cash"] + amount
    runway = runway_after(cash_after, start["average_net_cash_flow"])
    summary = (f"Equity adds {money(amount)} with no repayments, but you permanently give up "
               f"{sold_pct:.1f}% of the company (post-money valuation {money(post_money)}). "
               f"{runway_sentence(runway)}")
    return {"name": "Equity", "kind": "equity", "amount": amount, "annual_rate_pct": None,
            "months": None, "monthly_cost": 0.0, "total_interest": None,
            "ownership_sold_pct": sold_pct, "post_money": post_money, "pre_money": pre_money,
            "cash_after": cash_after, "runway_months": runway, "dscr_after": start["dscr"],
            "checks": [], "meets_all": None, "summary": summary}


def compare_funding(amount, start, settings, loan_terms=None, credit_rate_pct=None,
                    pre_money=None):
    """
    Compare ways to raise `amount`. loan_terms is {"annual_rate_pct", "months"};
    each of the three can be left out (None). Returns the list of results.
    Raises DecisionError listing every problem.
    """
    if loan_terms is None and credit_rate_pct is None and pre_money is None:
        raise DecisionError("Choose at least one way to raise the money.")
    results = []
    problems = []        # collect every problem, so the owner can fix them all at once
    if loan_terms is not None:
        try:
            results.append(loan_funding(amount, loan_terms.get("annual_rate_pct"),
                                        loan_terms.get("months"), start, settings))
        except DecisionError as error:
            problems += error.problems
    if credit_rate_pct is not None:
        try:
            results.append(credit_line_funding(amount, credit_rate_pct, start, settings))
        except DecisionError as error:
            problems += error.problems
    if pre_money is not None:
        try:
            results.append(equity_funding(amount, pre_money, start))
        except DecisionError as error:
            problems += error.problems
    raise_if(problems)
    return results


def funding_assumptions(start, settings):
    """The assumptions behind a funding comparison, in plain English."""
    return [
        f"Starting point: cash of {money(start['cash'])} and average net cash flow of "
        f"{money(start['average_net_cash_flow'])} a month ({period_text(start['lookback'])}).",
        f"Debt coverage (DSCR) = average monthly operating income "
        f"({money(start['operating_income'])}) / monthly debt payments "
        f"({money(start['debt_service'])} now), including the new ones.",
        f"Affordable means DSCR at least {settings['min_dscr']:g} and the payment at most "
        f"{settings['max_loan_payment_pct_of_inflow']:g}% of average monthly operating inflow "
        f"({money(start['operating_inflow'])}).",
        "The money raised is added to cash now. How you'd spend it isn't modeled.",
        "The line of credit is simplified: interest only on the amount drawn.",
        "Equity uses the pre-money valuation you entered.",
    ]


# ---------------------------------------------------------------------------
# Saving decisions (decisions.json: {"decisions": [record, ...]})
# ---------------------------------------------------------------------------

def capital_record(results, assumptions):
    """A saveable summary of a capital comparison."""
    options = []
    for result in results:
        option = result["option"]
        options.append({
            "name": result["name"], "kind": result["kind"], "upfront": result["upfront"],
            "loan": None if not option["loan"] else dict(option["loan"],
                                                         monthly_payment=result["loan_payment"]),
            "monthly_impact": result["monthly_impact"], "npv": result["npv"],
            "irr_pct": None if result["irr"] is None else result["irr"] * 100,
            "payback_months": result["payback_months"], "life_months": result["life_months"],
            "lowest_cash": result["lowest_cash"], "runway_months": result["runway_months"],
            "dscr_after": result["dscr_after"], "meets_all": result["meets_all"],
            "criteria": result["criteria"], "details": option["details"],
        })
    names = ", ".join(result["name"] for result in results)
    return {"type": "capital", "title": f"Compared: {names}", "ranking_note": RANKING_NOTE,
            "options": options, "assumptions": assumptions}


def funding_record(amount, results, assumptions):
    """A saveable summary of a funding comparison. Keeps the proposed loan's terms."""
    proposed_loan = None
    for result in results:
        if result["kind"] == "loan":       # saved so reports and stress tests can use it
            proposed_loan = {"amount": result["amount"],
                             "annual_rate_pct": result["annual_rate_pct"],
                             "months": result["months"], "monthly_payment": result["monthly_cost"]}
    options = [dict(result) for result in results]
    names = " vs ".join(result["name"].lower() for result in results)
    return {"type": "funding", "title": f"Funding {money(amount)}: {names}", "amount": amount,
            "options": options, "proposed_loan": proposed_loan, "assumptions": assumptions}


def load_decisions(folder):
    """Return the saved decisions, oldest first ([] if none yet). StorageError if damaged."""
    data = storage.read_json(Path(folder) / storage.DECISIONS_FILE, default={"decisions": []})
    decisions = data.get("decisions") if isinstance(data, dict) else None
    if not isinstance(decisions, list):
        raise storage.StorageError(DAMAGED_DECISIONS_MESSAGE)
    for record in decisions:
        if not (isinstance(record, dict) and isinstance(record.get("title"), str)
                and record.get("type") in ("capital", "funding")):
            raise storage.StorageError(DAMAGED_DECISIONS_MESSAGE)
    return decisions


def save_decision(folder, record, today=None):
    """Add a decision record to decisions.json, dated today, and record it in the audit log."""
    decisions = load_decisions(folder)
    decisions.append(dict(record, saved_on=(today or date.today()).isoformat()))
    storage.write_json(Path(folder) / storage.DECISIONS_FILE, {"decisions": decisions})
    storage.append_audit(folder, "decision_saved", record["title"])

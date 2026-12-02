"""
Finance math (spec section 6.5): loan payments, amortization schedules, NPV,
IRR, payback, and equity dilution.

These are small, standard formulas that the Decision lab (decisions.py) and
the stress tests use. They only use plain Python and the math module, so each
one can be checked against textbook examples in tests/test_finance_math.py.

Cash flows are monthly. A list like [100, 100, 100] means +$100 at the end of
months 1, 2, and 3. The upfront cost is paid at the start (month 0).
"""

import math


def monthly_rate_from_apr(annual_rate_pct):
    """A loan's monthly interest rate: the annual percentage rate / 12 (6% -> 0.005)."""
    return annual_rate_pct / 100 / 12


def monthly_discount_rate(annual_rate_pct):
    """
    The monthly rate that compounds to the annual discount rate:
    (1 + annual)^(1/12) - 1. For 10% a year that's about 0.797% a month.
    """
    return (1 + annual_rate_pct / 100) ** (1 / 12) - 1


def annualize(monthly_rate):
    """Turn a monthly rate into a yearly one: (1 + monthly)^12 - 1."""
    return (1 + monthly_rate) ** 12 - 1


def loan_payment(principal, annual_rate_pct, months):
    """
    Monthly payment on an amortizing loan: P = L x r / (1 - (1 + r)^-n),
    where r = annual rate / 12 and n = months. With 0% interest, P = L / n.
    Example: $10,000 at 6% for 12 months -> $860.66.
    """
    rate = monthly_rate_from_apr(annual_rate_pct)
    if rate == 0:
        return principal / months
    return principal * rate / (1 - (1 + rate) ** -months)


def amortization_schedule(balance, annual_rate_pct, payment, max_months=1200):
    """
    Month-by-month rows (month, payment, interest, principal, balance) until
    the loan is paid off. The last payment is just what's left. Raises
    ValueError if the payment doesn't cover the interest (the loan would
    never be paid off).
    """
    rate = monthly_rate_from_apr(annual_rate_pct)
    rows = []
    month = 0
    while balance > 0.005 and month < max_months:   # half a cent counts as paid off
        month += 1
        interest = balance * rate
        if payment <= interest:
            raise ValueError("The payment doesn't cover the interest, so the loan would never "
                             "be paid off.")
        paid = min(payment, balance + interest)
        principal = paid - interest
        balance -= principal
        rows.append({"month": month, "payment": paid, "interest": interest,
                     "principal": principal, "balance": max(balance, 0.0)})
    return rows


def npv(upfront, monthly_flows, annual_discount_pct, salvage=0.0):
    """
    Net present value (spec section 6.5):
      NPV = -upfront + sum of flow_t / (1 + r_m)^t for t = 1..life
            + salvage / (1 + r_m)^life
    where r_m is the monthly discount rate. Above $0 means the option earns
    more than the discount rate.
    """
    rate = monthly_discount_rate(annual_discount_pct)
    total = -upfront
    for month, flow in enumerate(monthly_flows, start=1):
        total += flow / (1 + rate) ** month
    total += salvage / (1 + rate) ** len(monthly_flows)
    return total


def npv_at_monthly_rate(upfront, monthly_flows, monthly_rate, salvage=0.0):
    """NPV using a monthly rate directly (used to search for the IRR)."""
    total = -upfront
    for month, flow in enumerate(monthly_flows, start=1):
        total += flow / (1 + monthly_rate) ** month
    total += salvage / (1 + monthly_rate) ** len(monthly_flows)
    return total


def irr(upfront, monthly_flows, salvage=0.0):
    """
    Internal rate of return, per year: the monthly rate that makes NPV = 0,
    found by bisection, then annualized as (1 + IRR_m)^12 - 1.

    Bisection: start with a rate that's too low and one that's too high (NPV
    has opposite signs at the two), then keep halving the gap. Returns None
    ("N/A") if NPV never changes sign, for example when the money never comes
    back.
    """
    low, high = -0.99, 10.0           # -99% to +1,000% a month
    npv_low = npv_at_monthly_rate(upfront, monthly_flows, low, salvage)
    npv_high = npv_at_monthly_rate(upfront, monthly_flows, high, salvage)
    if npv_low == 0:
        return annualize(low)
    if npv_low * npv_high > 0:        # same sign at both ends: no answer in between
        return None
    for _ in range(200):              # each step halves the gap; 200 is far more than enough
        middle = (low + high) / 2
        npv_middle = npv_at_monthly_rate(upfront, monthly_flows, middle, salvage)
        if npv_middle == 0 or high - low < 1e-12:
            break
        if (npv_middle > 0) == (npv_low > 0):
            low, npv_low = middle, npv_middle
        else:
            high = middle
    return annualize((low + high) / 2)


def payback_months(upfront, monthly_flows):
    """
    Months until the cash the option brings in adds up to its upfront cost
    (spec section 6.5). With no upfront cost, it's the first month the option
    has brought in more than it cost. None if that never happens within the
    flows given.
    """
    total = 0.0
    for month, flow in enumerate(monthly_flows, start=1):
        total += flow
        if total >= upfront - 0.005 and total > 0:   # within half a cent counts as paid back
            return month
    return None


def credit_line_interest(amount_drawn, annual_rate_pct):
    """Monthly interest on a line of credit (simplified: interest only)."""
    return amount_drawn * monthly_rate_from_apr(annual_rate_pct)


def equity_terms(amount_raised, pre_money_valuation):
    """
    Equity (spec section 6.5): post-money = pre-money + amount raised, and
    ownership sold % = amount raised / post-money x 100.
    Returns (post-money valuation, ownership sold %).
    """
    post_money = pre_money_valuation + amount_raised
    return post_money, amount_raised / post_money * 100


def is_finite_number(value):
    """True for a real int or float (not True/False, not infinity or NaN)."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))

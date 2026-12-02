"""
Risk & controls check (Feature 5): looks for financial, operational, and
internal-control problems and turns each one into a "flag".

Every flag says WHAT was found (with numbers), WHY it matters, and a SAFEGUARD
to consider (spec section 2.4). Each flag is a dictionary with:
  id          a stable name, used to remember the owner's review
  check       which check raised it, e.g. "budget_overrun"
  subject     what it's about, e.g. a category name (so "3 things to know"
              can avoid listing two flags about the same thing)
  severity    "critical", "warning", or "info"
  area        "Financial", "Operational", or "Internal Control"
  title, found, why, safeguard   plain-English text
  amount      the dollar size, used to rank flags of the same severity

The checks and thresholds follow spec section 6.6 (settings from config.json):
  - Month-based checks (margins, spikes, budget) use the latest complete month.
  - Concentration, debt coverage (DSCR), duplicates, large payments, and
    uncategorized spending look at the lookback months (the last 3 complete
    months by default).
  - Runway and the cash cushion come from the forecast (forecast.py).
A check that can't run (for example, no customer names in the data) is listed
as "unavailable" instead of guessing.

The owner can review each flag: "Reviewed - OK" and "Dismiss" hide it, and
"Needs action" keeps it on the list. A hidden flag comes back if its details
(the "found" text, which holds the numbers) change. Reviews are saved in
flag_reviews.json and recorded in the audit log.
"""

from datetime import date
from pathlib import Path

from cashpilot import forecast, statements, storage
from cashpilot.statements import category_type, month_label, month_of

CRITICAL, WARNING, INFO = "critical", "warning", "info"
SEVERITY_ORDER = [CRITICAL, WARNING, INFO]
FINANCIAL, OPERATIONAL, INTERNAL_CONTROL = "Financial", "Operational", "Internal Control"

SPIKE_TYPES = ["cogs", "operating_expense", "payroll", "tax"]    # spending checked for spikes
SPIKE_AVERAGE_MONTHS = 3                                         # spec: "trailing 3-month average"
NOT_A_PAYMENT_TYPES = ["payroll", "debt_service", "transfer"]    # CLAUDE.md 15.1, item 14

# Review decisions the owner can choose, and the ones that hide a flag.
REVIEW_LABELS = {"reviewed_ok": "Reviewed - OK", "needs_action": "Needs action",
                 "dismissed": "Dismissed"}
HIDDEN_DECISIONS = ["reviewed_ok", "dismissed"]

NEED_DATA_NOTE = "CashPilot needs at least one complete month of transactions to run the checks."
DAMAGED_REVIEWS_MESSAGE = (f"{storage.FLAG_REVIEWS_FILE} is damaged: it should hold the "
                           "decisions you made about flags.")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def money(amount, cents=False):
    """Dollars for flag text: 1234.5 -> "$1,235" (or "$1,234.50" with cents=True)."""
    places = 2 if cents else 0
    text = f"${abs(amount):,.{places}f}"
    return "-" + text if round(amount, places) < 0 else text


def period_text(months):
    """ ["2026-09", ..., "2026-11"] -> "Sep 2026 to Nov 2026"."""
    if len(months) == 1:
        return month_label(months[0])
    return f"{month_label(months[0])} to {month_label(months[-1])}"


def make_flag(check, key, severity, area, title, found, why, safeguard, amount, subject=None):
    """Build one flag dictionary (see the top of this file)."""
    return {"id": f"{check}|{key}", "check": check, "subject": subject or key,
            "severity": severity, "area": area, "title": title, "found": found, "why": why,
            "safeguard": safeguard, "amount": amount}


def sort_flags(flags):
    """
    Most serious first: critical, then warning, then info. Within each
    severity, the biggest dollar amount comes first.
    """
    return sorted(flags, key=lambda flag: (SEVERITY_ORDER.index(flag["severity"]),
                                           -flag["amount"]))


# ---------------------------------------------------------------------------
# Cash: runway and the cushion (from the forecast)
# ---------------------------------------------------------------------------

def check_runway(result, settings):
    """Low runway: under 3 months is critical, under 6 months a warning."""
    level = forecast.runway_level(result, settings)
    if level == "ok":
        return []
    runway = result["runway_months"]
    limit = settings["runway_critical_months" if level == CRITICAL else "runway_warning_months"]
    return [make_flag(
        "low_runway", "runway", level, FINANCIAL,
        f"Low runway: about {runway:.1f} months of cash left",
        f"Current cash of {money(result['start_cash'])} lasts about {runway:.1f} months at the "
        f"average net cash flow of {money(result['average_net_cash_flow'])} a month "
        f"({period_text(result['lookback'])}).",
        f"That's below your {limit:g}-month {level} level. If nothing changes, the business "
        "runs out of cash.",
        "Cut or delay spending, collect money owed to you sooner, or line up funding now while "
        "there's time (compare options in the Decision lab).",
        result["burn_rate"])]


def check_cushion(result):
    """Cash cushion breach: critical within 2 months, otherwise a warning."""
    level = forecast.cushion_level(result)
    if level == "ok":
        return []
    breach = result["cushion_breach"]
    found = (f"Projected cash falls to {money(breach['ending_cash'])} in "
             f"{month_label(breach['month'])} (month {breach['number']} of the forecast), below "
             f"your cushion of {money(result['cushion'])}.")
    if result["below_cushion_now"]:
        found += f" Current cash ({money(result['start_cash'])}) is already below it."
    return [make_flag(
        "cushion_breach", "cushion", level, FINANCIAL,
        f"Cash falls below your safety cushion in {month_label(breach['month'])}",
        found,
        "The cushion is your safety margin for slow months and surprises. Below it, one bad "
        "month could leave you unable to pay bills on time.",
        f"Build cash before {month_label(breach['month'])}: trim costs, delay big purchases, or "
        "arrange a line of credit while the business still looks healthy.",
        result["cushion"] - breach["ending_cash"])]


# ---------------------------------------------------------------------------
# The latest month: margins, spikes, budget
# ---------------------------------------------------------------------------

def check_margins(pl, profile):
    """
    Gross margin below target (warning); net margin below target (info, or a
    warning if negative). Returns None if there's no revenue to measure.
    """
    if pl["gross_margin_pct"] is None:
        return None
    label = month_label(pl["month"])
    revenue = pl["revenue"]
    flags = []
    gross, gross_target = pl["gross_margin_pct"], profile["target_gross_margin_pct"]
    if gross < gross_target:
        flags.append(make_flag(
            "gross_margin", pl["month"], WARNING, FINANCIAL,
            f"Gross margin below target in {label}",
            f"{label} gross margin was {gross:.1f}% vs your {gross_target:g}% target.",
            "Each sale is keeping less money to cover rent, payroll, and other costs.",
            "Check supplier prices, waste, and discounts. If costs have risen for good, review "
            "your prices.",
            revenue * (gross_target - gross) / 100, subject="gross margin"))
    net, net_target = pl["net_margin_pct"], profile["target_net_margin_pct"]
    if net < net_target:
        lost = " The business lost money that month." if net < 0 else ""
        flags.append(make_flag(
            "net_margin", pl["month"], WARNING if net < 0 else INFO, FINANCIAL,
            f"Net margin below target in {label}",
            f"{label} net margin was {net:.1f}% vs your {net_target:g}% target.{lost}",
            "Net margin is what's left after all operating costs and loan payments, so below "
            "target means less profit (or a loss) than you planned.",
            "Look at the biggest costs and at revenue vs last month on the P&L (option 4).",
            revenue * (net_target - net) / 100, subject="net margin"))
    return flags


def check_spikes(transactions, types, month, settings):
    """
    Spending spike: a cost category this month is more than spike_pct above its
    average for the 3 months before AND up by more than spike_min_dollars.
    Returns None if there's no earlier complete month to compare with.
    """
    before = [m for m in statements.complete_months(transactions) if m < month]
    before = before[-SPIKE_AVERAGE_MONTHS:]
    if not before:
        return None
    this_month = statements.category_totals(transactions, [month])
    earlier = statements.category_totals(transactions, before)
    flags = []
    for category, type_name in types.items():
        if type_name not in SPIKE_TYPES:
            continue
        spent = -this_month.get(category, 0.0)
        average = -earlier.get(category, 0.0) / len(before)
        increase = spent - average
        if (spent > average * (1 + settings["spike_pct"] / 100)
                and increase > settings["spike_min_dollars"]):
            flags.append(make_flag(
                "spending_spike", f"{category}|{month}", WARNING, OPERATIONAL,
                f"Spending spike: {category}",
                f"{category}: {money(spent)} in {month_label(month)} vs an average of "
                f"{money(average)} a month ({period_text(before)}).",
                "A sudden jump can be a one-off (like a repair), a price increase, or a mistake.",
                "Check the transactions behind it. If it's the new normal, update your budget; "
                "if not, find out why it happened.",
                increase, subject=category))
    return flags


def check_budget(transactions, types, budget, month, settings):
    """
    Budget overrun: a cost category more than budget_overrun_pct over its
    budget. Returns None if there's no budget.
    """
    if not budget:
        return None
    rows = statements.budget_vs_actual(transactions, types, budget, month, settings)
    flags = []
    for row in rows:
        if row["status"] != statements.OVER_BUDGET:
            continue
        pct = "" if row["variance_pct"] is None else f" ({row['variance_pct']:+.1f}%)"
        flags.append(make_flag(
            "budget_overrun", f"{row['category']}|{month}", WARNING, OPERATIONAL,
            f"Over budget: {row['category']}",
            f"{row['category']}: {money(row['actual'])} in {month_label(month)} vs a "
            f"{money(row['budget'])} budget{pct}.",
            "Spending more than planned reduces profit and cash. It may also mean prices or "
            "usage have changed.",
            "Find out what drove the extra cost. If it will continue, update the budget so your "
            "plans stay realistic.",
            row["variance"], subject=row["category"]))
    return flags


# ---------------------------------------------------------------------------
# Transactions in the lookback months: duplicates, large payments
# ---------------------------------------------------------------------------

def normalize(description):
    """Compare descriptions ignoring capitals and extra spaces."""
    return " ".join(description.upper().split())


def days_between(first_date, second_date):
    """Days from one "YYYY-MM-DD" date to another."""
    return (date.fromisoformat(second_date) - date.fromisoformat(first_date)).days


def check_duplicates(transactions, types, months, settings):
    """
    Possible duplicate payment: two payments with the same description and
    amount within duplicate_window_days (transfers between own accounts aren't
    payments).
    """
    months = set(months)
    payments = sorted((t for t in transactions
                       if t["amount"] < 0 and month_of(t["date"]) in months
                       and category_type(types, t["category"]) != "transfer"),
                      key=lambda t: t["date"])
    flags = []
    for index, first in enumerate(payments):
        for second in payments[index + 1:]:
            if days_between(first["date"], second["date"]) > settings["duplicate_window_days"]:
                break          # the list is in date order, so later ones are even further away
            if (normalize(first["description"]) == normalize(second["description"])
                    and round(first["amount"], 2) == round(second["amount"], 2)):
                amount = -first["amount"]
                flags.append(make_flag(
                    "duplicate_payment",
                    f"{normalize(first['description'])}|{amount:.2f}|{second['date']}",
                    WARNING, INTERNAL_CONTROL,
                    f"Possible duplicate payment: {first['description']}",
                    f"'{first['description']}' for {money(amount, cents=True)} was paid on "
                    f"{first['date']} and again on {second['date']}.",
                    "Paying the same bill twice is a common, costly mistake, and sometimes a "
                    "sign of fraud.",
                    "Check the invoice. If it was paid twice, ask the vendor for a refund, and "
                    "require an invoice number and approval for every payment.",
                    amount, subject=normalize(first["description"])))
    return flags


def check_large_payments(transactions, types, months, settings):
    """
    Large payment: a single payment at or above the approval threshold. Payroll,
    loan payments, and transfers don't count (CLAUDE.md 15.1, item 14).
    """
    months = set(months)
    threshold = settings["large_payment_threshold"]
    flags = []
    for t in transactions:
        if (t["amount"] <= -threshold and month_of(t["date"]) in months
                and category_type(types, t["category"]) not in NOT_A_PAYMENT_TYPES):
            amount = -t["amount"]
            flags.append(make_flag(
                "large_payment", f"{t['date']}|{t['description']}|{amount:.2f}", INFO,
                INTERNAL_CONTROL,
                f"Large payment: {money(amount)} on {t['date']}",
                f"{money(amount, cents=True)} paid on {t['date']}: '{t['description']}' "
                f"({t['category']}).",
                f"Payments of {money(threshold)} or more are where mistakes and fraud cost the "
                "most.",
                "Confirm this payment was approved. Consider requiring a second person to approve "
                "payments this large.",
                amount))
    return flags


# ---------------------------------------------------------------------------
# The lookback months: concentration, debt coverage, uncategorized spending
# ---------------------------------------------------------------------------

def check_customer_concentration(transactions, types, months, settings):
    """
    Customer concentration: the top named customer's share of revenue is over
    the warning level (critical over the critical level). None if no revenue
    has a customer name.
    """
    name, share = statements.top_customer_share(transactions, types, months)
    if name is None:
        return None
    if share <= settings["customer_concentration_warning_pct"]:
        return []
    severity = CRITICAL if share > settings["customer_concentration_critical_pct"] else WARNING
    customer_revenue = statements.revenue_by_customer(transactions, types, months)[name]
    return [make_flag(
        "customer_concentration", name, severity, FINANCIAL,
        f"One customer is {share:.1f}% of revenue: {name}",
        f"{name} brought in {money(customer_revenue)}, {share:.1f}% of your revenue "
        f"({period_text(months)}).",
        "If this customer leaves, cuts back, or pays late, revenue would drop sharply.",
        "Win more customers so no single one dominates, and consider a longer contract with "
        "this client. Try the 'largest customer leaves' stress test to see the impact.",
        customer_revenue / len(months))]


def check_vendor_concentration(transactions, types, months, settings):
    """
    Vendor concentration: the top named supplier's share of cost of goods is
    over vendor_concentration_pct. None if no cost of goods has a supplier name.
    """
    month_set = set(months)
    vendors = {}
    for t in transactions:
        if (t["counterparty"] and month_of(t["date"]) in month_set
                and category_type(types, t["category"]) == "cogs"):
            vendors[t["counterparty"]] = vendors.get(t["counterparty"], 0.0) - t["amount"]
    totals = statements.category_totals(transactions, months)
    total_cogs = sum(statements.cost_lines(totals, types, ["cogs"]).values())
    if not vendors or total_cogs <= 0:
        return None
    top = max(vendors, key=vendors.get)            # the supplier paid the most
    share = vendors[top] / total_cogs * 100
    if share <= settings["vendor_concentration_pct"]:
        return []
    return [make_flag(
        "vendor_concentration", top, INFO, OPERATIONAL,
        f"One supplier is {share:.1f}% of cost of goods: {top}",
        f"{top} received {money(vendors[top])}, {share:.1f}% of your cost of goods "
        f"({period_text(months)}).",
        "If this supplier raises prices or can't deliver, your costs and sales take the hit.",
        "Identify a backup supplier and compare prices at least once a year.",
        vendors[top] / len(months))]


def debt_service_coverage(transactions, types, months, loans):
    """
    DSCR = average monthly operating income / average monthly debt service
    (spec section 6.5). Debt service comes from the transactions; if there were
    none, the profile's current loan payments are used.
    Returns (dscr, average operating income, average debt service). dscr is
    None when there's no debt.
    """
    pls = [statements.monthly_pl(transactions, types, month) for month in months]
    operating_income = sum(pl["operating_income"] for pl in pls) / len(months)
    debt = sum(pl["debt_service"] for pl in pls) / len(months)
    if debt <= 0:
        debt = sum(loan["monthly_payment"] for loan in loans)
    if debt <= 0:
        return None, operating_income, 0.0
    return operating_income / debt, operating_income, debt


def check_dscr(transactions, types, months, loans, settings):
    """
    Weak debt coverage: a DSCR under min_dscr is a warning, under 1.0 critical.
    No debt means no flag.
    """
    dscr, operating_income, debt = debt_service_coverage(transactions, types, months, loans)
    if dscr is None or dscr >= settings["min_dscr"]:
        return []
    return [make_flag(
        "weak_dscr", "dscr", CRITICAL if dscr < 1.0 else WARNING, FINANCIAL,
        f"Weak debt coverage: DSCR {dscr:.2f}",
        f"Operating income of {money(operating_income)} a month covers loan payments of "
        f"{money(debt)} a month {dscr:.2f} times ({period_text(months)}).",
        f"Lenders usually want at least {settings['min_dscr']:g}. Below 1.0, operating income "
        "doesn't cover the loan payments.",
        "Avoid taking on more debt for now. Raise operating income, or ask your lender about "
        "lowering the payments.",
        debt)]


def check_uncategorized(transactions, types, months, settings):
    """
    Uncategorized spending: more than uncategorized_outflow_pct of all money
    out (not counting transfers).
    """
    month_set = set(months)
    total_out = 0.0
    uncategorized_out = 0.0
    for t in transactions:
        type_name = category_type(types, t["category"])
        if t["amount"] < 0 and month_of(t["date"]) in month_set and type_name != "transfer":
            total_out -= t["amount"]
            if type_name == "uncategorized":
                uncategorized_out -= t["amount"]
    if total_out == 0:
        return []
    share = uncategorized_out / total_out * 100
    if share <= settings["uncategorized_outflow_pct"]:
        return []
    return [make_flag(
        "uncategorized_spending", "uncategorized", INFO, INTERNAL_CONTROL,
        f"{share:.1f}% of spending has no category",
        f"{money(uncategorized_out)} of {money(total_out)} spent ({share:.1f}%) in "
        f"{period_text(months)} has no category.",
        "Uncategorized money isn't in your P&L or budget, so profit and spending figures may "
        "be off.",
        "Sort it on the Review uncategorized screen (option 3) and save rules so it happens "
        "automatically next time.",
        uncategorized_out)]


# ---------------------------------------------------------------------------
# Running every check
# ---------------------------------------------------------------------------

def run_checks(profile, transactions, types, budget, settings):
    """
    Run every check in spec section 6.6. Returns a dictionary with:
      month (the latest complete month), lookback (months), flags (most
      serious first), and unavailable (notes about checks that couldn't run).
    """
    month = statements.latest_complete_month(transactions)
    if month is None:
        return {"month": None, "lookback": [], "flags": [], "unavailable": [NEED_DATA_NOTE]}
    lookback = forecast.lookback_months(transactions, settings)
    result = forecast.build_forecast(profile, transactions, types, settings)
    pl = statements.monthly_pl(transactions, types, month)

    flags = check_runway(result, settings) + check_cushion(result)
    unavailable = []
    optional_checks = [
        (check_margins(pl, profile),
         f"Margin targets: there was no revenue in {month_label(month)}."),
        (check_spikes(transactions, types, month, settings),
         "Spending spikes: needs at least one earlier complete month to compare with."),
        (check_budget(transactions, types, budget, month, settings),
         "Budget overruns: no budget yet (set one in Settings > Budget)."),
        (check_customer_concentration(transactions, types, lookback, settings),
         "Customer concentration: needs customer names (the counterparty column) on revenue."),
        (check_vendor_concentration(transactions, types, lookback, settings),
         "Vendor concentration: needs supplier names (the counterparty column) on cost of goods."),
    ]
    for found, note in optional_checks:
        if found is None:               # None means the check couldn't run
            unavailable.append(note)
        else:
            flags += found
    flags += check_duplicates(transactions, types, lookback, settings)
    flags += check_large_payments(transactions, types, lookback, settings)
    flags += check_dscr(transactions, types, lookback, profile["loans"], settings)
    flags += check_uncategorized(transactions, types, lookback, settings)
    return {"month": month, "lookback": lookback, "flags": sort_flags(flags),
            "unavailable": unavailable}


# ---------------------------------------------------------------------------
# The owner's reviews (flag_reviews.json: {"reviews": {flag id: review}})
# ---------------------------------------------------------------------------

def load_reviews(folder):
    """Return {flag id: review} ({} if none yet). Raises StorageError if the file is damaged."""
    data = storage.read_json(Path(folder) / storage.FLAG_REVIEWS_FILE, default={"reviews": {}})
    reviews = data.get("reviews") if isinstance(data, dict) else None
    if not isinstance(reviews, dict):
        raise storage.StorageError(DAMAGED_REVIEWS_MESSAGE)
    for review in reviews.values():
        if not (isinstance(review, dict) and review.get("decision") in REVIEW_LABELS
                and isinstance(review.get("found"), str)):
            raise storage.StorageError(DAMAGED_REVIEWS_MESSAGE)
    return reviews


def review_flag(folder, flag, decision, note="", today=None):
    """
    Save the owner's decision about a flag ("reviewed_ok", "needs_action", or
    "dismissed") with an optional note, and record it in the audit log.
    """
    if decision not in REVIEW_LABELS:
        raise ValueError(f"Unknown review decision: {decision}")
    reviews = load_reviews(folder)
    reviews[flag["id"]] = {
        "decision": decision,
        "note": note.strip(),
        "found": flag["found"],        # if these details change, the flag shows again
        "title": flag["title"],
        "date": (today or date.today()).isoformat(),
    }
    storage.write_json(Path(folder) / storage.FLAG_REVIEWS_FILE, {"reviews": reviews})
    details = f"{REVIEW_LABELS[decision]}: {flag['title']} ({flag['severity']})"
    if note.strip():
        details += f". Note: {note.strip()}"
    storage.append_audit(folder, "flag_reviewed", details)


def apply_reviews(flags, reviews):
    """
    Return (open flags, number hidden). Each open flag gets a "review" entry:
    the owner's current review, or None. A review only counts while the
    flag's details are unchanged; "Reviewed - OK" and "Dismissed" hide the flag.
    """
    open_flags = []
    hidden = 0
    for flag in flags:
        review = reviews.get(flag["id"])
        if review is not None and review["found"] != flag["found"]:
            review = None              # the numbers changed, so ask again
        if review is not None and review["decision"] in HIDDEN_DECISIONS:
            hidden += 1
            continue
        open_flags.append(dict(flag, review=review))
    return open_flags, hidden

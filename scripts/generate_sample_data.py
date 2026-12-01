"""
Generate CashPilot's simulated sample data.

Writes these files into sample_data/:
  - riverbend_coffee_transactions.csv    18 months, coffee shop
  - nimbus_labs_transactions.csv         12 months, SaaS startup
  - brightpath_agency_transactions.csv   12 months, marketing agency
  - malformed_transactions.csv           bad rows for testing the importer
  - sample_profiles/<slug>/profile.json  ready-made business profile
  - sample_profiles/<slug>/budget.json   ready-made monthly budget
  - expected_totals.json                 answer key: monthly totals per business

All businesses, people, and numbers are fictional (SIMULATED SAMPLE DATA).
Each business uses its own fixed random seed, so running this script again
produces exactly the same files. The planted issues are documented in
sample_data/PLANTED_ISSUES.md.

Run from the project folder:   python scripts/generate_sample_data.py
"""

import calendar
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = PROJECT_ROOT / "templates"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "sample_data"

DATA_END = date(2026, 11, 30)   # every sample business's data ends on this day
ACCOUNT = "Checking"            # every sample row comes from one checking account
CSV_COLUMNS = ["date", "description", "amount", "counterparty", "account"]

# Thresholds every sample profile starts with (same as config.json defaults).
DEFAULT_SETTINGS = {
    "min_cash_cushion_months": 2,
    "default_discount_rate": 10,
    "large_payment_threshold": 5000,
}


# =============================================================================
# Small helpers
# =============================================================================

def each_day(start, end):
    """Yield every date from start to end, including both ends."""
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def each_month(start, end):
    """Yield (year, month) for every month from start's month to end's month."""
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield year, month
        month += 1
        if month == 13:
            year, month = year + 1, 1


def last_day_of_month(year, month):
    """Return the number of the month's last day (28, 29, 30, or 31)."""
    return calendar.monthrange(year, month)[1]


def vary(rng, amount, pct):
    """Return the amount randomly moved up or down by up to pct percent."""
    return amount * rng.uniform(1 - pct / 100, 1 + pct / 100)


def money(value):
    """Round to cents. Adding 0.0 turns -0.0 into 0.0 so files stay tidy."""
    return round(value, 2) + 0.0


def add(txns, day, description, amount, category, counterparty=""):
    """
    Add one transaction to the list. Money in is positive, money out negative.

    "category" is the category we intend this row to land in. It is the
    answer key for tests and is never written to the CSV, because real bank
    exports don't have categories.
    """
    txns.append({
        "date": day,
        "description": description,
        "amount": money(amount),
        "counterparty": counterparty,
        "category": category,
    })


def loan_payment(principal, annual_rate_pct, months):
    """Monthly payment for an amortizing loan: P = L*r / (1 - (1+r)^-n)."""
    r = annual_rate_pct / 100 / 12
    if r == 0:
        return principal / months
    return principal * r / (1 - (1 + r) ** -months)


def loan_balance(principal, annual_rate_pct, payment, payments_made):
    """Balance left after a number of payments: add a month's interest, subtract the payment."""
    r = annual_rate_pct / 100 / 12
    balance = principal
    for _ in range(payments_made):
        balance = balance * (1 + r) - payment
    return balance


def load_template(template_id):
    """Read an industry template from templates/."""
    with open(TEMPLATES_DIR / f"{template_id}.json", encoding="utf-8") as file:
        return json.load(file)


def make_profile(name, slug, template_id, opening_cash, opening_cash_date, loans):
    """Build a sample business profile. Margin targets come from the template."""
    targets = load_template(template_id)["default_targets"]
    return {
        "business_name": name,
        "slug": slug,
        "template_id": template_id,
        "is_sample": True,
        "sample_data_file": f"{slug}_transactions.csv",
        "opening_cash": opening_cash,
        "opening_cash_date": opening_cash_date,
        "target_gross_margin_pct": targets["target_gross_margin_pct"],
        "target_net_margin_pct": targets["target_net_margin_pct"],
        "loans": loans,
        "settings": dict(DEFAULT_SETTINGS),
    }


# =============================================================================
# Business 1: Riverbend Coffee Co. (coffee shop, 18 months)
# Healthy and seasonal. Planted issues are listed in PLANTED_ISSUES.md.
# =============================================================================

RIVERBEND_SEED = 1001
RIVERBEND_START = date(2025, 6, 1)
RIVERBEND_OPENING_CASH = 110000.00

# How busy each month is compared with an average month (busier in fall/winter).
RIVERBEND_SEASON = {1: 1.08, 2: 1.02, 3: 1.00, 4: 0.96, 5: 0.92, 6: 0.88,
                    7: 0.85, 8: 0.87, 9: 0.98, 10: 1.05, 11: 1.10, 12: 1.15}

# How busy each weekday is (Monday first). Weekends are busiest.
RIVERBEND_WEEKDAY = [0.90, 0.95, 0.95, 1.00, 1.10, 1.30, 1.15]
AVERAGE_WEEKDAY = sum(RIVERBEND_WEEKDAY) / 7

RIVERBEND_BASE_SALES = 1690.00   # total sales on an average day, before season/weekday
COGS_RATE = 0.30                 # ingredients cost about 30% of normal sales

# Planted story: the espresso machine breaks on Nov 6, 2026. Until the repair on
# Nov 16 the shop sells only drip coffee and pastries (10% of normal sales),
# while ingredient orders placed in advance still arrive.
OUTAGE_START = date(2026, 11, 6)
OUTAGE_END = date(2026, 11, 15)
OUTAGE_SALES_FACTOR = 0.10

# Planted story: the Sysco delivery invoice of Oct 13, 2026 is paid twice (Oct 13 and 14).
DUPLICATE_INVOICE_DATE = date(2026, 10, 13)

# Equipment loan taken out before the data starts.
RIVERBEND_LOAN_AMOUNT = 60000.00
RIVERBEND_LOAN_RATE = 7.5
RIVERBEND_LOAN_MONTHS = 60
RIVERBEND_PAYMENTS_BEFORE_DATA = 17   # Jan 2024 - May 2025

CATERING_CLIENTS = ["Maple Street Dental", "Oakridge Library Friends",
                    "Hillside Realty Group", "Riverside Yoga Studio"]

RIVERBEND_BUDGET = {
    "Card Sales": 48000, "Cash Deposits": 4000, "Delivery App Sales": 2500,
    "Ingredients & Supplies": 11500, "Coffee Beans": 4900, "Packaging & Disposables": 1500,
    "Payroll": 20500, "Rent": 4800, "Utilities": 1000, "POS & Software": 255,
    "Repairs & Maintenance": 250, "Marketing": 300, "Insurance": 410,
    "Licenses & Permits": 100, "Bank & Card Fees": 25, "Taxes": 1000,
    "Loan Payments": 1205, "Owner Draws": 4000,
}


def riverbend_daily_sales(day):
    """Expected total sales for one day, before random variation."""
    sales = (RIVERBEND_BASE_SALES * RIVERBEND_WEEKDAY[day.weekday()]
             * RIVERBEND_SEASON[day.month])
    if OUTAGE_START <= day <= OUTAGE_END:
        sales *= OUTAGE_SALES_FACTOR
    return sales


def riverbend_weekly_cogs(day):
    """Expected ingredient spending for one normal week (ignores the outage)."""
    return RIVERBEND_BASE_SALES * AVERAGE_WEEKDAY * 7 * RIVERBEND_SEASON[day.month] * COGS_RATE


def last_week_sales(day):
    """Expected sales for the 7 days before this day."""
    return sum(riverbend_daily_sales(day - timedelta(days=k)) for k in range(1, 8))


def build_riverbend():
    """Create Riverbend Coffee Co.'s transactions, profile, and budget."""
    rng = random.Random(RIVERBEND_SEED)
    txns = []

    # --- Sales: card deposits daily, cash deposits Mondays, DoorDash Wednesdays ---
    for day in each_day(RIVERBEND_START, DATA_END):
        add(txns, day, "SQUARE DEPOSIT",
            vary(rng, riverbend_daily_sales(day) * 0.86, 8), "Card Sales")
        if day.weekday() == 0:
            add(txns, day, "CASH DEPOSIT",
                vary(rng, last_week_sales(day) * 0.08, 5), "Cash Deposits")
        if day.weekday() == 2:
            add(txns, day, "DOORDASH PAYOUT",
                vary(rng, last_week_sales(day) * 0.05, 5), "Delivery App Sales", "DoorDash")

    # --- Weekly ingredient deliveries: (weekday, description, vendor, share, category) ---
    weekly_vendors = [
        (0, "VALLEY FRESH DAIRY CO", "Valley Fresh Dairy", 0.18, "Ingredients & Supplies"),
        (1, "SYSCO FOODS INV {invoice}", "Sysco", 0.32, "Ingredients & Supplies"),
        (3, "BLUE BOTTLE ROASTERS WHOLESALE", "Blue Bottle Roasters", 0.30, "Coffee Beans"),
        (4, "SUNRISE BAKERY WHOLESALE", "Sunrise Bakery", 0.12, "Ingredients & Supplies"),
    ]
    for day in each_day(RIVERBEND_START, DATA_END):
        for weekday, description, vendor, share, category in weekly_vendors:
            if day.weekday() == weekday:
                if vendor == "Sysco" and day == DUPLICATE_INVOICE_DATE:
                    continue   # this delivery's payments are the planted duplicate below
                amount = vary(rng, riverbend_weekly_cogs(day) * share, 6)
                text = description.format(invoice=rng.randint(10000, 99999))
                add(txns, day, text, -amount, category, vendor)

    # --- Payroll every other Friday ---
    payday = date(2025, 6, 6)
    while payday <= DATA_END:
        staffing = 1 + 0.3 * (RIVERBEND_SEASON[payday.month] - 1)
        add(txns, payday, "GUSTO PAYROLL", -vary(rng, 9400 * staffing, 3), "Payroll", "Gusto")
        payday += timedelta(days=14)

    # --- Monthly bills, catering, owner draw, and quarterly sales tax ---
    loan_pmt = money(loan_payment(RIVERBEND_LOAN_AMOUNT, RIVERBEND_LOAN_RATE,
                                  RIVERBEND_LOAN_MONTHS))
    for year, month in each_month(RIVERBEND_START, DATA_END):
        last = last_day_of_month(year, month)
        monthly_cogs = riverbend_weekly_cogs(date(year, month, 1)) * 52 / 12
        utility_factor = 1.25 if month in (11, 12, 1, 2) else 1.10 if month in (6, 7, 8) else 1.0

        add(txns, date(year, month, 1), "RENT - MILLRACE PROPERTIES LLC", -4800.00,
            "Rent", "Millrace Properties LLC")
        add(txns, date(year, month, 3), "SQUARE POS SUBSCRIPTION", -165.00,
            "POS & Software", "Square")
        add(txns, date(year, month, 5), "EQUIPMENT LOAN PMT - CASCADE COMMUNITY BANK",
            -loan_pmt, "Loan Payments", "Cascade Community Bank")
        add(txns, date(year, month, 7), "QUICKBOOKS ONLINE", -90.00, "POS & Software", "Intuit")
        add(txns, date(year, month, 10), "WEBSTAURANTSTORE ORDER",
            -vary(rng, monthly_cogs * 0.08, 8), "Packaging & Disposables", "WebstaurantStore")
        add(txns, date(year, month, 12), "PG&E UTILITY BILL",
            -vary(rng, 520 * utility_factor, 8), "Utilities", "PG&E")
        add(txns, date(year, month, 14), "CITY WATER DEPT", -vary(rng, 140, 10),
            "Utilities", "City Water Dept")
        add(txns, date(year, month, 15), "NEXT INSURANCE PREMIUM", -410.00,
            "Insurance", "Next Insurance")
        add(txns, date(year, month, 18), "COMCAST BUSINESS", -159.00, "Utilities", "Comcast")
        add(txns, date(year, month, 20), "FACEBK ADS", -vary(rng, 250, 20), "Marketing", "Meta")

        client = rng.choice(CATERING_CLIENTS)
        add(txns, date(year, month, rng.randint(5, 25)), f"CATERING - {client.upper()}",
            rng.uniform(400, 1100), "Catering & Events", client)

        add(txns, date(year, month, 28), "OWNER DRAW - J RIVERA", -4000.00,
            "Owner Draws", "Jordan Rivera")
        add(txns, date(year, month, last), "MONTHLY MAINTENANCE FEE", -25.00,
            "Bank & Card Fees", "Cascade Community Bank")
        if month in (1, 4, 7, 10):
            add(txns, date(year, month, 20), "SALES TAX PAYMENT - STATE DEPT OF REVENUE",
                -vary(rng, 2900, 10), "Taxes", "State Dept of Revenue")

    # --- Normal one-time items ---
    one_time = [
        (date(2025, 8, 14), "COOLAIR HVAC SERVICE", -385.00, "Repairs & Maintenance", "CoolAir HVAC"),
        (date(2025, 12, 3), "QUICKFIX PLUMBING", -240.00, "Repairs & Maintenance", "QuickFix Plumbing"),
        (date(2025, 12, 15), "TRANSFER TO SAVINGS XXXX7710", -10000.00, "Transfers", ""),
        (date(2026, 1, 22), "CITY BUSINESS LICENSE RENEWAL", -250.00, "Licenses & Permits", "City Clerk"),
        (date(2026, 2, 19), "COOLAIR HVAC SERVICE", -410.00, "Repairs & Maintenance", "CoolAir HVAC"),
        (date(2026, 3, 10), "TRANSFER FROM SAVINGS XXXX7710", 10000.00, "Transfers", ""),
        (date(2026, 3, 17), "COUNTY HEALTH DEPT PERMIT", -780.00, "Licenses & Permits",
         "County Health Dept"),
        (date(2026, 5, 7), "QUICKFIX PLUMBING", -195.00, "Repairs & Maintenance", "QuickFix Plumbing"),
        (date(2026, 8, 26), "COOLAIR HVAC SERVICE", -360.00, "Repairs & Maintenance", "CoolAir HVAC"),
    ]

    # --- PLANTED ISSUES (see PLANTED_ISSUES.md) ---
    planted = [
        # Duplicate supplier payment: the same Sysco invoice paid twice, one day apart.
        (date(2026, 10, 13), "SYSCO FOODS INV 88213", -1842.50, "Ingredients & Supplies", "Sysco"),
        (date(2026, 10, 14), "SYSCO FOODS INV 88213", -1842.50, "Ingredients & Supplies", "Sysco"),
        # Large payment above the $5,000 approval threshold.
        (date(2026, 9, 22), "EQUIPMENT PURCHASE - NORTHWEST RESTAURANT SUPPLY", -6250.00,
         "Equipment Purchases", "Northwest Restaurant Supply"),
        # Spending spike: the espresso machine repair after the Nov 6-15 breakdown.
        (date(2026, 11, 16), "CITYLINE ESPRESSO SERVICE - MACHINE REPAIR", -3480.00,
         "Repairs & Maintenance", "Cityline Espresso Service"),
        # Descriptions that no template rule can categorize.
        (date(2026, 9, 8), "AMZN MKTP US*2K41L0", -86.43, "Uncategorized", "Amazon"),
        (date(2026, 10, 3), "AMZN MKTP US*7Y2PQ1", -142.17, "Uncategorized", "Amazon"),
        (date(2026, 10, 21), "CHECK 1047", -350.00, "Uncategorized", ""),
        (date(2026, 10, 27), "MOBILE CHECK DEPOSIT", 480.00, "Uncategorized", ""),
        (date(2026, 11, 4), "VENMO PAYMENT 1029384756", -120.00, "Uncategorized", ""),
        (date(2026, 11, 18), "AMZN MKTP US*9M3XA2", -64.90, "Uncategorized", "Amazon"),
    ]
    for day, description, amount, category, counterparty in one_time + planted:
        add(txns, day, description, amount, category, counterparty)

    # --- Profile and budget ---
    payments_made = RIVERBEND_PAYMENTS_BEFORE_DATA + 18   # 18 more payments in the data
    loan = {
        "name": "Espresso equipment loan (Cascade Community Bank)",
        "balance": money(loan_balance(RIVERBEND_LOAN_AMOUNT, RIVERBEND_LOAN_RATE,
                                      loan_pmt, payments_made)),
        "annual_rate_pct": RIVERBEND_LOAN_RATE,
        "monthly_payment": loan_pmt,
        "remaining_months": RIVERBEND_LOAN_MONTHS - payments_made,
        "is_variable": False,
    }
    profile = make_profile("Riverbend Coffee Co.", "riverbend_coffee", "coffee_shop",
                           RIVERBEND_OPENING_CASH, "2025-05-31", [loan])
    return {"profile": profile, "budget": {"monthly_budget": RIVERBEND_BUDGET},
            "transactions": txns}


# =============================================================================
# Business 2: Nimbus Labs (SaaS startup, 12 months)
# Growing subscription revenue, but burning cash with about 5 months of runway.
# =============================================================================

NIMBUS_SEED = 2002
NIMBUS_START = date(2025, 12, 1)
NIMBUS_OPENING_CASH = 160000.00
NIMBUS_SEED_ROUND = 900000.00                       # arrives Jan 20, 2026
NIMBUS_HEADCOUNT = [5, 5, 8, 8, 8, 8, 9, 9, 9, 9, 9, 9]   # Dec 2025 ... Nov 2026
NIMBUS_PAY_PER_PERSON = 7100.00                     # monthly pay + payroll taxes + benefits
NIMBUS_NOV_AWS_BILL = 9640.00                       # planted: cloud bill jumps in Nov 2026

# Per-seat software: (description, day of month, cost per person, vendor)
NIMBUS_SOFTWARE = [
    ("GOOGLE WORKSPACE", 1, 14.00, "Google"),
    ("GITHUB INC", 10, 21.00, "GitHub"),
    ("SLACK TECHNOLOGIES", 12, 8.75, "Slack"),
    ("FIGMA", 16, 15.00, "Figma"),
    ("NOTION LABS", 19, 10.00, "Notion"),
]

NIMBUS_BUDGET = {
    "Subscription Revenue": 28000, "Cloud Hosting": 8000, "Third-Party Services": 1600,
    "Payroll": 66000, "Contractors": 5500, "Software & Tools": 700,
    "Marketing & Ads": 5200, "Office & Coworking": 4600, "Legal & Accounting": 800,
    "Travel & Meals": 1000, "Insurance": 480, "Bank Fees": 25, "Taxes": 100,
}


def build_nimbus():
    """Create Nimbus Labs' transactions, profile, and budget."""
    rng = random.Random(NIMBUS_SEED)
    txns = []

    for i, (year, month) in enumerate(each_month(NIMBUS_START, DATA_END)):
        last = last_day_of_month(year, month)
        headcount = NIMBUS_HEADCOUNT[i]

        # Subscription revenue grows 9% a month; Stripe pays out every day.
        monthly_revenue = 12000 * 1.09 ** i
        for day in range(1, last + 1):
            add(txns, date(year, month, day), "STRIPE PAYOUT",
                vary(rng, monthly_revenue / last, 15), "Subscription Revenue")

        # Payroll on the 15th and the last day of the month.
        for payday in (15, last):
            add(txns, date(year, month, payday), "GUSTO PAYROLL",
                -vary(rng, headcount * NIMBUS_PAY_PER_PERSON / 2, 1), "Payroll", "Gusto")

        # Cost of revenue: cloud hosting and third-party services.
        if (year, month) == (2026, 11):
            aws_bill = NIMBUS_NOV_AWS_BILL
        else:
            aws_bill = vary(rng, 4600 * 1.035 ** i, 3)
        add(txns, date(year, month, 3), "AMAZON WEB SERVICES AWS", -aws_bill,
            "Cloud Hosting", "Amazon Web Services")
        add(txns, date(year, month, 4), "MONGODB CLOUD", -vary(rng, 960 * 1.02 ** i, 3),
            "Cloud Hosting", "MongoDB")
        add(txns, date(year, month, 6), "TWILIO SENDGRID", -vary(rng, 380 * 1.045 ** i, 5),
            "Third-Party Services", "Twilio")
        add(txns, date(year, month, 8), "DATADOG INC", -850.00, "Third-Party Services", "Datadog")

        # Operating expenses.
        for description, day, per_seat, vendor in NIMBUS_SOFTWARE:
            add(txns, date(year, month, day), description, -per_seat * headcount,
                "Software & Tools", vendor)
        office_cost = 3200.00 if headcount <= 5 else 4600.00
        add(txns, date(year, month, 1), "WEWORK MEMBERSHIP", -office_cost,
            "Office & Coworking", "WeWork")
        add(txns, date(year, month, 5), "LEDGERWISE BOOKKEEPING", -650.00,
            "Legal & Accounting", "Ledgerwise")
        add(txns, date(year, month, 15), "BRIGHTSHIELD INSURANCE", -480.00,
            "Insurance", "Brightshield Insurance")
        add(txns, date(year, month, 20), "GOOGLE ADS", -vary(rng, 2000 * 1.05 ** i, 10),
            "Marketing & Ads", "Google")
        add(txns, date(year, month, 23), "LINKEDIN ADS", -vary(rng, 900 * 1.04 ** i, 10),
            "Marketing & Ads", "LinkedIn")
        add(txns, date(year, month, 25), "DEEL INC - CONTRACTOR PAYMENT", -4200.00,
            "Contractors", "Deel")
        for _ in range(rng.randint(0, 2)):
            add(txns, date(year, month, rng.randint(2, 27)), "UPWORK ESCROW",
                -rng.uniform(300, 800), "Contractors", "Upwork")
        if month in (2, 4, 6, 9):
            add(txns, date(year, month, 11), "UNITED AIRLINES", -rng.uniform(400, 900),
                "Travel & Meals", "United Airlines")
            add(txns, date(year, month, 13), "MARRIOTT HOTEL", -rng.uniform(300, 700),
                "Travel & Meals", "Marriott")

    one_time = [
        (date(2026, 1, 20), "WIRE IN - SEED ROUND - HARBORLIGHT VENTURES", NIMBUS_SEED_ROUND,
         "Investment & Loan Proceeds", "Harborlight Ventures"),
        (date(2026, 1, 20), "INCOMING WIRE FEE", -15.00, "Bank Fees", "Bank"),
        (date(2026, 1, 22), "BAYSIDE LAW FIRM LLP", -14500.00, "Legal & Accounting",
         "Bayside Law Firm"),
        (date(2026, 2, 9), "APPLE STORE R102", -7740.00, "Computer Equipment", "Apple"),
        (date(2026, 3, 1), "DE FRANCHISE TAX", -450.00, "Taxes", "Delaware Division of Corporations"),
        (date(2026, 4, 15), "STATE TAX - MINIMUM FRANCHISE", -800.00, "Taxes",
         "State Franchise Tax Board"),
        (date(2026, 6, 8), "APPLE STORE R102", -2580.00, "Computer Equipment", "Apple"),
    ]
    for day, description, amount, category, counterparty in one_time:
        add(txns, day, description, amount, category, counterparty)

    profile = make_profile("Nimbus Labs", "nimbus_labs", "saas_startup",
                           NIMBUS_OPENING_CASH, "2025-11-30", [])
    return {"profile": profile, "budget": {"monthly_budget": NIMBUS_BUDGET},
            "transactions": txns}


# =============================================================================
# Business 3: Brightpath Agency (marketing agency, 12 months)
# Profitable, but one client (Lumen Health Partners) pays about 45% of revenue.
# =============================================================================

BRIGHTPATH_SEED = 3003
BRIGHTPATH_START = date(2025, 12, 1)
BRIGHTPATH_OPENING_CASH = 72000.00

# Monthly retainer clients: (client, amount, earliest pay day, latest pay day)
BRIGHTPATH_RETAINERS = [
    ("Lumen Health Partners", 27000.00, 2, 6),      # planted: the dominant client
    ("Cedar & Pine Outfitters", 9000.00, 3, 10),
    ("Northgate Credit Union", 7500.00, 5, 12),
    ("Harbor Street Dental Group", 4000.00, 1, 8),
]
BRIGHTPATH_PROJECT_CLIENTS = ["Verde Kitchen Co", "Atlas Fitness Studios",
                              "Bluebird Books", "Summit Ridge Realty"]

# Software subscriptions: (description, day of month, amount, vendor)
BRIGHTPATH_SOFTWARE = [
    ("GOOGLE WORKSPACE", 1, 108.00, "Google"),
    ("ADOBE CREATIVE CLOUD", 3, 359.88, "Adobe"),
    ("FIGMA", 6, 75.00, "Figma"),
    ("SLACK TECHNOLOGIES", 8, 105.00, "Slack"),
    ("ASANA", 12, 109.90, "Asana"),
    ("HUBSPOT", 14, 890.00, "HubSpot"),
    ("SEMRUSH", 17, 249.95, "Semrush"),
]

BRIGHTPATH_BUDGET = {
    "Client Revenue": 58000, "Contractors & Freelancers": 12500,
    "Production & Stock Assets": 600, "Payroll": 27500, "Software Subscriptions": 1950,
    "Office Lease": 4200, "Marketing": 700, "Professional Fees": 900, "Insurance": 310,
    "Utilities & Internet": 200, "Travel & Meals": 600, "Bank Fees": 20, "Taxes": 1500,
    "Owner Draws": 4500,
}


def build_brightpath():
    """Create Brightpath Agency's transactions, profile, and budget."""
    rng = random.Random(BRIGHTPATH_SEED)
    txns = []
    invoice = 1040

    for year, month in each_month(BRIGHTPATH_START, DATA_END):
        last = last_day_of_month(year, month)

        # Client revenue: four monthly retainers plus two project invoices.
        for client, amount, first_day, last_pay_day in BRIGHTPATH_RETAINERS:
            invoice += 1
            add(txns, date(year, month, rng.randint(first_day, last_pay_day)),
                f"CLIENT PAYMENT - {client.upper()} - INV {invoice}", amount,
                "Client Revenue", client)
        for client in rng.sample(BRIGHTPATH_PROJECT_CLIENTS, 2):
            invoice += 1
            amount = round(rng.uniform(4500, 8000) / 50) * 50
            add(txns, date(year, month, rng.randint(10, 26)),
                f"CLIENT PAYMENT - {client.upper()} - INV {invoice}", amount,
                "Client Revenue", client)

        # Cost of delivering client work.
        add(txns, date(year, month, 15), "CONTRACTOR - MAYA CHEN DESIGN", -3900.00,
            "Contractors & Freelancers", "Maya Chen Design")
        add(txns, date(year, month, 20), "FREELANCE - DEV OKAFOR COPYWRITING", -3600.00,
            "Contractors & Freelancers", "Dev Okafor")
        for _ in range(2):
            add(txns, date(year, month, rng.randint(2, 27)), "UPWORK ESCROW",
                -rng.uniform(800, 1800), "Contractors & Freelancers", "Upwork")
        add(txns, date(year, month, 9), "SHUTTERSTOCK", -249.00,
            "Production & Stock Assets", "Shutterstock")
        add(txns, date(year, month, 11), "ADOBE STOCK", -89.99,
            "Production & Stock Assets", "Adobe")
        if month in (3, 6, 9):
            add(txns, date(year, month, 22), "QUICKPRINT PRINTING SERVICES",
                -rng.uniform(300, 900), "Production & Stock Assets", "QuickPrint")

        # Payroll and overhead.
        for payday in (15, last):
            add(txns, date(year, month, payday), "JUSTWORKS PAYROLL",
                -vary(rng, 13600, 1), "Payroll", "Justworks")
        add(txns, date(year, month, 1), "OFFICE LEASE - BRICKYARD PROPERTIES", -4200.00,
            "Office Lease", "Brickyard Properties")
        for description, day, amount, vendor in BRIGHTPATH_SOFTWARE:
            add(txns, date(year, month, day), description, -amount,
                "Software Subscriptions", vendor)
        add(txns, date(year, month, 10), "LINKEDIN ADS", -vary(rng, 600, 15),
            "Marketing", "LinkedIn")
        add(txns, date(year, month, 5), "LEDGERLINE BOOKKEEPING", -450.00,
            "Professional Fees", "Ledgerline")
        add(txns, date(year, month, 15), "HISCOX INSURANCE", -310.00, "Insurance", "Hiscox")
        add(txns, date(year, month, 18), "COMCAST BUSINESS", -189.00,
            "Utilities & Internet", "Comcast")
        add(txns, date(year, month, last), "MONTHLY SERVICE CHARGE", -15.00,
            "Bank Fees", "Bank")
        add(txns, date(year, month, last), "OWNER DRAW - A PATEL", -4500.00,
            "Owner Draws", "Avery Patel")
        if month in (1, 4, 7, 10):
            add(txns, date(year, month, 20), "HOLLIS & WARD CPA", -1200.00,
                "Professional Fees", "Hollis & Ward CPA")
        if month in (1, 4, 6, 9):
            add(txns, date(year, month, 15), "IRS USATAXPYMT", -4500.00, "Taxes", "IRS")
        if month in (1, 3, 5, 8, 10):
            add(txns, date(year, month, 12), "DELTA AIRLINES", -rng.uniform(350, 800),
                "Travel & Meals", "Delta Air Lines")
            add(txns, date(year, month, 14), "MARRIOTT", -rng.uniform(250, 600),
                "Travel & Meals", "Marriott")

    profile = make_profile("Brightpath Agency", "brightpath_agency", "service_agency",
                           BRIGHTPATH_OPENING_CASH, "2025-11-30", [])
    return {"profile": profile, "budget": {"monthly_budget": BRIGHTPATH_BUDGET},
            "transactions": txns}


# =============================================================================
# Malformed file for testing the importer (each line's problem is noted)
# =============================================================================

MALFORMED_LINES = [
    " Date ,Description, AMOUNT ,Counterparty",                     # odd spacing and capitals
    "2026-11-02,SQUARE DEPOSIT,1523.40,",                            # valid
    "2026-11-03,SYSCO FOODS INV 55120,,Sysco",                       # missing amount
    "2026-11-04,GUSTO PAYROLL,abc,Gusto",                            # non-numeric amount
    "2026-13-45,PG&E UTILITY BILL,-612.33,PG&E",                     # invalid date
    "2026-11-06,,-45.00,",                                           # blank description
    "2026-11-07,MONTHLY MAINTENANCE FEE,0.00,Cascade Community Bank",  # zero amount
    "11/08/2026,CASH DEPOSIT,980.00,",                               # valid (MM/DD/YYYY date)
    "2026-11-02,SQUARE DEPOSIT,1523.40,",                            # exact duplicate of line 2
    "2026-11-10,BLUE BOTTLE ROASTERS WHOLESALE,-1210.00,Blue Bottle Roasters",  # valid
    "2026-11-12,RENT - MILLRACE PROPERTIES LLC,-4800.00,Millrace Properties LLC",  # valid
    "2026-11-13,GUSTO PAYROLL,-8150.25,Gusto",                       # valid
]


# =============================================================================
# Writing files
# =============================================================================

def build_all_businesses():
    """Return the three sample businesses (transactions, profile, budget)."""
    return [build_riverbend(), build_nimbus(), build_brightpath()]


def sorted_by_date(txns):
    """Sort by date. Rows on the same date keep the order they were created in."""
    return sorted(txns, key=lambda txn: txn["date"])


def write_transactions_csv(path, txns):
    """Write transactions in the bank-export format CashPilot imports."""
    # newline="" plus lineterminator="\n" gives identical files on Mac and Windows.
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(CSV_COLUMNS)
        for txn in sorted_by_date(txns):
            writer.writerow([txn["date"].isoformat(), txn["description"],
                             f"{txn['amount']:.2f}", txn["counterparty"], ACCOUNT])


def write_json(path, data):
    """Write data as nicely indented JSON."""
    with open(path, "w", encoding="utf-8", newline="") as file:
        json.dump(data, file, indent=2)
        file.write("\n")


def write_malformed_csv(path):
    """Write the malformed test file exactly as listed above."""
    with open(path, "w", encoding="utf-8", newline="") as file:
        file.write("\n".join(MALFORMED_LINES) + "\n")


def summarize(business):
    """
    Build the answer key for one business: monthly totals by category type and
    category, revenue by customer, net cash flow, and ending cash.
    Amounts are signed sums (money in positive, money out negative).
    """
    profile = business["profile"]
    template = load_template(profile["template_id"])
    category_types = {c["name"]: c["type"] for c in template["categories"]}
    txns = sorted_by_date(business["transactions"])

    months = {}
    for txn in txns:
        month = months.setdefault(txn["date"].strftime("%Y-%m"), {
            "by_type": {}, "by_category": {}, "revenue_by_counterparty": {},
            "net_cash_flow": 0.0, "net_cash_flow_excl_financing": 0.0,
        })
        amount = txn["amount"]
        category_type = category_types[txn["category"]]
        month["by_type"][category_type] = month["by_type"].get(category_type, 0.0) + amount
        month["by_category"][txn["category"]] = (
            month["by_category"].get(txn["category"], 0.0) + amount)
        if category_type == "revenue" and amount > 0:
            customer = txn["counterparty"] or "(none)"
            month["revenue_by_counterparty"][customer] = (
                month["revenue_by_counterparty"].get(customer, 0.0) + amount)
        if category_type != "transfer":
            month["net_cash_flow"] += amount
            if category_type != "financing":
                month["net_cash_flow_excl_financing"] += amount

    cash = profile["opening_cash"]
    for month in months.values():
        cash += month["net_cash_flow"]
        month["ending_cash"] = cash
        for group in ("by_type", "by_category", "revenue_by_counterparty"):
            month[group] = {key: money(value) for key, value in month[group].items()}
        for key in ("net_cash_flow", "net_cash_flow_excl_financing", "ending_cash"):
            month[key] = money(month[key])

    return {
        "business_name": profile["business_name"],
        "template_id": profile["template_id"],
        "rows": len(txns),
        "first_date": txns[0]["date"].isoformat(),
        "last_date": txns[-1]["date"].isoformat(),
        "total_in": money(sum(t["amount"] for t in txns if t["amount"] > 0)),
        "total_out": money(sum(t["amount"] for t in txns if t["amount"] < 0)),
        "opening_cash": profile["opening_cash"],
        "ending_cash": money(cash),
        "months": months,
    }


def generate_all(output_dir=DEFAULT_OUTPUT_DIR):
    """Write every sample file into output_dir. Returns the files written (relative paths)."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    answer_key = {
        "notes": "SIMULATED SAMPLE DATA. Amounts are signed sums: money in is positive, "
                 "money out is negative. Each row is counted in the category the generator "
                 "intended, which is what CashPilot should produce after import. The planted "
                 "uncategorizable rows count as 'uncategorized'.",
    }

    for business in build_all_businesses():
        slug = business["profile"]["slug"]
        csv_name = f"{slug}_transactions.csv"
        write_transactions_csv(output_dir / csv_name, business["transactions"])

        profile_dir = output_dir / "sample_profiles" / slug
        profile_dir.mkdir(parents=True, exist_ok=True)
        write_json(profile_dir / "profile.json", business["profile"])
        write_json(profile_dir / "budget.json", business["budget"])

        answer_key[slug] = summarize(business)
        written += [csv_name, f"sample_profiles/{slug}/profile.json",
                    f"sample_profiles/{slug}/budget.json"]

    write_malformed_csv(output_dir / "malformed_transactions.csv")
    write_json(output_dir / "expected_totals.json", answer_key)
    written += ["malformed_transactions.csv", "expected_totals.json"]
    return written


def main():
    """Generate all sample files and print a short summary."""
    written = generate_all(DEFAULT_OUTPUT_DIR)
    with open(DEFAULT_OUTPUT_DIR / "expected_totals.json", encoding="utf-8") as file:
        answer_key = json.load(file)

    print("Generated SIMULATED SAMPLE DATA in sample_data/\n")
    for slug in ["riverbend_coffee", "nimbus_labs", "brightpath_agency"]:
        info = answer_key[slug]
        print(f"  {info['business_name']}")
        print(f"    rows: {info['rows']:,}   dates: {info['first_date']} to {info['last_date']}")
        print(f"    total in: ${info['total_in']:,.2f}   total out: ${-info['total_out']:,.2f}")
        print(f"    opening cash: ${info['opening_cash']:,.2f}   "
              f"ending cash: ${info['ending_cash']:,.2f}\n")
    print(f"  {len(written)} files written.")


if __name__ == "__main__":
    main()

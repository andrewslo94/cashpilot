"""
Plain-English explanations of the finance terms CashPilot uses. The
windowed app shows these behind its "What's this?" buttons, so an owner
without finance training can understand every number on the screen.

Rules for writing an entry:
  - one to three short sentences, no unexplained jargon
  - say how CashPilot works it out, matching the formulas in CLAUDE.md
    section 6 (so the explanation never disagrees with the numbers)
  - default numbers (like "2 months" for the cash cushion) must match
    config.json; tests/test_glossary.py checks this, and the text says
    "by default" because the owner can change them in Settings

Each entry in TERMS is {"term": the name shown on screen, "meaning": text}.
Look one up with explain("cash cushion") or explain("cash_cushion").
"""

TERMS = {
    # --- Profit (the P&L) ---
    "revenue": {
        "term": "Revenue",
        "meaning": "Money customers paid you for what you sell. CashPilot counts it when it "
                   "reaches your bank, and refunds you give back make it smaller. Investor or "
                   "loan money isn't revenue.",
    },
    "cogs": {
        "term": "Cost of goods sold (COGS)",
        "meaning": "What you spend on the things you sell, like coffee beans and cups for a "
                   "café, or cloud hosting for a software company. It goes up and down with "
                   "your sales.",
    },
    "gross_profit": {
        "term": "Gross profit",
        "meaning": "Revenue minus the cost of goods sold: what's left from your sales before "
                   "paying rent, wages, and other running costs.",
    },
    "gross_margin": {
        "term": "Gross margin",
        "meaning": "Gross profit as a percentage of revenue. A 60% gross margin means 60 cents "
                   "of every sales dollar is left after paying for what you sold.",
    },
    "operating_expenses": {
        "term": "Operating expenses",
        "meaning": "The everyday costs of running the business, apart from the cost of goods: "
                   "rent, payroll, utilities, software, insurance, and taxes.",
    },
    "operating_income": {
        "term": "Operating income",
        "meaning": "Gross profit minus operating expenses: what the business itself earned in "
                   "a month, before loan payments.",
    },
    "net_cash_income": {
        "term": "Net cash income",
        "meaning": "Operating income minus loan payments: what you made or lost in a month. "
                   "Equipment purchases and money you take out for yourself are listed "
                   "separately and not counted here.",
    },
    "net_margin": {
        "term": "Net margin",
        "meaning": "Net cash income as a percentage of revenue. A 10% net margin means you kept "
                   "10 cents of every sales dollar after all running costs and loan payments.",
    },
    "cash_basis": {
        "term": "Cash basis",
        "meaning": "CashPilot counts money when it actually moves in or out of your bank, not "
                   "when you send an invoice or get a bill. That keeps it simple, but money "
                   "customers still owe you and bills you haven't paid yet aren't included.",
    },

    # --- Cash ---
    "current_cash": {
        "term": "Current cash",
        "meaning": "The bank balance you entered in setup, plus everything that came in and "
                   "minus everything that went out since that date. Transfers between your own "
                   "accounts are left out.",
    },
    "net_cash_flow": {
        "term": "Net cash flow",
        "meaning": "Everything that came in minus everything that went out, including equipment "
                   "purchases. Investor or loan money received and transfers between your own "
                   "accounts are left out, so it shows whether the business itself is adding or "
                   "using cash.",
    },
    "burn_rate": {
        "term": "Burn rate",
        "meaning": "How much cash you use up each month, on average, when more goes out than "
                   "comes in. By default it's based on your last 3 complete months. If more "
                   "comes in than goes out, your burn rate is $0.",
    },
    "runway": {
        "term": "Runway",
        "meaning": "How many months your current cash would last at your burn rate (current "
                   "cash divided by burn rate). By default, CashPilot warns when it's under 6 "
                   "months and marks under 3 months as critical.",
    },
    "cash_cushion": {
        "term": "Cash cushion",
        "meaning": "A safety amount to keep in the bank for slow months and surprises. By "
                   "default it's 2 months of your running costs (cost of goods, operating "
                   "expenses, payroll, and taxes).",
    },
    "forecast": {
        "term": "Cash forecast",
        "meaning": "A projection of your bank balance for the next 12 months that repeats your "
                   "average recent month. It's a simple estimate, not a prediction: it doesn't "
                   "know about seasons or one-time events coming up.",
    },

    # --- Sorting transactions ---
    "category": {
        "term": "Category",
        "meaning": "A label for what a transaction was, like Rent or Card Sales. Each category "
                   "has a type, such as revenue or operating expense, which decides where it "
                   "counts in your numbers.",
    },
    "rule": {
        "term": "Rule",
        "meaning": "A keyword that sorts transactions for you. For example, a description with a "
                   "word starting with SYSCO goes to Ingredients & Supplies. Your own rules are "
                   "checked before the built-in ones.",
    },
    "uncategorized": {
        "term": "Uncategorized",
        "meaning": "Transactions CashPilot couldn't sort with its rules. They still count "
                   "toward your cash, but they're left out of profit until you give them a "
                   "category.",
    },
    "capex": {
        "term": "Equipment purchases (capital expenditure)",
        "meaning": "One-time purchases of things that last for years, like an espresso machine "
                   "or a laptop. They reduce your cash, but they aren't counted as monthly "
                   "running costs, and the forecast doesn't repeat them.",
    },
    "owner_draw": {
        "term": "Owner draw",
        "meaning": "Money you take out of the business for yourself. It reduces your cash, but "
                   "it isn't a business cost, so it's left out of profit.",
    },
    "financing": {
        "term": "Financing (investor or loan money)",
        "meaning": "Money that comes in from investors or a new loan. It adds to your cash, but "
                   "it isn't revenue, so it's left out of profit and your burn rate.",
    },
    "transfer": {
        "term": "Transfer",
        "meaning": "Money moved between your own accounts, like from checking to savings. It "
                   "isn't money coming into or leaving the business, so CashPilot leaves it out.",
    },

    # --- Budget ---
    "budget": {
        "term": "Budget",
        "meaning": "The amount you plan to earn or spend each month in each category. CashPilot "
                   "compares every month's actual numbers with it.",
    },
    "variance": {
        "term": "Variance",
        "meaning": "Actual minus budget. By default, a cost is marked Over budget when it's more "
                   "than 10% above its budget, and revenue is marked Under target when it's "
                   "more than 10% below.",
    },

    # --- Risk checks ---
    "flag": {
        "term": "Flag",
        "meaning": "Something the checks found that may need a look: Critical (act soon), "
                   "Warning (worth checking), or Info (good to know). Each one says what was "
                   "found, why it matters, and what to consider.",
    },
    "spending_spike": {
        "term": "Spending spike",
        "meaning": "A cost category that jumped compared with its average of the months before. "
                   "By default it's flagged when it's more than 25% above that average and up "
                   "by more than $250.",
    },
    "duplicate_payment": {
        "term": "Possible duplicate payment",
        "meaning": "Two payments with the same description and amount within 3 days of each "
                   "other (by default). It may be a real repeat, or the same bill paid twice.",
    },
    "large_payment": {
        "term": "Large payment",
        "meaning": "A single payment of $5,000 or more (by default), not counting payroll, "
                   "loan payments, or transfers. It's flagged so you can confirm someone "
                   "approved it.",
    },
    "customer_concentration": {
        "term": "Customer concentration",
        "meaning": "How much of your revenue comes from your biggest named customer. By "
                   "default, CashPilot warns above 25% and marks above 40% as critical, because "
                   "losing that customer would hurt.",
    },
    "vendor_concentration": {
        "term": "Vendor concentration",
        "meaning": "How much of your cost of goods goes to your biggest supplier. Above 40% (by "
                   "default), a price rise or delivery problem at that one supplier could hit "
                   "you hard.",
    },
    "dscr": {
        "term": "Debt service coverage ratio (DSCR)",
        "meaning": "Operating income divided by loan payments. At 1.25 you earn $1.25 for every "
                   "$1 you owe in payments. By default, CashPilot warns below 1.25 and marks "
                   "below 1.0 as critical, because the business isn't earning enough to cover "
                   "its payments.",
    },

    # --- Decisions ("Can I afford it?") ---
    "npv": {
        "term": "Net present value (NPV)",
        "meaning": "What an option is worth today: the money it should bring in over its life, "
                   "counted at today's value using your discount rate, minus what it costs up "
                   "front. Above $0 means it earns more than your discount rate.",
    },
    "discount_rate": {
        "term": "Discount rate",
        "meaning": "The yearly return you expect from your money, used to turn future money "
                   "into today's dollars. It's 10% a year by default. A higher rate makes "
                   "future money count for less.",
    },
    "irr": {
        "term": "Internal rate of return (IRR)",
        "meaning": "The yearly return an option earns, worked out from its cash flows. If it's "
                   "higher than your discount rate, the option earns more than you require.",
    },
    "payback": {
        "term": "Payback period",
        "meaning": "How many months it takes for the extra cash an option brings in to cover "
                   "what it cost up front. By default, CashPilot checks that it's within the "
                   "option's useful life and within 24 months.",
    },
    "useful_life": {
        "term": "Useful life",
        "meaning": "How many months a purchase will keep earning or saving you money before it "
                   "needs replacing.",
    },
    "salvage_value": {
        "term": "Salvage value",
        "meaning": "What you could sell an item for at the end of its useful life.",
    },
    "payroll_burden": {
        "term": "Payroll burden",
        "meaning": "The extra cost of an employee on top of their salary, such as payroll taxes "
                   "and benefits. CashPilot assumes 20% by default.",
    },
    "line_of_credit": {
        "term": "Line of credit",
        "meaning": "A bank lets you borrow up to a limit when you need it. CashPilot treats it "
                   "as interest-only, so you pay interest each month and still owe the amount "
                   "you borrowed.",
    },
    "equity": {
        "term": "Equity (selling part of the business)",
        "meaning": "Raising money by selling part of your business to an investor. You don't "
                   "pay it back, but you give up that share of ownership and future profits for "
                   "good.",
    },
    "pre_money": {
        "term": "Pre-money valuation",
        "meaning": "What you and the investor agree the business is worth before their money "
                   "comes in.",
    },
    "post_money": {
        "term": "Post-money valuation",
        "meaning": "The pre-money valuation plus the new investment. The investor's share is "
                   "the investment divided by the post-money valuation: $250,000 into a "
                   "$2,000,000 pre-money business is $250,000 / $2,250,000 = 11.1%.",
    },
    "stress_test": {
        "term": "Stress test (What if...?)",
        "meaning": "Tries a shock on your forecast, like losing 20% of revenue or rent going up "
                   "10%, to show how your profit, cash, and runway would change. It doesn't "
                   "change your data.",
    },
}


def key_for(name):
    """Turn "Cash cushion", "cash-cushion", or "CASH_CUSHION" into the key "cash_cushion"."""
    return name.strip().lower().replace("-", "_").replace(" ", "_")


def entry(name):
    """The {"term", "meaning"} entry for a term. Raises KeyError if there's none."""
    key = key_for(name)
    if key not in TERMS:
        raise KeyError(f"No glossary entry for {name!r}")
    return TERMS[key]


def explain(name):
    """The plain-English meaning of a term, e.g. explain("runway")."""
    return entry(name)["meaning"]


def all_terms():
    """Every entry, sorted by the name shown on screen (for a glossary page)."""
    return sorted(TERMS.values(), key=lambda item: item["term"].lower())

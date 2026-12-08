# CashPilot — A Virtual CFO for Small Businesses
## Complete Project Specification for Claude Code

> Read this entire file before doing anything. It is the single source of truth for this project.
> If anything here is unclear or seems contradictory, **ask me before coding** — do not guess.

---

## 0. Quick summary (read first)

- **What:** A menu-driven Python command-line tool that acts as a "virtual CFO" for any small business (coffee shop, tech startup, service agency, etc.).
- **Why:** Small business owners have bank data but no financial expertise or CFO. CashPilot turns their transactions into budgets, forecasts, risk warnings, decision comparisons, and stakeholder reports.
- **For:** INFO SYS 201 (AI in Business) capstone. I build it with you (a coding agent). The app itself uses **no AI and no internet**.
- **Allowed packages:** Python standard library, **pandas**, **seaborn** (matplotlib comes with seaborn). Nothing else.
- **Who I am:** student in a group of 2 (I do all the coding with you; my partner builds the presentation), basic Python, Mac + VS Code. Explain things simply.
- **Deadline:** within 2 weeks of 2026-12-01 (exact date TBD — see §15).
- **Golden rules:** small steps → I test → I confirm → next step. Never invent numbers. Every forecast states its assumptions. Every flag explains why.

---

## 1. About me and how to work with me

### 1.1 About me
- Group of 2: I do all the coding with the coding agent; my partner builds the presentation from my progress updates. I understand basic Python (variables, functions, loops, lists/dicts, simple file I/O) but I'm not advanced.
- When you introduce a new concept (e.g., a class, a dataclass, `pathlib`, `json`, pandas `groupby`, `unittest`), explain in 1–3 sentences what it is and why we need it.
- I'm on a **Mac**, using **VS Code** and its integrated terminal. Use `python3` before the virtual environment is active and `python` once `(.venv)` is active.
- I must be able to explain every part of the code and every design decision to my professor. Favor clarity over cleverness.

### 1.2 Working rules (follow strictly)
1. **One step at a time** (see §13 build order). Do not build ahead.
2. **Create or change no more than ~4–5 files per step**, then stop.
3. At the end of every step, report in this format:
   - **FILES:** each file created/changed, and whether it was new, fully replaced, or partially edited.
   - **PURPOSE:** what each file does and how it connects to the others.
   - **HOW TO RUN:** exact terminal command(s).
   - **HOW TO TEST:** exact actions and the expected output/behavior.
   - **POTENTIAL ERRORS:** common problems and fixes.
4. **Wait for my confirmation** that testing succeeded before starting the next step.
5. **Ask before** installing packages, deleting files, renaming/moving files, or changing the architecture.
6. When I report an error, use the actual error message to find the specific cause and fix only that. Do not rewrite working code.
7. Keep code simple, readable, and commented. Small functions with docstrings. No unnecessary abstractions, frameworks, or "clever" one-liners.
8. **Never invent data or results.** All numbers come from the data files and the formulas in §6. If data is missing, say so clearly in the output.
9. After every completed step, append an entry to `DEVLOG.md` (format in §11.3).
10. At the end of each working step, suggest a git commit with a clear message.
11. Keep §15 "Current status" in this file updated.
12. If you believe something in this spec is a bad idea or won't work, tell me and explain why before deviating.

---

## 2. The product

### 2.1 Problem
Most small businesses can't afford a CFO (often $150K+/year) and owners aren't trained in finance. They have bank transactions but no clear answer to:
- Am I profitable, and where is my money going?
- Am I sticking to my budget?
- How long will my cash last?
- What risks am I exposed to?
- Can I afford this purchase / hire / loan, and how should I fund it?
- How do I explain my numbers to a lender, investor, or board?

### 2.2 Intended users
- **Primary:** owner/operator of a small business with roughly 1–50 employees and no in-house finance staff. Examples included as templates: a coffee shop/restaurant, an early-stage tech (SaaS) startup, a service business/agency.
- **Secondary:** the people the owner reports to — lenders, investors, a board/advisors — via generated reports.

### 2.3 Solution in one sentence
CashPilot turns a business's bank transactions into a monthly financial routine — **set up → import → budget & performance → cash forecast → risk check → decision lab → stress test → stakeholder reports** — so the owner can make better money decisions with less effort.

### 2.4 Design principle (required by the assigned reading)
The course reading, *"When Using AI Leads to Brain Fry"* (Bedard et al.), warns that tools can create new demands on people's attention. **CashPilot must reduce the owner's mental load, not add to it.**
- Every major screen and every report **leads with "3 things to know"** — the most important items, ranked by severity (§6.10).
- Show summaries first; details only if the user chooses to see them.
- Every flag says **what** happened, **why** it matters, and **what to consider doing**.
- Avoid walls of numbers. Round sensibly for display (whole dollars, one-decimal percentages).
- Defaults should work out of the box; settings are optional.

### 2.5 What CashPilot is NOT (guardrails)
- **Not financial, investment, legal, or tax advice.** Show this disclaimer on the welcome screen and in every report: *"CashPilot provides decision support based on your data and stated assumptions. It is not financial, legal, or tax advice. Consult a qualified professional before major decisions."*
- It does **not** tell the user what to do. It compares options against the user's own criteria and shows trade-offs (e.g., "Meets your criteria" / "Does not meet your criteria because…").
- It does **not** produce SEC filings (10-K/10-Q), audited statements, tax returns, or legal documents. These are out of scope (small private businesses don't file them, and they require professionals).
- **Cash-basis only:** CashPilot works from bank transactions (money in/out). State this assumption in reports.

---

## 3. The 8 core features (detailed specifications)

Each feature has a **Definition of Done (DoD)**. A feature is not finished until every DoD item works and has tests.

### Feature 1 — Business Setup (profiles & industry templates)
**Purpose:** Makes CashPilot work for any business, not one specific company.

**Behavior:**
- On launch, the user chooses: open an existing business, create a new business, or load a sample business.
- Creating a business asks for: business name, industry template (from `templates/`), starting cash balance and as-of date, target gross margin %, target net margin %, minimum cash cushion (in months of operating expenses, default 2), annual discount rate for decisions (default 10%), loan approval/large-payment threshold in $ (default $5,000), and optionally existing loans (name, current balance, annual interest rate, monthly payment, remaining months).
- Industry templates (JSON) provide: category list with types, default keyword rules, default targets, and industry KPIs. Ship three templates:
  - `coffee_shop.json` (food & beverage; tracks cost of goods/ingredients, gross margin, average daily sales)
  - `saas_startup.json` (subscription revenue, cloud hosting, payroll-heavy; tracks monthly burn and runway)
  - `service_agency.json` (client revenue, contractors, software; tracks client concentration)
- Plus a `general_small_business.json` fallback template.
- Each business is stored in its own folder: `businesses/<business_slug>/` (see §7). The user can switch between businesses from the main menu.
- Settings menu lets the user edit profile values later.

**DoD:** create/open/switch businesses; profile saved to `profile.json` and reloaded on restart; all inputs validated (no negative cash cushion, percentages 0–100, etc.); template choice applies its categories and rules.

### Feature 2 — Import & Categorize Transactions
**Purpose:** Turn raw bank exports into clean, categorized data.

**Input CSV format** (documented in README):
- Required columns: `date`, `description`, `amount`
- Optional columns: `counterparty` (customer/vendor name), `account`
- `amount`: positive = money in, negative = money out.
- Accept dates as `YYYY-MM-DD` or `MM/DD/YYYY`. Column names are case-insensitive and whitespace-trimmed.

**Validation (never crash):**
- Missing required column → clear error naming the missing column; import stops.
- File not found / empty file / not a CSV → clear error; return to menu.
- Row-level problems (unparseable date, non-numeric amount, blank description, zero amount) → skip that row and list it in an **import report** (row number, problem, original values).
- Exact duplicate rows already imported (same date, description, amount) → skip and count them so re-importing the same file doesn't double-count.
- After import, show a summary: rows read, imported, skipped (by reason), date range, total in, total out.

**Categorization (rules engine):**
- Each category has a **type**: `revenue`, `cogs` (cost of goods sold), `operating_expense`, `payroll`, `debt_service`, `capital_expenditure`, `owner_draw`, `tax`, `transfer`, `uncategorized`.
- Rules are case-insensitive keyword matches on `description` (e.g., `"SYSCO" → "Ingredients & Supplies"`). First match wins; business-specific custom rules (`rules.json`) are checked before template rules.
- **Review uncategorized** screen: shows uncategorized transactions grouped by similar description; the user picks a category, and can choose to save a new rule so future imports auto-categorize. Log rule creation to the audit log.
- `transfer` and `owner_draw` are excluded from profit calculations; `capital_expenditure` and `debt_service` are shown separately from operating expenses (see §6).

**DoD:** imports sample files; malformed sample file produces a correct import report; re-import doesn't duplicate; uncategorized review saves rules that persist and apply to the next import.

### Feature 3 — Budget & Performance Tracking (FP&A)
**Purpose:** Plan spending and compare actual results to targets.

**Behavior:**
- **Build budget:** monthly budget amount per category. Options: (a) auto-suggest from the trailing 3-month average actuals, (b) enter manually, (c) adjust suggested values by %. Saved to `budget.json`. Budgets apply to all future months unless edited.
- **Monthly P&L** (cash-basis) for any selected month: Revenue; COGS; Gross Profit and Gross Margin %; Operating expenses by category (including payroll); Operating Income (EBITDA-style, cash basis); Debt service; Net Cash Income; plus memo lines for capital expenditures and owner draws. Show change vs prior month ($ and %).
- **Budget vs. Actual** table per category: budget, actual, variance $, variance %, status (On track / Over budget / Under target).
- **Targets check:** gross margin vs target, net margin vs target.
- **Trend view:** last 6–12 months of revenue, expenses, and net cash income (table + chart in reports).
- Industry KPIs from the template where data allows (e.g., average daily revenue for a coffee shop; monthly burn for a startup; top-client share for an agency).

**DoD:** P&L numbers match hand-calculated test fixtures exactly; variance logic flags correctly; budget persists; months with no data are handled with a clear message.

### Feature 4 — Cash Forecast & Runway
**Purpose:** Show how long cash will last and when it might run short.

**Behavior:**
- 12-month forward projection of monthly cash in, cash out, and ending cash balance (formulas in §6.4).
- Show current cash, average monthly net cash flow, **burn rate** (if negative), and **runway** in months.
- If the business is cash-flow positive, say so instead of showing runway.
- Identify the first projected month where cash falls below the **minimum cash cushion**, and the month cash would hit $0 (if any).
- Always print the assumptions used (lookback period, growth rate, included loan payments).

**DoD:** forecast matches fixture expectations; positive-cash-flow case handled; cushion breach detected; assumptions printed.

### Feature 5 — Risk & Controls Check
**Purpose:** Identify financial, operational, and control risks and suggest safeguards.

Run all checks in §6.6 and produce a list of **flags**, each with: severity (`critical` / `warning` / `info`), category (Financial / Operational / Internal Control), title, what was found (with numbers), why it matters, and a suggested safeguard.

Checks include: low runway, cash cushion breach, margin below target, spending spikes, budget overruns, possible duplicate payments, large payments above the approval threshold, customer concentration, vendor concentration, weak debt coverage (DSCR), and uncategorized spending above a threshold.

The user can mark each flag as **Reviewed – OK**, **Needs action**, or **Dismiss**, with an optional note; decisions are saved to the audit log and reviewed flags don't reappear unless the underlying data changes.

**DoD:** every planted issue in the sample data (§8.3) is detected; no false "critical" flags on the healthy sample beyond planted issues; flag decisions persist.

### Feature 6 — Decision Lab (Capital Allocation & Funding)
**Purpose:** Compare where to deploy capital and how to fund it.

**6A. Capital allocation — compare 1 to 4 options side by side.** Option types:
- **Investment/purchase** (equipment, expansion, new location, new product): upfront cost, expected extra monthly cash in (revenue or savings), extra monthly cost, useful life in months, optional salvage value.
- **New hire:** monthly salary, burden rate (default 20% for payroll taxes/benefits), expected monthly revenue or savings generated (may be 0), start month.
- **Debt paydown:** choose an existing loan and an extra payment amount → calculate interest saved and months saved using an amortization schedule.

For each option show: upfront cash required, net monthly impact, **payback period**, **NPV**, **IRR** (annualized), cash balance after upfront cost, new runway, and whether cash stays above the cushion.
Then show a **criteria check** (not a recommendation): ✅/❌ for each of: NPV > 0; payback < useful life (and < 24 months by default); keeps cash above minimum cushion; DSCR stays ≥ 1.25 if debt-funded. Rank options by NPV and clearly label: *"Ranked by your criteria — this is decision support, not advice."*

**6B. Funding comparison** for a chosen amount:
- **Bank loan / SBA-style term loan:** amount, annual rate, term in months → monthly payment, total interest, total cost, new DSCR, runway after the loan, and an affordability check (DSCR ≥ 1.25 and payment ≤ 30% of average monthly operating cash inflow — both configurable).
- **Line of credit (interest-only, simplified):** amount drawn, annual rate → monthly interest cost.
- **Equity:** amount raised, pre-money valuation → post-money valuation and % ownership sold; note: no repayment, but permanent dilution.
- Side-by-side table + plain-English trade-off summary (e.g., "The loan keeps 100% ownership but adds $1,887/month in payments; DSCR drops to 1.31").
- Public capital markets (IPOs, bonds) are out of scope for small businesses — mention in the roadmap only.

All decisions can be **saved** to `decisions.json` and included in reports; saving is logged in the audit log.

**DoD:** financial formulas match known textbook examples in tests (loan payment, NPV, IRR); invalid inputs (negative cost, zero term, rate > 100%) are rejected with clear messages; saved decisions reload.

### Feature 7 — What-If Stress Test
**Purpose:** See how shocks would affect profit, cash, and runway (risk management + planning).

- **Preset scenarios:** Revenue −10%, Revenue −20%, Revenue −30%; Largest customer leaves (requires `counterparty` data; otherwise explain it's unavailable); Rent +10%; Payroll +15%; One-time $X emergency expense; Interest rates +2 points (affects variable/new loans).
- **Custom scenario:** combine adjustments — revenue %, any category %, one-time cost, new recurring cost.
- Output: baseline vs scenario for average monthly net cash income, runway, month cash cushion is breached, month cash hits $0, DSCR. Plain-English summary.
- Saved scenarios go to `scenarios.json` and can be included in reports.

**DoD:** scenario math verified by tests; "largest customer leaves" handled when counterparty data is missing; saved scenarios reload.

### Feature 8 — Stakeholder Reports
**Purpose:** Communicate results, outlook, and value drivers to different audiences.

Generate a **single self-contained HTML file** (CSS inline; charts made with seaborn, saved as PNG and embedded as base64 so the report is one portable file). Save to `businesses/<slug>/reports/<YYYY-MM-DD>_<audience>.html`. Three audiences:
- **Owner report:** "3 things to know", P&L summary, budget vs actual, cash forecast & runway, open risk flags, saved decisions/scenarios.
- **Lender report:** business overview, revenue & operating cash flow trend, existing debt, DSCR, cash cushion, stress test results, ability to service a proposed loan (if one was saved).
- **Investor/Board report:** "3 things to know", revenue growth (month-over-month and trailing 3-month), gross margin, burn rate & runway, key KPIs from template, top risks, use of funds (if a funding decision was saved), outlook (forecast).

Every report includes: business name, report date, data date range, **"Prepared with CashPilot — figures are cash-basis and based on stated assumptions"**, the assumptions list, and the disclaimer. Sample data reports are labeled **"SIMULATED SAMPLE DATA"** at the top.

Charts (seaborn): monthly revenue vs expenses (bar or line), cash balance forecast with cushion line, expense breakdown by category (bar), budget vs actual (bar). Charts must have titles, axis labels, readable fonts, and dollar formatting.

**DoD:** all three reports generate for all three sample businesses; open correctly in a browser; one sample report per business committed to `sample_reports/` for the professor.

---

## 4. Cross-cutting requirements

- **Audit log** (`audit_log.csv` per business): timestamp, action (import, rule_created, budget_saved, flag_reviewed, decision_saved, scenario_saved, report_generated, settings_changed), details. Viewable from the menu ("Activity history").
- **Disclaimer** on the welcome screen and in all reports (§2.5).
- **Assumptions** printed with every forecast, scenario, and decision.
- **Input helpers:** reusable functions (`ask_float`, `ask_int`, `ask_choice`, `ask_yes_no`, `ask_date`) with validation, re-prompt on bad input, and a way to cancel back to the menu (e.g., type `q`).
- **Graceful errors:** no tracebacks shown to the user during normal use; catch expected errors and show a friendly message. (Unexpected errors may print a short message plus a hint to check the log.)
- **Money display:** `$12,345` (whole dollars) in tables; calculations keep full precision. Percentages to one decimal place.

---

## 5. Interface — menu-driven CLI

Entry point: `python main.py`

**Welcome screen:** name, one-line purpose, intended user, disclaimer.

**Business menu:**
```
1) Open a business
2) Create a new business
3) Load a sample business (Riverbend Coffee / Nimbus Labs / Brightpath Agency)
0) Exit
```

**Main menu (after a business is open)** — header shows business name, data date range, current cash, and a one-line status (e.g., "⚠ 2 warnings, 1 critical"):
```
 1) Dashboard — 3 things to know
 2) Import transactions
 3) Review uncategorized transactions
 4) Budget & performance (P&L, budget vs actual)
 5) Cash forecast & runway
 6) Risk & controls check
 7) Decision lab (capital allocation & funding)
 8) What-if stress test
 9) Generate stakeholder report
10) Activity history (audit log)
11) Settings (profile, budget, thresholds)
12) Switch business
 0) Exit
```
- Every sub-screen ends with "Press Enter to return to the menu."
- Use clear section headers and aligned tables (pandas `to_string()` or simple formatted strings). Keep line width ≤ 100 characters.
- The **Dashboard** shows: 3 things to know, current cash, runway, this month's revenue/net vs last month, budget status, and count of open flags.

---

## 6. Business rules & formulas (implement exactly; all thresholds come from config)

### 6.1 Classification
- Revenue = sum of `revenue`-type inflows.
- COGS, operating expenses, payroll, debt service, capex, owner draws, tax = absolute values of outflows in those category types.
- `transfer` excluded entirely. Refunds (positive amounts in an expense category) reduce that category's total.

### 6.2 P&L (monthly, cash-basis)
- Gross Profit = Revenue − COGS
- Gross Margin % = Gross Profit / Revenue × 100 (if Revenue = 0 → "N/A")
- Operating Expenses = sum of `operating_expense` + `payroll` + `tax`
- Operating Income = Gross Profit − Operating Expenses
- Net Cash Income = Operating Income − Debt Service
- Net Margin % = Net Cash Income / Revenue × 100
- Capex and owner draws shown as memo lines (affect cash, not operating profit).
- Net Cash Flow (for cash balance) = all inflows − all outflows (excluding transfers between own accounts).

### 6.3 Budget variance
- Variance $ = Actual − Budget
- Variance % = (Actual − Budget) / Budget × 100 (Budget = 0 → "N/A")
- Expense category **Over budget** if Variance % > `budget_overrun_pct` (default 10%).
- Revenue **Under target** if actual revenue < budget by more than `revenue_shortfall_pct` (default 10%).

### 6.4 Forecast & runway
- Lookback = last `forecast_lookback_months` complete months (default 3).
- Baseline monthly revenue = average revenue over lookback × (1 + `monthly_growth_rate`)^m (growth default 0%, editable in settings).
- Baseline monthly expenses per category = lookback average (excluding capex and one-time items flagged as such).
- Debt payments come from the profile's loans and stop when each loan's remaining months end.
- Ending cash(m) = Ending cash(m−1) + projected inflows − projected outflows.
- Average monthly net cash flow = average Net Cash Flow over lookback.
- Burn rate = −(average monthly net cash flow) if negative; else 0.
- Runway (months) = current cash / burn rate (if burn rate > 0); else "Cash-flow positive — no runway limit at current pace."
- Cash cushion ($) = `min_cash_cushion_months` × average monthly operating outflows.
- Need at least 1 full month of data to forecast; with fewer than 3 months, show a "limited data" warning.

### 6.5 Financial ratios
- **DSCR** (Debt Service Coverage Ratio) = (average monthly Operating Income) / (average monthly debt service). If no debt → "No debt". Flag below `min_dscr` (default 1.25), critical below 1.0.
- **Loan payment** (amortizing): P = L × r / (1 − (1 + r)^−n), where r = annual rate / 12, n = months. If r = 0, P = L / n.
- **NPV** = −Upfront cost + Σ (net monthly cash flow_t / (1 + r_m)^t) for t = 1..life, plus salvage/(1+r_m)^life, where r_m = (1 + annual discount rate)^(1/12) − 1.
- **IRR**: monthly rate that makes NPV = 0, found with bisection (standard library only), annualized as (1 + IRR_m)^12 − 1. If no sign change → "N/A".
- **Payback period** = months until cumulative net cash flow ≥ upfront cost; if never within useful life → "Not paid back within useful life".
- **Equity:** post-money = pre-money + amount raised; ownership sold % = amount raised / post-money × 100.

### 6.6 Risk & control checks (defaults in `config.json`)
| Check | Rule | Severity |
|---|---|---|
| Low runway | runway < 3 months critical; < 6 months warning | critical / warning |
| Cash cushion breach | projected cash < cushion within forecast horizon | warning (critical if within 2 months) |
| Gross margin below target | latest month GM% < target | warning |
| Net margin below target | latest month NM% < target | info (warning if negative) |
| Spending spike | category month actual > 125% of its trailing 3-month average AND increase > $250 | warning |
| Budget overrun | category over budget per §6.3 | warning |
| Possible duplicate payment | same normalized description + same amount, outflow, within 3 days | warning (Internal Control) |
| Large payment | single outflow ≥ approval threshold (default $5,000), excluding payroll and known loan payments | info (Internal Control: "confirm this was approved") |
| Customer concentration | top counterparty > 25% of revenue over lookback (needs `counterparty`) | warning (critical > 40%) |
| Vendor concentration | top vendor > 40% of COGS over lookback (needs `counterparty`) | info |
| Weak debt coverage | DSCR < 1.25 (critical < 1.0) | warning / critical |
| Uncategorized spending | uncategorized outflows > 5% of total outflows | info |

Each flag includes a suggested safeguard, e.g., duplicate payment → "Contact the vendor for a refund; require invoice numbers on all payments"; customer concentration → "Diversify clients; consider a longer contract with the top client."

### 6.7 Criteria check (Decision Lab)
Defaults: NPV > 0; payback ≤ min(useful life, 24 months); post-decision cash ≥ cushion; DSCR ≥ 1.25 (if debt involved); loan payment ≤ 30% of average monthly operating inflow.

### 6.8 Stress test
Apply adjustments to the baseline forecast (§6.4), then recompute runway, cushion breach month, zero-cash month, DSCR, and average net cash income.

### 6.9 Rounding
Calculate at full precision; round only for display. Tests compare with `assertAlmostEqual(…, places=2)`.

### 6.10 "3 things to know" ranking
Collect all open flags plus key positives (e.g., "Revenue up 12% vs last month"). Rank: critical → warning → info, then by dollar impact (largest first). Show the top 3. If there are no warnings, show the top positive highlights and "No urgent issues."

---

## 7. Project & data structure

```
cashpilot/
├── main.py                     # entry point: menus only (no business logic)
├── config.json                 # global default thresholds (see §6)
├── requirements.txt            # pandas, seaborn (pinned versions)
├── README.md
├── TESTING.md
├── DEVLOG.md
├── CLAUDE.md                   # this file
├── .gitignore                  # .venv/, __pycache__/, .DS_Store, businesses/* except samples if needed
├── cashpilot/                  # business-logic package (no input()/print() menus here)
│   ├── __init__.py
│   ├── ui_helpers.py           # input validation helpers + table/money formatting
│   ├── profile.py              # business profiles, templates, settings
│   ├── storage.py              # load/save JSON/CSV, business folders, audit log
│   ├── importer.py             # CSV import + validation + import report
│   ├── categorizer.py          # rules engine, uncategorized review
│   ├── statements.py           # P&L, budget vs actual, KPIs
│   ├── forecast.py             # forecast, burn, runway, cushion
│   ├── risk.py                 # risk & control checks → flags
│   ├── finance_math.py         # loan payment, NPV, IRR, payback, amortization
│   ├── decisions.py            # decision lab (capital allocation + funding)
│   ├── scenarios.py            # stress tests
│   ├── insights.py             # "3 things to know" ranking
│   ├── charts.py               # seaborn charts
│   └── reports.py              # HTML report generation
├── templates/                  # industry templates (JSON)
│   ├── coffee_shop.json
│   ├── saas_startup.json
│   ├── service_agency.json
│   └── general_small_business.json
├── sample_data/                # simulated input files (committed)
│   ├── riverbend_coffee_transactions.csv
│   ├── nimbus_labs_transactions.csv
│   ├── brightpath_agency_transactions.csv
│   ├── malformed_transactions.csv
│   ├── sample_profiles/        # ready-made profile.json for each sample business
│   └── PLANTED_ISSUES.md       # documents every planted issue and expected flag
├── sample_reports/             # one generated report per sample business (committed)
├── businesses/                 # user data, one folder per business (created at runtime)
│   └── <business_slug>/
│       ├── profile.json
│       ├── transactions.csv    # cleaned + categorized
│       ├── rules.json          # custom rules
│       ├── budget.json
│       ├── decisions.json
│       ├── scenarios.json
│       ├── flag_reviews.json
│       ├── audit_log.csv
│       └── reports/
├── scripts/
│   └── generate_sample_data.py # reproducible sample generator (fixed random seed)
└── tests/
    ├── fixtures/               # tiny hand-calculated CSVs with known answers
    ├── test_importer.py
    ├── test_categorizer.py
    ├── test_statements.py
    ├── test_forecast.py
    ├── test_finance_math.py
    ├── test_risk.py
    ├── test_decisions.py
    ├── test_scenarios.py
    └── test_reports.py
```
**Architecture rule:** `main.py` handles menus and display only. All calculations live in `cashpilot/` modules as plain functions that take data in and return results — so they can be unit-tested and the interface could later be replaced by a web app.

---

## 8. Sample data (simulated — required by rubric)

### 8.1 Generator
`scripts/generate_sample_data.py` creates all sample CSVs with a **fixed random seed** (reproducible). Running it again must produce identical files. Include `counterparty` for all three businesses.

### 8.2 The three sample businesses (all fictional, labeled SIMULATED)
1. **Riverbend Coffee Co.** (coffee_shop template) — 18 months; healthy but seasonal (stronger in fall/winter); daily card-sales deposits with weekday patterns; ingredient suppliers (e.g., "SYSCO", "BLUE BOTTLE ROASTERS WHOLESALE"), biweekly payroll ("GUSTO PAYROLL"), monthly rent, utilities, POS subscription, an equipment loan payment; one espresso-machine repair.
2. **Nimbus Labs** (saas_startup template) — 12 months; early-stage SaaS with growing subscription revenue (via "STRIPE PAYOUT") but high payroll and cloud costs ("AWS"); **burning cash with ~5 months of runway**; a seed investment deposit early on. Good for funding comparison and low-runway flags.
3. **Brightpath Agency** (service_agency template) — 12 months; profitable marketing agency where **one client provides ~45% of revenue** (customer concentration), contractors, software subscriptions, office lease.

### 8.3 Planted issues (document each in `PLANTED_ISSUES.md` with the expected flag)
- Riverbend: one **duplicate supplier payment** within 2 days; one **spending spike** in a category; one **low-margin month**; a few **uncategorizable descriptions**; one **large payment** above $5,000.
- Nimbus: **runway under 6 months**; budget overrun in cloud hosting.
- Brightpath: **customer concentration > 40%**.
- `malformed_transactions.csv`: missing amount, non-numeric amount ("abc"), invalid date ("2026-13-45"), blank description, zero amount, an exact duplicate row, and a few valid rows.

---

## 9. Configuration (`config.json` defaults; per-business overrides in profile)
```
forecast_lookback_months: 3
forecast_horizon_months: 12
monthly_growth_rate: 0.0
min_cash_cushion_months: 2
budget_overrun_pct: 10
revenue_shortfall_pct: 10
spike_pct: 25
spike_min_dollars: 250
duplicate_window_days: 3
large_payment_threshold: 5000
customer_concentration_warning_pct: 25
customer_concentration_critical_pct: 40
vendor_concentration_pct: 40
min_dscr: 1.25
max_loan_payment_pct_of_inflow: 30
max_payback_months: 24
default_discount_rate: 10
payroll_burden_pct: 20
uncategorized_outflow_pct: 5
runway_critical_months: 3
runway_warning_months: 6
```

---

## 10. Technical requirements (from the official rubric — mandatory)
- **Python 3.10+.** Only the **standard library, pandas, and seaborn** (matplotlib is installed with seaborn and may be used for chart formatting). **Do not add any other package** (no Flask, requests, plotly, openpyxl, numpy-financial, rich, click, pytest, etc.). If you believe another package is truly necessary, stop and ask me — I'd need professor approval first.
- Useful standard library modules: `csv`, `json`, `pathlib`, `datetime`, `statistics`, `math`, `random`, `re`, `base64`, `html`, `unittest`, `dataclasses`, `shutil`, `textwrap`.
- No internet access, no API keys, no external services.
- Must run on Mac and Windows (use `pathlib`, no OS-specific commands).
- Data persists between runs (JSON/CSV files in `businesses/`).
- Tests use the standard library `unittest`: run with `python -m unittest discover tests`.

---

## 11. Testing & documentation requirements

### 11.1 Automated tests
- Every module in `cashpilot/` has tests. Use small hand-calculated fixtures in `tests/fixtures/` so expected answers are known exactly.
- Include known-answer tests for finance math (e.g., $10,000 loan at 6% for 12 months → $860.66/month; NPV and IRR examples with documented expected values).
- Tests must verify that every planted issue in §8.3 produces the expected flag.
- All tests must pass before a feature is "done".

### 11.2 Rubric test scenarios (document in `TESTING.md`)
For each: **what was tested / steps / expected result / actual result / pass-fail / evidence (screenshot filename or test output)**.
1. **Normal use:** Riverbend Coffee — create from sample, import, categorize, view P&L and budget vs actual, generate owner report. Expected values come from the generator's documented totals.
2. **Different meaningful scenario:** Nimbus Labs — low runway flagged; Decision Lab compares a $250,000 loan vs a $250,000 equity raise at a $2M pre-money valuation; investor report generated. Also Brightpath: customer concentration flagged and "largest customer leaves" stress test.
3. **Problem cases:** import `malformed_transactions.csv` (each bad row reported, valid rows imported, no crash); file not found; invalid menu choice; negative/blank numbers in Decision Lab; zero-revenue month (margins show N/A, no divide-by-zero crash); stress test "largest customer leaves" with no counterparty data.
I will add screenshots myself; tell me which screens to capture.

### 11.3 DEVLOG.md (becomes my required AI Use Memo)
Each entry: date; step name; what I asked the coding agent to do; what was built; what I checked, tested, or changed myself; problems/bugs encountered and how they were fixed; decisions made and why.

### 11.4 README.md (required for public accessibility)
Must include: project name and one-paragraph description; intended user and problem; feature list; screenshots (I'll add); requirements (Python 3.10+, pandas, seaborn); **step-by-step setup and run instructions for Mac and Windows** (clone/download, create venv, activate, `pip install -r requirements.txt`, `python main.py`); a **"Try it in 2 minutes"** walkthrough using a sample business; CSV format for importing your own data; how to run tests; project structure; assumptions & limitations (cash-basis, simulated sample data, not advice); future roadmap (§12); disclaimer.

---

## 12. Future roadmap (NOT in this version — list in README and presentation only)
Full accrual accounting and balance sheet; accounts receivable/payable aging and working-capital management; QuickBooks/Xero/bank-format imports; seasonality-aware forecasting; M&A target valuation; pricing elasticity & break-even analysis; estimated tax set-aside (labeled estimate); industry KPI benchmarking; multi-user access with roles and approvals; web interface; capital-markets financing for larger companies; investor cap-table modeling.
(Break-even analysis, tax set-aside, and extra KPIs may be added as **stretch goals** only after all 8 features, tests, and docs are complete — ask me first.)

---

## 13. Build order (one step at a time; wait for my confirmation after each)

**Priority if time runs short:** Steps 1–6 and 10–12 are essential. Steps 7–9 can be simplified but should not be skipped.

| Step | Work | Key files |
|---|---|---|
| 1 | Setup: venv, `requirements.txt`, `.gitignore`, folders, `config.json`, git init, `DEVLOG.md`, skeleton `main.py` with welcome screen + menus that say "coming soon" only for not-yet-built items (clearly labeled) | main.py, config.json, requirements.txt, .gitignore, DEVLOG.md |
| 2 | Templates + sample data generator + PLANTED_ISSUES.md | templates/*.json, scripts/generate_sample_data.py |
| 3 | Feature 1: profiles, storage, audit log, ui_helpers | profile.py, storage.py, ui_helpers.py |
| 4 | Feature 2a: importer + validation + import report (+ tests) | importer.py, tests/test_importer.py |
| 5 | Feature 2b: categorizer + uncategorized review (+ tests) | categorizer.py, tests/test_categorizer.py |
| 6 | Feature 3: P&L, budget, budget vs actual, KPIs (+ tests) | statements.py, tests |
| 7 | Feature 4: forecast & runway (+ tests) | forecast.py, tests |
| 8 | Feature 5: risk & controls + flag reviews + insights/dashboard (+ tests) | risk.py, insights.py, tests |
| 9 | Feature 6: finance math + decision lab (+ tests) | finance_math.py, decisions.py, tests |
| 10 | Feature 7: stress test (+ tests) | scenarios.py, tests |
| 11 | Feature 8: charts + HTML reports (+ tests); generate sample_reports/ | charts.py, reports.py |
| 12 | Polish & QA: full test run, TESTING.md, README, menu polish, fresh-clone check, public GitHub repo | README.md, TESTING.md |
| 13 | Help me draft submission materials (§14.3) from DEVLOG.md and TESTING.md | — |
| 14a | Windowed app, phase 1 logic: home-screen health cards and next steps; plain-English glossary (+ tests) | insights.py, glossary.py, tests |
| 14b | Windowed app, phase 1 window: app window, start screen (sample / open / 3-question setup), home screen (+ tests) | app.py, gui/*.py, tests/test_gui.py |
| 15 | Phase 2: Import with a file picker and column matching (importer aliases, Debit/Credit columns, manual mapping) (+ tests) | importer.py, gui |
| 16 | Phase 3: Transactions table, change any category, review uncategorized, "What's this?" help (+ tests) | categorizer.py, gui |
| 17 | Phase 4: "How am I doing?" (P&L, budget vs actual, trend, KPIs, budget editor) and "Will I run out of cash?" (forecast, chart, assumptions, table) | gui |
| 18 | Phase 5: "What needs my attention?" (flags + reviews), "Share" (reports), activity history | gui |
| 19 | Phase 6: "Can I afford it?" (simple), Advanced decision lab and funding comparison, "What if…?" (presets + custom), Settings (profile, loans, thresholds) | gui |
| 20 | Phase 7: monthly check-in checklist; launchers open the windowed app; README, TESTING.md, DEVLOG, memo updates; screenshots | README.md, TESTING.md, launchers |
| 21 | Input examples (requested 2026-12-08): an example of a good bank file on the Import page, with a "Save an example file" button (21a); "e.g." hints in setup, What if…? and Settings (21b), then Can I afford it? and the Decision lab (21c) (+ tests) | importer.py, gui |

Note: in Step 1, menu items for unbuilt features must clearly say "Not built yet" — no fake buttons or fake output.

**Windowed app priority (decided 2026-12-03, one week left):** Steps 14–18 are essential. Step 19 can be simplified if time runs short, but every core feature must still be reachable in the windowed app (§15.1 #34).

---

## 14. Official capstone rubric (INFO SYS 201) — the app MUST satisfy all of this

### 14.1 Assignment
Work with a coding agent to develop a Python tool that addresses a business or organizational problem and helps a person or group complete a meaningful task. More substantial than any individual lab. Interface may be graphical, command-line, or other — chosen to suit the user. (We chose a menu-driven CLI.)

### 14.2 Minimum requirements (6 points) — how CashPilot meets each
| # | Rubric requirement | CashPilot implementation |
|---|---|---|
| 1 | **Serve a clear purpose** — identify the intended user and problem | Small business owners without a CFO; stated on welcome screen, README, and memo (§2) |
| 2 | **At least 3 meaningful user actions that work together** to complete a task | Setup → import & categorize → budget/P&L → forecast → risk check → decision lab → stress test → report; all share the same business data |
| 3 | **Use data** — load existing data or accept new data | Imports bank CSVs; accepts profile, budget, decision, and scenario inputs; ships 3 simulated sample datasets |
| 4 | **Produce something lasting** after the program closes | Profiles, categorized transactions, rules, budgets, decisions, scenarios, audit log (JSON/CSV), and HTML reports |
| 5 | **Apply at least two rules or decisions** (calculations, validation, flags, logic) | Categorization rules, budget variance flags, runway/cushion rules, risk & control checks, DSCR/NPV/IRR/payback criteria checks, input validation |
| 6 | **Handle a foreseeable problem** | Malformed rows, missing columns/files, duplicate imports, invalid inputs, zero revenue, missing counterparty data |
| 7 | **Be tested** — normal use, a different meaningful scenario, at least one problem case; compare actual vs expected | unittest suite + TESTING.md (§11) |

### 14.3 Other graded items
- **Public accessibility (1 point):** Public GitHub repo (downloadable project) with all app files, sample data, and clear run instructions in README. Verify by cloning into a fresh folder and following the README exactly.
- **Project quality & ambition (2.5 points):** significance of the problem, **how well features work together**, how thoughtfully the tool serves its user, care in development and testing. Meeting minimums does not guarantee full credit. Test, find problems, improve.
- **Technical:** stdlib + pandas + seaborn only (§10). I must understand and be able to explain the code and decisions.
- **Data:** simulated data allowed; must provide sample data so the professor can test.
- **Reading:** "When Using AI Leads to Brain Fry" — tool should help the user accomplish something meaningful rather than add more steps or information to manage (§2.4).

### 14.4 What I submit (help me prepare at Step 13)
1. Public project link (downloadable project).
2. **Strategic Impact Memo (500–800 words):** problem and user; information used and produced; main actions and rules; how it was tested and what I learned; how it helps the user and whether it creates new work/decisions; what could go wrong and what must change before an organization relied on it; why the problem is worth addressing; what's beyond minimum requirements and why; one situation/limitation that needed careful thought and how I handled it; one tradeoff about what to include/change/leave out. **Must connect to the Brain Fry article.**
3. **Evidence of testing:** normal, different, and problem scenarios — what/expected/actual, with screenshots or test output.
4. **AI Use Memo:** how I used the coding agent, examples of requests, what I checked or changed myself, problems encountered (from DEVLOG.md).
5. Contribution note (only if I end up with a partner).
Submit as PDF or Word.

### 14.5 Presentation (1.5 points, separate)
5–8 minute live demo: problem, intended user, motivation, the tool, evidence it works, reflection on developing with a coding agent. Demo runs entirely on sample data (no internet needed).

### 14.6 Final rubric checklist (all must be ✅ before submission)
- [ ] Clear purpose & user shown in app and README
- [ ] ≥3 connected user actions
- [ ] Uses data (sample CSVs + user input)
- [ ] Lasting output (saved files + HTML reports)
- [ ] ≥2 rules/decisions
- [ ] Foreseeable problems handled without crashing
- [ ] Tests for normal, different, and problem scenarios; TESTING.md complete
- [ ] Only stdlib + pandas + seaborn
- [ ] Public GitHub repo; README run instructions verified on a fresh clone
- [ ] Sample data and sample reports included
- [ ] Disclaimer and assumptions shown
- [ ] DEVLOG.md complete

---

## 15. Current status
- **Step 1 — Setup:** done 2026-12-01.
- **Step 2a — Industry templates:** done 2026-12-01.
- **Step 2b — Sample data generator:** done 2026-12-01.
- Step 3 is split (file limit): **3a** = logic layer (`__init__.py`, `storage.py`, `profile.py` + tests); **3b** = interface layer (`ui_helpers.py` + tests, main.py menus for create/open/load sample/switch/settings/activity history).
- **Step 3a — Storage & profiles:** done 2026-12-01.
- **Step 3b — ui_helpers + menus:** done 2026-12-01.
- **Step 4 — Importer + validation + import report:** done 2026-12-02.
- Step 5 is split (file limit), like Step 3: **5a** = logic layer (`categorizer.py` + tests, `storage.py`, `tests/test_templates.py` now imports `CATEGORY_TYPES` and `keyword_matches` from the package); **5b** = interface and integration.
- **Step 5a — Categorizer (rules engine):** done 2026-12-02.
- **Step 5b — Categorizing on import + Review uncategorized screen:** done 2026-12-02.
- Step 6 is split (file limit): **6a** = logic layer (`statements.py`, `tests/test_statements.py`, `tests/fixtures/small_cafe/transactions.csv`); **6b** = interface.
- **Step 6a — Statements logic (P&L, budgets, targets, trend, KPIs, current cash):** done 2026-12-02.
- **Step 6b — Budget & performance screens, Settings → Budget, current cash in header:** done 2026-12-02.
- **Step 7 — Cash forecast & runway:** done 2026-12-02.
- Step 8 is split (file limit): **8a** = logic layer (`risk.py`, `insights.py`, `tests/test_risk.py`, `tests/test_insights.py`, `storage.py`); **8b** = screens.
- **Step 8a — Risk checks, flag reviews, "3 things to know" logic:** done 2026-12-02.
- **Step 8b — Dashboard, Risk & controls screen, header status:** done 2026-12-02.
- Step 9 is split (file limit): **9a** = logic layer (`finance_math.py`, `decisions.py`, `tests/test_finance_math.py`, `tests/test_decisions.py`, `storage.py`); **9b** = screens.
- **Step 9a — Finance math + Decision lab logic:** done 2026-12-02.
- **Step 9b — Decision lab screens:** done 2026-12-02.
- **Step 10 — What-if stress test:** done 2026-12-02.
- Step 11 is split (file limit): **11a** = `charts.py`, `reports.py`, `tests/test_charts.py`, `tests/test_reports.py`; **11b** = the menu and the sample reports.
- **Step 11a — Charts + HTML report building:** done 2026-12-02.
- **Step 11b — Report menu + committed sample reports:** done 2026-12-02. All 8 features are built.
- **Step 12 — Polish & QA:** done 2026-12-03 (committed and pushed to https://github.com/andrewslo94/cashpilot) (`README.md`, `TESTING.md`, `main.py`, `tests/fixtures/zero_revenue_month.csv`, `tests/test_statements.py`), waiting for my test confirmation. 302 tests pass, including on a fresh `git clone` with a new venv and `pip install -r requirements.txt`. The three rubric scenarios were run in the app, with the results recorded in TESTING.md. **What's left for me:**
  1. ~~commit Step 12~~ done
  2. ~~create the GitHub repo and push~~ done (check that it's **public** by opening the link in a private browser window)
  3. ~~replace `YOUR-USERNAME` in README's clone command~~ done: the repo is https://github.com/andrewslo94/cashpilot
  4. clone from GitHub into a new folder and follow the README exactly (rubric §14.3)
  5. take the 22 screenshots listed in TESTING.md §7 (windowed app; these replace the old terminal list), put them in `screenshots/`, and uncomment the image lines in README's Screenshots section
  6. fill in the DEVLOG "What I checked, tested, or changed myself" lines
- **Step 13 — Submission drafts:** drafted 2026-12-03 in `submission/SUBMISSION_DRAFT.md`, with all five §14.4 items: the project link, the Strategic Impact Memo (about 775 words), the evidence of testing, the AI Use Memo, and the contribution note. Every **[BRACKETED]** item is for me to fill in: names, a specific Brain Fry idea, what I checked myself, and my reflection. **Still to decide:** whether `submission/` goes in the public repo.
- **Double-click launchers (requested extra):** built 2026-12-03, waiting for my test confirmation. Files: `Start CashPilot.command` (Mac, executable) and `Start CashPilot.bat` (Windows, CRLF), plus a README section. The Mac one was tested from a fresh copy (first run sets up, second run starts straight away). The Windows one couldn't be run on a Mac, so it's untested.
- **Windowed app (Steps 14–20), decided 2026-12-03:** after showing the app, my professor said a small coffee shop owner might not get over the learning hurdle of a terminal tool. I chose to build a windowed version with the 8 usability fixes, keep the terminal version as an advanced mode, and finish within one week (by about 2026-12-10). Every core feature must work in the windowed app too (§15.1 #34).
  - **Step 14a — Health cards, next steps, glossary:** done 2026-12-03.
  - **Step 14b — The window: start screen, 3-question setup, home screen, menu:** done 2026-12-03. 352 tests pass. Files: `app.py`, `gui/__init__.py` (a one-line package description), `gui/widgets.py`, `gui/start_page.py`, `gui/home_page.py`, `tests/test_gui.py`. The window class lives in `app.py` to stay within the file limit.
  - **Step 15 — Import with a file picker and column matching:** done 2026-12-04. 371 tests pass. Files: `cashpilot/importer.py`, `tests/test_importer.py`, `gui/import_page.py` (new), `app.py`, `tests/test_gui.py`. README's CSV format section and the terminal's import intro still describe only the exact column names; update them in Step 20.
  - **Step 16 — Transactions page (sort, change any category, rules, "What's this?"):** done 2026-12-04. 396 tests pass. Files: `cashpilot/categorizer.py`, `tests/test_categorizer.py`, `gui/transactions_page.py` (new), `app.py`, `tests/test_gui.py`, plus a one-line fix to `templates/general_small_business.json`.
  - **Step 17 — "How am I doing?" and "Will I run out of cash?":** done 2026-12-04. 413 tests pass. Files: `gui/performance_page.py` (new), `gui/cash_page.py` (new), `gui/widgets.py`, `app.py`, `tests/test_gui.py`.
  - **Step 18 — "What needs my attention?", "Share a report", "Activity history":** done 2026-12-04. 430 tests pass. Files: `gui/attention_page.py`, `gui/share_page.py`, `gui/activity_page.py` (all new), `app.py`, `tests/test_gui.py`. With this, features 1–5 and 8 and the cross-cutting pieces work in the window; Step 19 adds the Decision lab, What if…? and Settings.
  - Step 19 is split (file limit): **19a** = "Can I afford it?" and the full Decision lab (Feature 6); **19b** = "What if…?" (Feature 7) and Settings (the rest of Feature 1).
  - **Step 19a — "Can I afford it?" (quick check + Advanced Decision lab + saved decisions):** done 2026-12-04. 443 tests pass. Files: `gui/afford_page.py`, `gui/decision_lab.py` (both new), `app.py`, `gui/widgets.py`, `tests/test_gui.py`, plus small fixes to `gui/cash_page.py`, `gui/performance_page.py` (cancel a waiting chart when the page closes) and `gui/transactions_page.py` (a shorter checkbox label), found by stronger checks.
  - **Step 19b — "What if…?" and Settings:** done 2026-12-04. 460 tests pass. Files: `gui/what_if_page.py`, `gui/settings_page.py` (both new), `app.py`, `tests/test_gui.py`. **Feature parity reached:** all 8 core features work in the windowed app; only the Monthly check-in (Step 20) is still "Not built yet".
  - Step 20 is split (file limit): **20a** = the Monthly check-in (logic + page); **20b** = the launchers start the windowed app, README, TESTING.md, the memo's trade-off paragraph, and the new screenshot list.
  - **Step 20a — Monthly check-in:** done 2026-12-04. 471 tests pass. Files: `cashpilot/insights.py`, `tests/test_insights.py`, `gui/check_in_page.py` (new), `app.py`, `tests/test_gui.py`. Every page in the window is now built, so the "Not built yet" placeholder code was removed from `app.py`.
  - **Step 20b — Launchers, README, TESTING.md, memo:** built 2026-12-04, committed and pushed 2026-12-07. Files: `Start CashPilot.command`, `Start CashPilot.bat`, `README.md`, `TESTING.md`, `submission/SUBMISSION_DRAFT.md` (not in git). The three rubric scenarios were re-run in the window (all 21 checks pass), and a fresh `git clone` from GitHub passed all 471 tests after the README setup. **What's left for me:** take the 22 screenshots (TESTING.md §7) and uncomment README's image lines; fill in the DEVLOG "What I checked" lines; insert the screenshots in the submission draft and export it; decide whether `submission/` goes in the repo; the presentation with AJ.
- **Input examples (Step 21), requested 2026-12-08:** after trying the app as a new user, I asked for examples in the app of what imported transactions and other inputs should look like. Split (file limit): **21a** = the Import page example; **21b** = "e.g." hints in setup, What if…? and Settings (and the TESTING.md test count); **21c** = hints in Can I afford it? and the Decision lab (and README's test count).
  - **Step 21a — Example bank file on the Import page:** built 2026-12-08. 479 tests pass. Files: `cashpilot/importer.py`, `tests/test_importer.py`, `gui/import_page.py`, `tests/test_gui.py`, `README.md`.
  - **Step 21b — Typing examples on setup, What if…? and Settings:** built 2026-12-08, waiting for my test confirmation. 482 tests pass. Files: `gui/start_page.py`, `gui/what_if_page.py`, `gui/settings_page.py`, `tests/test_gui.py`, `TESTING.md`. README still says 479 tests (updated in 21c).
  - Still open from 2026-12-07: the Mac launcher is blocked by Gatekeeper on a downloaded copy (macOS 15+ no longer allows right-click → Open; it needs System Settings → Privacy & Security → Open Anyway). README's tip should be corrected once I confirm what works; a plain-English launcher setup message was also proposed.
- **Rubric checklist (§14.6) status:**
  - **Done:** purpose & user shown in the app and README; ≥3 connected actions; uses data; lasting output; ≥2 rules; foreseeable problems handled; tests plus TESTING.md (screenshots still to add); only stdlib + pandas + seaborn; sample data and sample reports included; disclaimer and assumptions shown.
  - **Still open:** screenshots (TESTING.md §7) and DEVLOG completeness (item 6 above). The public repo is up (https://github.com/andrewslo94/cashpilot), and a fresh clone from GitHub passed all 471 tests on 2026-12-04 (I should still try it myself once, as the rubric suggests).
- Deadline: within 2 weeks of 2026-12-01 (on or before ~2026-12-15); exact date TBD.
- Team: group of 2. I write all the code with the coding agent; my partner builds the presentation from my progress updates. A contribution note is required (§14.4 #5).
- Git: I run all git commands myself; the agent only suggests the exact commit command.
- Step 2 is split into **2a** (templates) and **2b** (sample data generator, PLANTED_ISSUES.md, sample profiles and budgets).
- File-count rule (§1.2 #2): DEVLOG.md and §15 updates, and files produced by running a script, don't count toward the ~4–5 files per step.

### 15.1 Agreed changes to the spec (2026-12-01) — these override earlier sections
1. **New category type `financing`** for investor money and loan proceeds coming in. It counts toward the cash balance but is excluded from the P&L, revenue, customer concentration, forecast averages, and the burn/runway average.
2. **Current cash** = the profile's opening cash balance + the net of all non-`transfer` transactions dated after the profile's as-of date. This works whether the balance is entered before the history starts or as "today's balance" after importing history. Sample profiles use the day before the first transaction.
3. **Forecast debt payments:** the `debt_service` category is left out of the lookback averages; debt payments come from the profile's loans. If no loans are entered but debt payments exist in the history, the historical average is used instead and the assumptions say so. `capital_expenditure` and `financing` are also excluded from averages. Manual "one-time item" tagging is not in this version (roadmap).
4. **"Latest month"** for the checks = the latest *complete* month in the data (exact rule defined and tested in Step 6). Sample data ends 2026-11-30: Riverbend covers Jun 2025–Nov 2026 (18 months); Nimbus and Brightpath cover Dec 2025–Nov 2026 (12 months). Month-based planted issues (margin dip, spending spike, budget overrun) go in Nov 2026; the duplicate payment, large payment, and uncategorizable items go in Sep–Nov 2026. Each sample business ships with a `budget.json` as well as a `profile.json`.
5. **Loans** get an optional `is_variable` field (default false). The "Interest rates +2 points" scenario re-prices variable loans and any saved proposed loan; if there are none, it says the scenario has no effect.
6. **Tests** cover every `cashpilot/` module, including profile, storage, ui_helpers, insights, and charts (added in the step that builds each module).
7. **Terminal output uses plain-text markers** (`[OK]`, `[X]`, `[CRITICAL]`, `[WARNING]`, `[INFO]`) for Windows compatibility; ✅/❌/⚠ appear only in HTML reports.
8. **Cash cushion "operating outflows"** = COGS + operating_expense + payroll + tax (not debt service, capex, owner draws, or financing).
9. **Pinned packages:** pandas 2.3.3 (pandas 3.x requires Python 3.11+, which would break the "Python 3.10+" requirement) and seaborn 0.13.2.
10. **Rule keywords match at the start of a word** (case-insensitive): "RENT" matches "RENT" and "RENTAL" but not "PARENT" or "CURRENT"; "IRS" doesn't match "FIRST". Implemented in Step 5; the same rule is used in `tests/test_templates.py`.
11. **Template format** (`templates/*.json`): `template_id`, `name`, `description`, `default_targets` {`target_gross_margin_pct`, `target_net_margin_pct`}, `categories` [{`name`, `type`}], `rules` [{`keyword`, `category`}] in priority order (first match wins; same format as a business's `rules.json`), and `kpis` [{`kind`, `label`, `description`, plus `type` or `category` when the kind needs one]. KPI kinds: `average_daily_revenue`, `type_pct_of_revenue`, `category_pct_of_revenue`, `revenue_growth_mom_pct`, `monthly_burn`, `runway_months`, `top_customer_share_pct` (calculated in Step 6; burn and runway in Step 7). Default targets are rough starting points the owner can edit, not sourced benchmarks.
12. **`profile.json` format:** `business_name`, `slug`, `template_id`, `is_sample`, `sample_data_file` (samples only), `opening_cash`, `opening_cash_date`, `target_gross_margin_pct`, `target_net_margin_pct`, `loans` [{`name`, `balance`, `annual_rate_pct`, `monthly_payment`, `remaining_months`, `is_variable`} — current values as of the end of the data], and `settings` (per-business overrides of `config.json` keys, e.g. `min_cash_cushion_months`, `default_discount_rate`, `large_payment_threshold`). **`budget.json` format:** `{"monthly_budget": {"<category>": <positive monthly amount>}}` for revenue and expense categories.
13. **Counterparty and concentration:** payment-processor deposits (Square, Stripe) have a blank counterparty because they combine many individual customers. Customer concentration = top *named* customer's revenue ÷ *total* revenue over the lookback. If no revenue has a named customer, the check (and the "largest customer leaves" scenario) says it's unavailable.
14. **Large payment check** excludes `payroll`, `debt_service`, and `transfer` (moving money between your own accounts isn't a payment).
15. **Import duplicates:** an exact repeat (same date, description, amount) is skipped whether it was imported before or appears twice in the same file. The sample CSVs contain no exact repeats; the planted duplicate payment is on different dates, so the importer keeps it and the risk check flags it.
16. **Sample data answer key:** `sample_data/expected_totals.json`, written by the generator, holds monthly totals (signed: in +, out −) by category type, category, and revenue customer, plus net cash flow and ending cash. `tests/test_sample_data.py` checks every planted issue against it and checks that the committed sample files match a fresh run of the generator.
17. **Profiles & storage (Step 3a):** the audit log also records `business_created`. Opening cash must be $0 or more. Renaming a business keeps its folder (slug). Settings overrides use the same key names as `config.json`, and `None` restores the default. Loading a sample that's already loaded requires an explicit reset, which deletes and recreates only that sample's folder (never a non-sample business). JSON files are saved via a temporary file, so a crash can't leave a half-written file.
18. **Menus & errors (Step 3b):** typing `q`, `quit`, or `cancel` at any question raises `ui_helpers.Cancelled` → "Cancelled. Nothing was changed." Every screen runs through `main.run_safely()`: `ProfileError` and `StorageError` show friendly messages, and any unexpected error shows a short apology and appends the traceback to `businesses/error_log.txt` (git-ignored). The main-menu header shows opening cash until transactions exist. Settings → Budget is labeled "not built yet" (Step 6).
19. **Importing (Step 4):** an import has two steps: `importer.check_file()` reads and checks the file but saves nothing; the owner sees the summary (and the skipped rows if they choose), then confirms; `importer.save_import()` saves and logs it. A whole-file problem (not found, a folder, not `.csv`, not text, empty, header only, a required column missing, a column named twice) raises `ImportFileError`, which `run_safely()` shows as a friendly message. Files may be UTF-8 (with or without Excel's marker) or Windows cp1252. Amounts accept `$`, thousands commas (only in groups of three, so "1.234,56" is rejected, not guessed), and accounting-style `(45.00)` for negatives, and are rounded to cents. Row numbers count the header as row 1, like a spreadsheet. Fully blank rows are ignored and not counted. Extra columns are ignored and listed. A row with several problems lists them all. Until Step 5, every imported transaction is saved with the category "Uncategorized". `transactions.csv` columns: `date` (YYYY-MM-DD), `description`, `amount` (2 decimals), `counterparty`, `account`, `category`, kept in date order and saved via a temporary file. An import is logged only when something is saved. Loading a sample imports its CSV all-or-nothing: if any row is skipped, the half-loaded folder is removed and the error says to re-run the generator. A loaded sample has one audit entry ("business_created", which includes the transaction count). The import summary shows cents so the owner can match it to a bank statement; elsewhere money is shown in whole dollars. The header now shows the transaction count and date range. It still shows opening cash, because current cash (§15.1 #2) leaves out transfers and so needs category types. Step 6 adds current cash to the header.
20. **Categorizing (Step 5a):** a business's own rules live in `rules.json` as `{"rules": [{"keyword", "category"}]}`, newest first, and are checked before the template's rules (first match wins). A new rule with the same keyword replaces the old one. Keywords are saved in capitals with single spaces, must be 2–50 characters, and must start with a letter or number. Rules only fill in transactions that are still "Uncategorized"; a category that's already set is never overwritten. A new rule is applied right away to saved Uncategorized transactions, and to every later import. Uncategorized transactions are grouped by their first words (up to 3), stopping before any word containing a digit, so "AMZN MKTP US*2K41L0" groups as "AMZN MKTP". Groups are listed by dollar amount (in + out), largest first. The owner can give a whole group a category without saving a rule. Every change to saved categories is written to the audit log: `rule_created`, or the new action `category_assigned`. Categories come only from the business's template (no custom categories). Changing the category of a transaction that already has one is not in this version.
21. **Categorizing in the app (Step 5b):** every import runs the business's own rules plus the template's while the file is being checked, so the summary shows "Categorized: X by your rules, Y left to review" before the owner saves. Loading a sample categorizes it the same way. Opening a business re-runs the rules on any saved transactions that are still Uncategorized, and logs `category_assigned` only if something changed. If a file is damaged, that step is skipped when opening, and the problem is reported on the screens that use the file. The header shows "(N uncategorized)". The Review uncategorized screen (menu 3):
    - It lists up to 20 groups, biggest first; the rest appear as these are sorted. Opening a group shows up to 10 of its transactions.
    - The category list explains each type in plain words (`TYPE_LABELS` in main.py).
    - "Save a rule?" defaults to yes and suggests the group's name as the keyword. If the keyword matches only this whole group, it's saved straight away.
    - If the keyword would also categorize other uncategorized transactions, matches transactions that already have a category (future imports would follow the rule), or misses part of the group, the owner sees exactly that and must confirm (default no). They can then try another keyword or skip the rule.
    - Any part of the group the keyword misses still gets the chosen category now, just without the rule.
    - Viewing or deleting saved rules isn't in this version.
22. **Statements (Step 6a):**
    - **P&L:** follows §6.2. Transfers and financing are left out. Capex and owner draws are memo lines. Uncategorized transactions are also left out of the P&L until they're sorted, but shown as memo lines (money in and money out); this matches PLANTED_ISSUES (Riverbend Nov net margin −16.6%).
    - **Margins and changes:** margins are None ("N/A") when revenue is $0 or less. A % change is measured against the size of the previous amount, and is N/A when that was $0.
    - **Trend expenses** = COGS + operating expenses + debt service, so revenue − expenses = net cash income.
    - **Latest complete month:** decided from the data only (not today's date), so results are repeatable. The first month counts if the data starts by day 4. The last month counts if the data reaches within 3 days of the month's end. Months in between always count.
    - **Budgets:**
      - Allowed for revenue, cogs, operating_expense, payroll, tax, debt_service, capital_expenditure and owner_draw.
      - Suggestions are the average of the last 3 complete months, in whole dollars. Capex isn't suggested because it's one-time.
      - "Adjust by %" takes one % for revenue and one for all costs.
      - Saving a $0 budget removes that category's budget.
      - Exactly at a threshold counts as On track. A category with money but no budget shows "No budget".
    - **KPIs:**
      - Average daily revenue = the month's revenue ÷ its calendar days.
      - Top customer share uses the last `forecast_lookback_months` ending at the chosen month.
      - The burn and runway KPIs say "shown on the cash forecast screen (Step 7)" until Step 7 calculates them.
23. **Budget & performance screens (Step 6b):**
    - **Header:** shows current cash (the opening balance when there are no transactions yet).
    - **Budget & performance (menu 4):**
      - Opens on the latest complete month. If no month is complete, it uses the latest month and labels it partial.
      - It starts with a short summary: revenue vs last month, net cash income and margin, margins vs targets ([OK]/[X]), budget status ([OK]/[WARNING]), and a note about any uncategorized money left out.
      - Options 1–4 show the details. Option 5 changes the month (typed YYYY-MM, within the data's range).
    - **P&L:** shows this month, last month, the $ change and the % change (margins change in percentage points). Categories from either month are listed, biggest first, followed by the memo lines and, if needed, a partial-month note.
    - **Budget vs actual:** starts with [WARNING]/[OK] summary lines and the thresholds in use. The category column fits the longest template name (25 characters).
    - **Trend:** up to 12 complete months ending at the chosen month, with a one-line summary (how many months had positive net cash income, highest and lowest revenue) and an average row.
    - **Settings → Budget:**
      - "Suggest" replaces the whole budget. It shows Now vs Suggested and defaults to yes only when there's no budget yet.
      - "Change one category": entering 0 removes that budget.
      - "Adjust by %" takes one % for revenue and one for spending, with a preview before saving.
      - Every save is logged as `budget_saved`.
24. **Cash forecast (Step 7):**
    - **Runway** uses the actual average net cash flow over the lookback: all money in and out except transfers and financing, so it includes capex and uncategorized.
    - **The 12-month projection** repeats the average month:
      - revenue grows by `monthly_growth_rate`
      - every other repeating category stays at its average: COGS, operating expenses, payroll, tax, owner draws and uncategorized
      - capex, transfers and financing aren't projected
      - loan payments come from the profile's loans and stop when each is paid off; with no loans, the past average loan payment continues, and the assumptions say so
      - it starts from current cash, in the month after the latest complete month
    - **Cushion breach** = the first projected month ending below the cushion. **Runs out** = the first month below $0. `forecast.cushion_level` returns critical when the breach is within 2 months, otherwise warning. `forecast.runway_level` applies the §6.6 runway thresholds.
    - **Data needed:** "Limited data" shows with fewer than 3 complete months. With no complete month there's no forecast, and the screen says so.
    - **Burn and runway KPIs:** `statements.kpis(..., cash_position)` takes `forecast.cash_position`, worked out as of the end of the chosen month. Cash isn't known for months before the opening cash date.
    - **Forecast screen (menu 5):** shows the summary and the assumptions every time; the month-by-month table is shown on request, with months marked "below cushion" or "below $0".
25. **Risk checks and "3 things to know" (Step 8a):**
    - **Flag fields:**
      - `id` (check + key; month-based checks include the month)
      - `check`
      - `subject` (e.g. a category)
      - `severity`
      - `area`
      - `title`, `found` (with numbers), `why`, `safeguard`
      - `amount` (dollar size for ranking): burn rate, the cushion shortfall, revenue × the margin gap, the spike increase, the budget variance, the payment amount, the top customer's or vendor's monthly amount, the monthly debt service, or uncategorized spending
    - **Periods checked:** margins, spikes and budget use the latest complete month. Duplicates, large payments, uncategorized spending, customer and vendor concentration, and DSCR use the lookback months.
    - **Spikes:** compare against the average of up to 3 complete months before the latest. They apply to cogs, opex, payroll and tax categories. New spending (average $0) can count as a spike.
    - **Duplicates:** the same description (ignoring capitals and spaces) and the same amount, both money out, within `duplicate_window_days` (inclusive). Transfers are excluded.
    - **Thresholds:** large payment ≥ threshold. Customer concentration > 25% / > 40%, vendor > 40%, uncategorized > 5%. DSCR < 1.25 / < 1.0. Runway < 6 / < 3.
    - **DSCR:** uses past debt service; if there is none, it uses the profile's loan payments. With no debt at all, there's no flag.
    - **Unavailable checks** are listed instead of flagged: margins (no revenue), spikes (no earlier month), budget (no budget), and customer or vendor concentration (no names).
    - **Areas:**
      - Financial: runway, cushion, margins, DSCR, customer concentration
      - Operational: spikes, budget, vendor concentration
      - Internal Control: duplicates, large payments, uncategorized
    - **Reviews:** saved in `flag_reviews.json` as `{"reviews": {id: {decision, note, found, title, date}}}`.
      - "Reviewed – OK" and "Dismiss" hide a flag for as long as its `found` text (its numbers) is unchanged.
      - "Needs action" keeps it visible.
      - Each review is logged as `flag_reviewed`.
    - **3 things to know:**
      - Flags are ranked critical → warning → info, then by amount, with only one item per subject.
      - If there's any critical or warning flag: the top flags first, then good news to fill.
      - Otherwise: "No urgent issues." with the good news first, then info flags.
      - Good news (largest $ first): revenue up vs last month, cash-flow positive, a margin meeting its target, revenue above budget, every spending category within budget.
      - The header status comes from `insights.status_text`.
26. **Dashboard and Risk screens (Step 8b):**
    - **Header:** a "Status:" line from the risk checks, with the owner's reviews applied. The marker shows the most serious open level. If the checks can't run, it says why.
    - **Dashboard (menu 1):**
      - The 3 things to know, each with its detail line. Good news uses `[OK]`.
      - At a glance: current cash, runway, revenue vs last month, net cash income vs last month, budget status, and open flag counts.
      - Figures are for the latest complete month.
    - **Risk & controls (menu 6):**
      - Shows what was checked and for which months, the open flag counts, and how many reviewed flags are hidden.
      - A numbered list, most serious first; flags marked "Needs action" are labeled. Checks that couldn't run are listed under "Couldn't check".
      - Picking a flag shows its area, what was found, why it matters, what to consider, and any previous review. The owner chooses Reviewed – OK, Needs action, Dismiss, or Back, with an optional note (up to 200 characters).
    - Shared helpers `revenue_change_text` and `budget_status_text` are used by both the Budget & performance summary and the Dashboard.
27. **Decision lab logic (Step 9a):**
    - **Debt paydown** = one extra lump-sum payment now (no more than the balance). The monthly payment stays the same, so the loan ends sooner. Its cash flows are the payments no longer needed. Interest saved and months saved come from the two amortization schedules.
    - **Investment** can be paid from cash or with a new loan for the whole upfront cost. NPV, IRR and payback always use the option's own cash flows, independent of financing. A loan changes:
      - upfront cash (to $0)
      - the monthly cash effect (minus the payment)
      - lowest cash and runway
      - DSCR after = (average operating income + the option's monthly effect) ÷ (current debt payments + the new payment)
      - Loan-funded options also get the two §6.7 debt checks: DSCR ≥ `min_dscr`, and the payment ≤ `max_loan_payment_pct_of_inflow` of average monthly revenue.
    - **New hire:**
      - Flows are $0 before the start month, then benefit − salary × (1 + burden %), over the months chosen.
      - Any one-time hiring cost is the upfront cost.
    - **Payback:** the first month the cumulative flows reach the upfront cost (and are above $0). With no upfront cost, it's the first month the option is ahead. None if that never happens.
    - **IRR:** bisection on the monthly rate between −99% and +1,000% a month, then annualized. None if NPV doesn't change sign.
    - **Criteria** (`option_criteria`):
      - NPV > 0
      - payback ≤ min(life, `max_payback_months`)
      - lowest cash ≥ cushion, where lowest cash is the lowest of: cash after the upfront cost, and each month of the 12-month forecast plus the option's flows and loan payments
      - the debt checks only when loan-funded; otherwise "Not applicable: paid from cash"
      - Runway after = cash after the upfront cost ÷ the burn from (average net cash flow + monthly effect − loan payment).
    - **Ranking** is by NPV, as §6A says. The label reads "Ranked by NPV, with your criteria checked for each. This is decision support, not advice." The spec's wording "Ranked by your criteria" didn't match an NPV ranking.
    - **Funding** (`decisions.starting_point` = the forecast + `risk.debt_service_coverage`; operating inflow = average revenue over the lookback):
      - **Bank loan:** payment, total interest, DSCR = average operating income ÷ (current debt + payment), the payment-share check, cash + amount, and runway with the payment.
      - **Line of credit:** interest only, with the same checks.
      - **Equity:** post-money valuation, % sold, and runway; no debt checks.
      - Each option gets a plain-English summary ending in "Meets your affordability criteria." or "Does not meet your criteria because: …".
    - **decisions.json** = `{"decisions": [record, ...]}`. Each record has `type` ("capital" or "funding"), `title`, option summaries, `assumptions`, and `saved_on`. Funding records keep `proposed_loan` {amount, annual_rate_pct, months, monthly_payment} for the reports and the "+2 points" stress test. Saving is logged as `decision_saved` with the title.
28. **Decision lab screens (Step 9b):**
    - **Menu 7** shows today's starting point (cash, average net cash flow, runway, cushion, DSCR), then 3 choices: compare uses of money, compare ways to raise money, view saved decisions. Without a complete month of data, it explains and only allows viewing saved decisions.
    - **Uses of money:**
      - Add 1–4 options. "Pay down a loan" is offered only when the profile has loans.
      - A hire is looked at over `max_payback_months` by default, using the `payroll_burden_pct` default.
      - A paydown's default name leaves out a bank name in brackets.
      - Bad numbers are re-asked by the input helpers. A `DecisionError` from an option re-asks just that option.
    - **Results:** a numbered legend (#1 = highest NPV), then a side-by-side table with:
      - upfront cash (marked "(loan)" if loan-funded)
      - monthly cash effect, payback, NPV, IRR
      - cash after paying, lowest cash in the next 12 months, runway after, DSCR after
      - "Meets all your criteria"
      - Then each option's criteria with [OK]/[X]/N/A and its details, paydown savings, `RANKING_NOTE`, and the assumptions.
    - **Ways to raise money:** one amount, then optionally a loan (rate, term, default 60 months), a line of credit (rate), and equity (pre-money valuation). The results are a side-by-side table (monthly cost, total interest, ownership kept, cash, runway, DSCR, affordable), each option's plain-English summary, a "decision support, not advice" line, and the assumptions.
    - **Display:** an IRR above 1,000% a year shows as "over 1,000%"; a missing IRR or payback shows "N/A"; runway shows "no limit" when cash flow is positive.
    - **Saving:** asked after each comparison (default no). Saved decisions are listed newest first and can be opened. `run_safely` shows a `DecisionError` as "That couldn't be calculated:" with each problem listed.
29. **Stress test (Step 10):**
    - **How a scenario is built:** a scenario = adjustments to the baseline (`scenarios.baseline`: the forecast plus the lookback averages). The adjustments are: revenue %, losing the top named customer, cost-category %, a one-time cost (paid now), a new monthly cost, and rate points. Each becomes a monthly dollar change, worked out from the average month.
    - **What it changes:** the change is applied to:
      - net cash income
      - net cash flow (used for runway)
      - operating income (used for DSCR; loan payment changes go into debt service)
      - every forecast month. Revenue changes follow the growth rate. The one-time cost reduces cash now.
      - The cushion stays at the baseline level.
    - **Results:** the scenario's metrics also keep `cushion` and `endings` (the projected cash for each month).
    - **Presets:**
      - **Revenue −10/−20/−30%.**
      - **Largest customer leaves:** removes the top named customer's average monthly revenue. It raises `ScenarioError` ("isn't available… needs customer names") when there are no names.
      - **Rent +10%:** applies to operating-expense categories with a word starting RENT, LEASE or COWORKING (Rent, Office Lease, Office & Coworking); it's unavailable if none match.
      - **Payroll +15%:** all payroll-type categories.
      - **One-time emergency:** the amount is asked for.
      - **Interest rates +2 points:** re-prices variable-rate profile loans (the remaining balance at the new rate over the months left), only until each loan ends. The latest saved `proposed_loan` is described in a note but not added to the numbers, because it hasn't been taken. Notes explain fixed-rate loans, having no loans, or there being no proposed loan.
    - **Custom:** revenue %, any number of cost-category %, a one-time cost, and a new monthly cost, all validated.
    - **Screen (menu 8):** the current pace first, then 8 presets, custom and saved scenarios. Each result shows "What changes", a Current pace vs Scenario table (net cash income, net cash flow, runway, below-cushion month, cash runs out, DSCR, cash at the end of the forecast), and the summary with a marker ([CRITICAL] if cash runs out, otherwise the more serious of the runway and cushion levels). Then any notes and the assumptions, and an offer to save (`scenarios.json`, logged as `scenario_saved` with the summary).
30. **Charts and reports (Step 11a):**
    - **Charts** (`charts.py`, seaborn on matplotlib's "Agg" backend so no window opens):
      - the four charts: revenue vs expenses by month (grouped bars, last 12 complete months); the cash forecast (line from "Now" through 12 months, a dashed cushion line, and a $0 line if cash goes negative); where the money went this month (horizontal bars, COGS + operating expenses); and budget vs actual (grouped horizontal bars)
      - each is returned as a base64 PNG data URI, or None if there's nothing to draw
      - up to 12 bars, the biggest first; colorblind palette; dollar axis labels like "$1.5K"
    - **Reports** (`reports.py`): `build_report(folder, audience, today)` gathers everything once (`gather`) and returns one HTML page with the CSS inside it; all data text is escaped with `html.escape`.
      - **Every report:** a "SIMULATED SAMPLE DATA" banner (samples only), the business name, audience, report date, data range and number of complete months, latest complete month, template, the "Prepared with CashPilot — …" line, the Assumptions section (cash basis, latest month, uncategorized note, plus the forecast's assumptions), and the footer with the disclaimer.
      - **Owner:** 3 things to know; P&L (latest vs previous month, memo lines, revenue-vs-expenses and breakdown charts); budget vs actual (table + chart); cash forecast & runway (table + chart); open risk flags (reviewed ones hidden, with the count, plus "Not checked" notes); saved decisions; saved scenarios.
      - **Lender:** business overview; revenue & operating cash flow (table of revenue, operating income and net cash income, plus a chart); existing debt & DSCR; cash cushion & runway; stress tests (revenue −10%/−20%, largest customer leaves, rates +2 only if they'd change something, with notes otherwise; plus saved scenarios); ability to service the latest saved proposed loan, recalculated with current data.
      - **Investor:** 3 things to know; revenue growth (vs last month, and the trailing 3 months vs the 3 before; needs 6 months) and gross margin for the last 3 months, with a chart; burn rate, runway & outlook (with the forecast chart); key metrics (template KPIs, including burn and runway); top risks (up to 5 critical or warning flags); use of funds (saved Decision lab records).
      - **Saving:** `generate_report` saves to `businesses/<slug>/reports/<YYYY-MM-DD>_<audience>.html` (same-day files are replaced) and logs `report_generated`. Without a complete month it raises `ReportError`; an unknown audience raises `ValueError`.
    - **Look:** emoji badges are used in HTML only (⚠ Critical/Warning, ℹ Info, ✅ Good/OK, ❌ Not met). Two-column label tables have no header row. Table cells show runway as "8.9 mo" or "no limit".
31. **Report menu and sample reports (Step 11b):**
    - **Menu 9:** choose Owner, Lender, Investor/board, or All three.
      - Reports are saved in the business's `reports/` folder (a same-day file is replaced), and the screen shows the path from the CashPilot folder.
      - It then offers to open them in the browser (default yes), using the standard-library `webbrowser` module.
      - A `ReportError` gets a friendly message.
      - `reports` is imported inside `report_screen`, not at the top of main.py, because the chart libraries add about 0.6 seconds to startup.
      - `main.DISCLAIMER` keeps its own copy of the wording, and a test checks it matches `reports.DISCLAIMER`.
    - **`scripts/generate_sample_reports.py`** writes `sample_reports/riverbend_coffee_owner.html`, `nimbus_labs_investor.html` and `brightpath_agency_lender.html`.
      - It uses a fixed date (2026-12-01) and temporary business folders.
      - It first saves example records: Riverbend's capital comparison (espresso machine, weekend barista, loan paydown) and its "Revenue −20%" scenario; Nimbus's $250k loan vs equity at a $2M pre-money valuation; and Brightpath's "largest customer leaves".
      - The files use LF line endings and come out identical on a rerun with the same library versions.
      - Tests check that the script writes all three and that the committed files exist and are complete.
32. **Polish & QA (Step 12):**
    - **main.py:**
      - The leftover "not built yet" code was removed (`show_not_built` and the unreachable menu branch). The menu tuples keep their third value as `None`.
      - The file description now describes the monthly routine.
      - The welcome screen gets a hint for new users: "Choose 3 below to load a sample business… Type q at any question to go back."
      - The last two lines over 100 characters in main.py were wrapped. Older long lines in `profile.py`, `storage.py`, `test_sample_data.py` and the data generator were left as they are, since they're working code.
    - **`tests/fixtures/zero_revenue_month.csv`:** October 2026 has $5,000 of owner money in (financing) plus rent and Adobe costs, and no revenue. It's used for TESTING.md problem case 4 and in `test_statements.TestZeroRevenueFile`.
    - **README.md:** covers everything in §11.4. The clone URL is https://github.com/andrewslo94/cashpilot.git, and the screenshots are commented out until they're added. The Windows steps use `py -m venv` and include a PowerShell execution-policy tip.
    - **TESTING.md:** the automated test table (302 tests); scenarios 1–3 with steps, expected (from `expected_totals.json`, `PLANTED_ISSUES.md` and hand calculations), actual (from the 2026-12-03 scripted app runs), pass/fail and evidence filenames; extra problem cases covered by tests; a summary; and the screenshot list.
33. **Double-click launchers (after Step 13):**
    - **Mac:** `Start CashPilot.command` is a bash script and must stay executable in git (mode 100755).
    - **Windows:** `Start CashPilot.bat` uses CRLF line endings.
    - **What both do:** go to the folder the launcher is in; if `.venv/.cashpilot-installed` is missing, create `.venv` (Mac `python3`, Windows `py -3` or `python`) and `pip install -r requirements.txt`, then write the marker (an interrupted install is simply retried next time); then run `main.py`. The window stays open at the end.
    - **No setup needed:** the launchers use `.venv`'s Python directly, so nothing has to be activated.
    - **README:** has an "Or start with a double-click" section, with what to do if Gatekeeper, a lost executable bit, or Windows SmartScreen blocks the launcher.
34. **Windowed app (decided 2026-12-03, Steps 14–20):**
    - **Why:** my professor's feedback was that a small coffee shop owner might not get over the learning hurdle of a terminal tool.
    - **Toolkit:** tkinter/ttk from the standard library (no new packages). Charts are the existing seaborn PNGs shown in the window.
    - **Two ways to run it:** `python app.py` starts the windowed app. `python main.py` stays as the terminal version ("advanced mode"), unchanged. Step 20 points the double-click launchers at the windowed app.
    - **Architecture:** a new `gui/` package holds windows only. All calculations stay in `cashpilot/` with tests, and the windows call the same functions as `main.py`. Any new logic a window needs goes into `cashpilot/` with tests first (as in Step 14a).
    - **The 8 usability fixes:**
      1. pages named after the owner's questions
      2. a 3-question setup (name, type of business, today's bank balance; everything else defaults and moves to Settings)
      3. import with a file picker and column matching (other column names, Debit/Credit columns)
      4. a traffic-light home screen with next steps
      5. "What's this?" explanations (`cashpilot/glossary.py`)
      6. a transactions table where any category can be changed
      7. a simple "Can I afford it?" with the full Decision lab under Advanced
      8. a monthly check-in checklist
    - **Feature parity (required): every core feature works in the windowed app.**
      | Core feature | Windowed page | Step |
      |---|---|---|
      | 1 Business setup | Start screen (sample / open / 3-question setup); Settings (profile, loans, thresholds) | 14b, 19 |
      | 2 Import & categorize | Import (file picker, column matching); Transactions (review uncategorized, rules, change any category) | 15, 16 |
      | 3 Budget & performance | How am I doing? (P&L, budget vs actual, trend, KPIs, budget editor) | 17 |
      | 4 Forecast & runway | Will I run out of cash? (summary, chart, assumptions, month-by-month table) | 17 |
      | 5 Risk & controls | What needs my attention? (flags with what/why/what to consider; review buttons) | 18 |
      | 6 Decision lab | Can I afford it? (simple) + Advanced (1–4 options, funding comparison, saved decisions) | 19 |
      | 7 Stress test | What if…? (8 presets, custom, saved scenarios) | 19 |
      | 8 Reports | Share (owner, lender, investor; open in browser) | 18 |
      | Cross-cutting | Home (health cards, 3 things to know, next steps), Activity history, disclaimer on the start screen | 14b, 18 |
    - **Display:** colors always come with words (Critical / Warning / Info / Good), never color alone, so it's readable for colorblind users. No emoji are needed in the window.
    - **Limit:** the owner still needs Python installed. A one-click installer would need PyInstaller, which isn't an allowed package (§10).
35. **Home-screen logic and glossary (Step 14a):**
    - **`insights.health_cards(profile, transactions, types, budget, settings, open_flags)`** returns 4 cards, in order: cash, profit, budget, attention.
      - Each card is {`key`, `title` (the owner's question), `level`, `headline`, `detail`, `action` (the page to open: import, cash, performance, budget, attention)}.
      - Levels are `insights.CARD_LEVELS`: critical, warning, info, good, none. "none" means no complete month yet; that card says "Not enough data yet." and points to Import.
      - **Cash:** level = the more serious of `forecast.runway_level` and `forecast.cushion_level` (the same rules as the flags, so Nimbus is amber at 5.0 months). The sentences go in time order: the cushion, then the month cash runs out, then a "rough guide" note with fewer than 3 complete months.
      - **Profit:** the latest complete month's net cash income and margins vs targets. Green only if net ≥ $0 and both margins meet their targets; otherwise amber. It notes when uncategorized money isn't counted.
      - **Budget:** "No budget yet." (none) points to the budget page. Otherwise the over-budget and under-target rows, biggest $ difference first, at most 3 listed.
      - **Attention:** open flags after reviews; the level is the most serious one. It names the top flag and how many are marked "Needs action".
    - **`insights.next_steps(profile, transactions, budget, open_flags, today)`** returns up to 3 {`text`, `action`} steps, in this order:
      - import (no transactions; no complete month; or data more than 31 days old, never for samples)
      - sort uncategorized (action `transactions`)
      - look at critical and warning flags
      - set a budget
      - share a report (action `share`; needs a complete month)
    - **`cashpilot/glossary.py`:** `TERMS` {key: {term, meaning}} with 43 entries. `explain(name)` and `entry(name)` accept "Cash cushion", "cash-cushion" or "cash_cushion" and raise KeyError for an unknown term. `all_terms()` is sorted by name. Each meaning is ≤ 400 characters and matches the §6 formulas. Default numbers say "by default", and `tests/test_glossary.py` checks them against `config.json`.
36. **The window (Step 14b):**
    - **Starting it:** `python app.py`. `app.CashPilotApp(root, businesses_dir)` takes the businesses folder as a parameter so tests can use a temporary one.
    - **Start screen** (`gui/start_page.py`):
      - shows the purpose, the intended user, the disclaimer, and a note that `python main.py` has every feature too
      - **Try a sample:** one button per sample. If it's already loaded, the owner chooses "Open it as it is" or "Start over" (erases changes, using `load_sample_business(reset=True)`), or Cancel.
      - **Open your business:** a list from `storage.list_businesses`; damaged profiles are listed and give a "File problem" message.
      - **Set up your business:** name, type of business (template drop-down with its description), and today's bank balance. `start_page.build_new_profile` lists every problem at once, accepts "$12,500.00", rejects blank or negative balances, and sets the opening cash date to today. Targets come from the template, with no loans and no setting overrides.
    - **Opening a business** loads and checks the profile and settings, then runs the rules on saved Uncategorized transactions (like the terminal), then shows Home.
    - **Menu** (`app.PAGES`): Home, Monthly check-in, Import a bank file, Transactions, How am I doing?, Will I run out of cash?, What needs my attention?, Can I afford it?, What if...?, Share a report, Activity history, Settings, and Switch business. The current page is highlighted.
      - Pages not yet in the window say "Not built yet in the windowed app (coming in Step N)." and name the terminal option that already does it (the Step 1 rule: no fake buttons).
      - Home-screen buttons use `app.go_to(action)`. "budget" opens "How am I doing?", where the budget editor will live.
    - **Data:** `app.load_business_data(folder)` reads everything fresh each time a page opens: profile, template, types, settings, transactions, budget, risk checks, and open flags after reviews. A damaged file shows a "File problem" page instead of the page.
    - **Home** (`gui/home_page.py`):
      - business name, a SIMULATED SAMPLE DATA tag for samples, and a data line ("N transactions from … to …. Figures are for <month>, the latest complete month.")
      - "3 things to know" (left) and "Next steps" with buttons (right), so the page leads with the 3 things as §2.4 requires
      - four cards: a colored edge, the level as a word, a "What's this?" button (terms in `home_page.CARD_TERMS`), the question, the answer, the detail, and a button to the page
      - the disclaimer at the bottom
    - **Errors:** `root.report_callback_exception = app.report_error`, so any error after a click shows a message, never a crash.
      - Known errors use `app.friendly_message` (the same headings as the terminal's `run_safely`).
      - Unexpected errors add the traceback to `businesses/error_log.txt`, marked "(windowed app)".
    - **Look** (`gui/widgets.py`):
      - ttk "clam" theme on Mac and Windows; fonts are 13 pt on a Mac and 11 pt elsewhere
      - level colors have white text with readable contrast, always with the word
      - window 1180x780, smallest 940x600
      - `WrapLabel` wraps text to its width; it re-wraps only when the width changes (otherwise it loops forever)
      - `ScrollableFrame` scrolls with the wheel or trackpad under the pointer
      - `choose()` is a small dialog with buttons
      - Windows gets sharp text on high-resolution screens (DPI awareness via ctypes)
    - **Tests** (`tests/test_gui.py`, 23):
      - The windows are real but hidden. Buttons are clicked with `.invoke()`, and pop-ups are replaced with recording lists.
      - They're skipped if there's no screen.
      - The layout test (nothing cut off at 940x600) runs in its own Python process with a 2-minute limit, because on a Mac a visible window from a second Tk session in one program freezes. The app only ever makes one.
37. **Import with column matching (Step 15):**
    - **Fields** (`importer.FIELDS`): date, description, amount, money_in, money_out, counterparty, account. A file needs date, description, and either amount or at least one of money_in / money_out.
    - **Names recognized** (`importer.COLUMN_NAMES`): matched after `clean_column_name`, which ignores capitals, spaces and punctuation ("Amount ($)" → "amount"). Within a field, an earlier name wins (e.g. "Transaction Date" over "Posted Date"); the other column is ignored and listed. No name belongs to two fields (tested). If the file has an amount column, money in / money out columns are ignored.
    - **Automatic matching** (`check_file` without `columns`, used by the terminal and samples): the same name twice still raises "more than one '…' column". A missing field raises the old message, plus a tip that the windowed app can match columns by hand.
    - **Money in / money out:** amount = |money in| − |money out|, rounded to cents (a minus sign in a Debit column is ignored). Both blank → missing amount; either not a number → not a number; nets to 0 → zero amount. A skipped row's `values["amount"]` reads "in X, out Y" so the terminal's problem list still shows something.
    - **Columns chosen by hand:** `check_file(..., columns={field: position})`. `importer.column_problems` lists every problem: date or description missing; no amount; both amount and money in/out; a column used twice; a position not in the file. `check_file` raises ImportFileError with them.
    - **Credit-card style files:** `money_out_positive=True` flips the sign of an amount column. It isn't applied to money in / money out columns.
    - **Report** adds `columns` {field: column heading}, `columns_chosen`, and `money_out_positive`. The audit log adds "; columns chosen: date = …, …" and "; money out was shown as positive in the file" when they apply.
    - **`importer.read_preview(path, count=3)`** returns (header, first rows) for showing examples.
    - **Import page** (`gui/import_page.py`):
      1. "Choose a CSV file..." opens the system file picker (`app.ask_open_file`; tests replace it). Cancelling does nothing; file problems show "That file couldn't be imported".
      2. **Match your columns:** one drop-down per field, set to CashPilot's guess (or "(not in this file)"), with an "e.g." from the first rows. Blank or repeated headings are labeled with their column number. There's a checkbox for "money going out is a positive number". Column problems show "Please check the columns" with every problem.
      3. **Check before saving:** rows read, ready to import, dates, money in and out with cents, categorized vs left to sort, skipped by reason, duplicates, columns not used, and up to 25 skipped rows with their file values. "Import N new transactions" saves; with nothing new it says so and has no button.
      - **After saving:** a short confirmation; "Sort them now" (opens Transactions) if anything is uncategorized, and "Go to Home". The page reloads saved transactions, so importing the same file again finds duplicates.
    - **The layout test** also measures the import steps at the smallest window size.
38. **Transactions page and changing categories (Step 16).** This overrides the last sentence of #20: the owner *can* now change a category that's already set.
    - **`categorizer.change_category(folder, keys, category, template)`** changes the saved transactions with those keys to any choosable category, even ones already sorted. Rules never change it back, because they only fill in Uncategorized. It counts only real changes (missing keys and ones already in that category don't count). It logs `category_assigned` as "Changed N transaction(s) to X: <date> <description> (<amount>) from <old>; …" (the first 3, then "and N more"). Uncategorized or an unknown category raises RuleError.
    - **`categorizer.transaction_key(t)`** = (date, description, amount rounded to cents). This is unique among saved transactions, because the importer skips exact repeats.
    - **`categorizer.keyword_reach(keyword, chosen, transactions)`** returns {chosen, matched, others (other Uncategorized transactions it would sort), already (other transactions with a category), exact}. It's the same check as the terminal's rule screen, now shared. The terminal keeps its own copy for now.
    - **`categorizer.TYPE_LABELS`:** plain words for every type, the same as `main.TYPE_LABELS` (tested), plus "uncategorized": "not sorted yet".
    - **`app.show_page(key, **options)`** passes options to the page (here: a confirmation message, which tab, and the search text).
    - **Transactions page** (`gui/transactions_page.py`):
      - a "What's this?" by the title (category, uncategorized, rule)
      - a green "DONE" line after each change (no pop-up)
      - "No transactions yet" with an Import button when there's nothing yet
      - **Tab "To sort (N)":**
        - groups from `group_uncategorized`, up to 20, biggest first, listed as "KEY (count)"
        - the chosen group's transactions in a small table, with the amount and dates
        - a category drop-down showing "Name (type in plain words)", with a "What's this?" for the chosen type (`TYPE_TERMS` maps types to glossary entries)
        - "Save a rule for future imports", on by default, with the keyword prefilled from the group
        - "Sort N transactions"
        - If the keyword isn't exact, the owner sees `reach_text` and chooses "Save the rule", "Go on without a rule", or Cancel. A rule = `create_rule` + `assign_group` for the rest of the group, as in the terminal.
        - With nothing left to sort, it says so and the page opens on the All tab.
      - **Tab "All transactions (N)":**
        - a search (description or customer/vendor name) and a category filter; the table is newest first, with a count under it
        - select one or more rows (Shift, or Command/Ctrl)
        - "Change selected to:" + "Change category"
        - optional "Also save a rule for future imports. Keyword:", prefilled from the first selected row's group key, with the same reach check
        - The search text is kept after a change.
      - **Layout:** the controls are packed below the tables first, so the tables shrink in a small window. The layout test measures both tabs at 940x600.
    - **Template fix:** `general_small_business.json`'s description no longer says categories can be renamed or added.
39. **"How am I doing?" and "Will I run out of cash?" (Step 17):**
    - **Shared pieces** (`gui/widgets.py`):
      - `level_line` is a badge plus text.
      - `grid_table(parent, headings or None, rows)` is a plain table of labels. Row styles: bold (totals), indent (categories), muted. The first column is left-aligned, the rest right-aligned.
      - `chart_image(parent, data_uri, max_width)` shows a `charts.py` PNG at full size, or 3/4, 2/3 or 1/2 size (Tk zoom/subsample) so it fits. `app.chart_width()` = the window width − the menu − 120 (the starting width if the window isn't drawn yet).
      - Charts are made by `cashpilot/charts.py`, imported only when the first chart is drawn (about 0.7 s), and drawn after the page is on screen (`after_idle`), only for the tab being shown.
    - **App:** `app.WINDOW_SIZE`, `SMALLEST_SIZE` and `MENU_WIDTH` are named constants. `ACTION_PAGES` holds (page, options), so the home screen's budget buttons open "How am I doing?" on its Budget vs actual tab.
    - **"How am I doing?"** (`gui/performance_page.py`):
      - **Month picker:** every month in the data, newest first. It opens on the latest complete month (or the last month, labeled partial). The page is rebuilt for the chosen month and keeps the current tab.
      - **Summary first:** revenue vs last month, net cash income and net margin, each margin vs its target (GOOD / WARNING / NO DATA YET line), the budget status, and a note with a "Sort them" button when uncategorized money is left out.
      - **Tabs:**
        - **Profit & loss:** `pl_rows` follows §6.2 and the terminal's layout: this month, last month, $ change, %, and margins in "pts". Then the memo lines, the uncategorized note, the cash-basis note, and the "Where the money went" chart.
        - **Budget vs actual:** the status line, the thresholds, and a table (Category, Budget, Actual, Difference "+$X (+Y%)", Status) with Revenue and Costs sections. "Edit budget", a "What's this?" (budget, variance), and the chart.
        - **Trend:** up to 12 complete months to the chosen month, a summary sentence, an Average row, and the chart.
        - **Industry KPIs:** margins vs targets, then the template's KPIs with their descriptions and notes (burn and runway from `forecast.cash_position`).
      - **Budget editor** (`editing=True`) on the Budget vs actual tab:
        - a box per budgetable category (revenue first), with its type and recent 3-month average
        - "Fill in suggestions from your recent months" (`suggest_budget`; capex left empty), used automatically when there's no budget yet
        - "Change all by %: revenue / spending" + Apply (`adjust_budget`, −100 to 1000)
        - Save: empty or 0 means no budget; not a number or below $0 lists every problem. An unchanged budget says "No changes to save" and isn't logged. Otherwise `save_budget` logs `budget_saved` with "Budget edited: Category: $old -> $new; …" (the first 3, then "and N more"), and the page shows "Budget saved."
    - **"Will I run out of cash?"** (`gui/cash_page.py`):
      - the answer = `insights.cash_card` (the same words and level as Home)
      - **"The numbers":** cash now; the average month (in minus out) with its period; the burn rate (if burning); the runway with its level ("5.0 months (under your 6-month warning level)", or "No limit…"); the safety cushion; when it falls below the cushion (or "already below now"); when it runs out (or "Not in the next 12 months"); and cash at the end of the forecast
      - the forecast chart
      - **"Assumptions behind this forecast"**, always shown
      - "Show / Hide month by month": cash in, cash out, net, cash at month end, and "below cushion" / "below $0"
      - With no complete month, it says a forecast needs one and offers Import.
    - **The layout test** now covers 15 screens (every tab, the budget editor, both cash pages with the table open). It also checks charts, not just text.
40. **Attention, Share, and Activity pages (Step 18):**
    - **"What needs my attention?"** (`gui/attention_page.py`):
      - It says what was checked (the latest complete month, the lookback period, the forecast).
      - A summary line `summary_line`: "Open flags: …" with the most serious level (or GOOD "No open flags…"), plus how many reviewed flags are hidden.
      - Then one panel per open flag, in `run_checks` order: badge, title (+ "(Needs action)"), area, and "Open"/"Close".
      - Open shows what was found, why it matters, and what to consider; the earlier review ("You marked this "…" on <date>. Your note: …"); an optional note (≤ 200 characters, else "Please shorten the note"); and three buttons: Reviewed - OK (hide it), Needs action (keep it on the list), Dismiss (hide it).
      - Saving uses `risk.review_flag` (logged as `flag_reviewed`), then the page shows "Saved: <label> for "<title>"."
      - Last, a "Couldn't check" panel lists `check["unavailable"]`. With no complete month, it shows `risk.NEED_DATA_NOTE` and offers Import.
    - **"Share a report"** (`gui/share_page.py`):
      - Owner, Lender, and Investor / board panels: who each is for, what's inside, and "Make this report"; plus "Make all three".
      - `cashpilot.reports` is imported only when making a report. `share_page.AUDIENCES` copies `reports.AUDIENCES` (tested).
      - After making: a GOOD "Saved the …" line, with an Open button and the path for each report.
      - "Reports you've made" lists saved `.html` files, newest first (up to 12), labeled "Owner report, 2026-12-04" with Open buttons.
      - `app.open_in_browser(path)` = `webbrowser.open(path.as_uri())`; tests replace it.
      - A `ReportError` shows "That report couldn't be made". With no complete month, the page says reports need one, and there are no make buttons.
    - **"Activity history"** (`gui/activity_page.py`):
      - the audit log, newest first
      - a "Show:" drop-down with "All activity" plus each kind present
      - the count, then each entry's "YYYY-MM-DD HH:MM  <label>" and details
      - the first 40, then "Show N older entries"
      - `activity_page.ACTION_LABELS` copies `main.ACTION_LABELS` (tested). A read problem shows a WARNING line; an empty log says "No activity recorded yet."
    - **The layout test** covers 18 screens (adding: a flag opened, the Share page after making a report, and the activity history).
41. **"Can I afford it?" and the Decision lab (Step 19a):**
    - **Page** (`gui/afford_page.py`):
      - the title, a "What's this?" (cushion, runway, DSCR, payback, NPV, IRR, useful life), and "decision support, not advice" wording
      - "Today:" (cash, average month, runway, cushion, DSCR) from `decisions.starting_point`
      - Tabs: Quick check · Advanced: compare options · Advanced: raise money · Saved decisions
      - Without a complete month, only Saved decisions is shown, with Import offered.
    - **Quick check** (usability fix #7):
      - Questions: what it is (blank → "This purchase"), cost, extra money in and extra cost each month (default 0), months it will be useful, and pay "From my cash" or "With a new loan" (rate, term).
      - It is built with `decisions.investment_option` (no salvage) and `evaluate_option`.
      - **`quick_answer(result, start)`** gives the answer:
        - "No…" (CRITICAL) if the lowest cash in 12 months is below $0
        - otherwise "Not comfortably: …" (WARNING), listing the cushion shortfall and any failed debt checks
        - otherwise "Yes, you can afford it…" (GOOD), adding "and the loan payments fit your limits" for a loan
      - Then: "The numbers" (cash after paying, lowest cash, cushion, runway, and the loan payment and DSCR for a loan) with the cash and debt criteria (MET / NOT MET / N/A); "Is it worth it?" (`worth_it_sentence`, plus payback, NPV, IRR); the assumptions; and "Save this check" (`capital_record` with one option).
    - **Advanced** (`gui/decision_lab.py`; the same numbers and wording as the terminal):
      - **Compare options:** add 1–4 options. The kinds are investment, new hire, and pay down a loan (offered only with loans; the default name leaves out a bank in brackets). The hire's defaults are `payroll_burden_pct` and `max_payback_months`. Each added option can be removed, Add is disabled at 4, and "Compare N options" shows the ranks, the side-by-side table (`capital_rows`), each option's criteria, paydown savings, `RANKING_NOTE`, the assumptions, and "Save this comparison".
      - **Raise money:** the amount; "Include a bank loan" (rate, term default 60), "line of credit" (rate), "equity raise" (pre-money), all ticked by default; then Compare shows the table (`funding_rows`), each summary, `NOT_ADVICE`, the assumptions, and Save. It matches TESTING.md scenario 2 exactly.
      - Typed numbers are read by `read_number`: blank means the default or a problem, $ and commas are fine, whole numbers where needed. Every problem is listed under "Please check your answers". Range checks come from `decisions.py` (DecisionError → "That couldn't be calculated").
    - **Saved decisions:** newest first in a list; choosing one shows it (`show_saved_decision`, like the terminal). Saving from any tab opens this tab with a GOOD "Saved "<title>". It's in your reports too."
    - **Styles:** `Panel.TCheckbutton` and `Panel.TRadiobutton` are set up once in `widgets.setup_style`.
    - **Fixes found by stronger checks:**
      - The money pages now cancel a chart that's waiting to be drawn when the page closes (`pending_chart`, `draw_first_chart`, `destroy`). Before, closing a page quickly could leave a stray "invalid command name …draw_chart" message (seen in test output).
      - The layout test also measures checkboxes and choice buttons now, which found the Transactions checkbox cut off at 940x600 (now "Save a rule for future imports"). It covers 21 screens.
42. **"What if…?" and Settings (Step 19b):**
    - **"What if…?"** (`gui/what_if_page.py`):
      - "Current pace:" (cash, net cash flow, runway, cushion) from `scenarios.baseline`, and a "What's this?" (stress test, net cash flow, runway, cushion, DSCR)
      - Tabs: Preset scenarios · Build your own · Saved scenarios. Without a complete month, only Saved scenarios is shown, with Import offered.
      - **Presets:** one button per `scenarios.PRESETS`. The emergency expense reads the amount box next to its button (missing → "Please check your answers"). A preset that can't run here (no customer names, no rent category) shows "That scenario can't run" with the reason (ScenarioError via `app.report_error`).
      - **Build your own:** name (default "My scenario"), revenue %, up to 3 cost categories (drop-down "Category (about $X a month)" + %), a one-time cost, and a new monthly cost. A % without a category is a problem. The ranges are checked by `scenarios.custom`.
      - **Each result** (`show_result`):
        - the name
        - "What changes" (`result["changes"]`)
        - Current pace vs Scenario (`comparison_rows`: net cash income, net cash flow, runway, below the cushion, cash runs out, DSCR, cash at the end)
        - the summary with its level (`scenario_level`, the terminal's rule with "ok" → good, tested against `main.scenario_level`)
        - notes (e.g. the +2 points rate notes, using `latest_proposed_loan` from saved decisions)
        - the assumptions, and "Save this scenario"
        - Saving uses `scenario_record` + `save_scenario` (logged), then shows the Saved tab with a GOOD "Saved …" line.
      - **Saved scenarios:** newest first; choosing one shows it the same way, with its saved date.
    - **Settings** (`gui/settings_page.py`):
      - **Business profile:** the five `profile.EDITABLE_FIELDS` plus a read-only line about the type of business.
        - The page checks the name (`name_problem` with own_slug), numbers, and the date (`ui.parse_date`), listing every problem. Only changed values go to `update_profile`, which checks the rest (e.g. targets 0–100 → "That couldn't be saved") and logs `settings_changed`.
        - A rename reopens the business, so the menu and title show the new name; the folder keeps its name.
        - Nothing changed → "No changes to save."
      - **Alerts & assumptions:** every `SETTING_RULES` entry: its label, with a box holding the value in use. An overridden value shows "Your own value (standard: X)" and a "Use standard" button (`update_profile(..., {key: None})`). "Save changes" reads whole numbers where the rule says int and saves only changed values, with `config` so cross-checks run (e.g. "Runway warning level must be at least the critical level.").
      - **Loans:** each loan (`loan_text`) with Remove (confirmed with `app.ask_choice`, default cancel), and an "Add a loan" form (name, balance, rate, monthly payment, months left, variable rate) checked by `profile.new_loan` and saved by `add_loan` / `remove_loan` (logged).
      - **Budget:** "Edit my budget" opens "How am I doing?" on the Budget tab in the editor.
    - **The layout test** covers 26 screens. It found and fixed: setting names squeezed by the "your own" column (now a small line under each name), and the loan Remove button squeezed by a long description (now packed first).
43. **Monthly check-in (Step 20a).** This overrides #36's "Not built yet" placeholders, which are gone now that every page is built.
    - **`insights.check_in(profile, transactions, types, budget, settings, open_flags, audit_rows, today)`** returns 7 steps {key, title, status, detail, action}, in the routine's order. Statuses are in `CHECK_IN_STATUSES` and come from the data only:
      1. **import:** to_do with no transactions; done for samples ("Sample data: it ends on … and can't be updated."); to_do if the data is more than `STALE_DATA_DAYS` (31) old; otherwise done ("Your transactions run to …").
      2. **sort:** done with no Uncategorized, else to_do ("N transactions to sort, so they count in your numbers.").
      3. **performance:** "See how <latest complete month> went", look, with the profit card's headline.
      4. **budget:** to_do with no budget, else look with the budget card's headline.
      5. **cash:** look, with the cash card's headline.
      6. **attention:** to_do with open critical or warning flags ("N things need a look, starting with: <top title>."), else done ("Nothing urgent is open.").
      7. **share:** done if the audit log has `report_generated` in today's calendar month, else optional.
      - With no complete month, steps 2–7 are waiting ("After you import at least one complete month.").
    - **`insights.check_in_progress(steps)`** = (done, done + to_do).
    - **Page** (`gui/check_in_page.py`):
      - a progress line: GOOD "You're up to date for this month." when every countable step is done, else INFO "N of M steps done."
      - one panel per step: a badge (DONE / TO DO / LOOK / OPTIONAL / LATER), "N. title", the detail, and a button to its page (`STEP_BUTTONS`, via `app.go_to`, so "See the budget" opens the Budget tab)
      - An unreadable activity history just means "made a report" can't be ticked.
    - **`app.PAGES`** is now (key, menu label, page class), with `PAGE_CLASSES` built from it. `BUILT_PAGES` and `show_not_built` were removed. The test "every page opens" clicks every menu item for a sample and checks its page appears with no error.
44. **Launchers and documents for the windowed app (Step 20b).** This overrides §11.4's `python main.py` as the main run command; `python app.py` is now the main one.
    - **Launchers:**
      - Both start `app.py` instead of `main.py`. First they check `import tkinter` with the `.venv` Python. If it's missing, they explain: install Python from python.org (Windows: with "tcl/tk and IDLE"), delete `.venv`, and try again; or use `main.py`.
      - They print "Starting CashPilot... (its window may open behind this one)", and the console window stays open while CashPilot runs.
      - `.command` stays mode 100755 and `.bat` stays CRLF.
      - The Mac launcher was tested on a copy (with a stand-in `app.py`): setup, the tkinter check, and the start all work. The Windows one is still untested.
    - **README:**
      - leads with the windowed app (pages named after questions); the Features table has a "Where in the window" column; "Also included" lists Home, "What's this?", Monthly check-in, Activity history, and the terminal version
      - Requirements mention tkinter (python.org includes it; Homebrew's Python may not) and the smallest screen size, 940 × 600
      - Setup step 4 is `python app.py` (with `python main.py` for the terminal); the double-click section explains the console window
      - "Try it in 2 minutes" uses the window (Riverbend Home → How am I doing? → What needs my attention? (open the duplicate SYSCO flag) → Share; Nimbus cash and raise money; Brightpath What if; Monthly check-in)
      - The CSV section covers the import page, the recognized column names, Debit/Credit, columns matched by hand, the credit-card tick box, and the limit (no extra lines above the column names)
      - tests (471, about 35 s, window tests skipped without a screen), the project structure with `gui/` and `glossary.py`, and updated limitations (any category can be changed, no custom categories, the type of business is fixed, Python must be installed)
      - Screenshot names `w1_…`
    - **TESTING.md:**
      - §1: the automated tests (471; the run on a fresh GitHub clone, 31.9 s) with an updated per-file table
      - §2–4: the rubric scenarios run in the window on 2026-12-04 by a script that does the same clicks as the steps (7 + 7 + 7 checks; the problem cases now include bad setup answers, a .txt file, and columns matched by hand)
      - §5: the summary
      - §6: the terminal version's results from 2026-12-03, quoted (no screenshots needed)
      - §7: 22 window screenshots (`w1_01_home.png` … `w3_07_no_customer_names.png`, `tests_passing.png`) and how to capture just the window on a Mac
    - **Submission draft** (`submission/`, not in git):
      - the memo's trade-off paragraph is now about building the window after the professor's feedback, with the cost that Python is still needed
      - 471 tests, "pages", and both versions tested
      - the memo is 795 words by a plain word count
      - the testing table now covers the window
      - the AI Use Memo gets the dates (Dec 1–4), 29 steps, the window requests (quoted), my decisions, and the problems from Steps 14–20
45. **Example of a good bank file (Step 21a):**
    - **`importer.example_rows(source=EXAMPLE_SOURCE, count=EXAMPLE_ROW_COUNT)`** returns (column names, rows): the first 8 rows of `sample_data/riverbend_coffee_transactions.csv`, keeping only `EXAMPLE_COLUMNS` (date, description, amount, counterparty). It raises ImportFileError if the file can't be read or lacks a column. Taken from the sample, so nothing is made up; a test checks it imports cleanly (8 rows, none skipped) and shows both money in and money out.
    - **`importer.write_example_file(destination, ...)`** saves them as a CSV (UTF-8, `\r\n` line endings like Excel) and returns the row count. OSError (e.g. no such folder) is left to the caller.
    - **Import page** (`gui/import_page.py`): below "Choose a CSV file...", a **"What your file should look like"** panel:
      - `EXAMPLE_INTRO`, the example as a spreadsheet-like table (`file_table`: row numbers, column names in row 1, cell lines, amounts right-aligned), the four `EXAMPLE_RULES`, and **"Save an example file..."** with `EXAMPLE_SAVE_NOTE`
      - saving uses the page's own `ask_save_file` (a save dialog, "CashPilot example.csv" in Documents by default; tests replace it), then a GOOD "Saved <name> (8 example rows) in <folder>." line. Problems show "The example file couldn't be saved".
      - open (with "Hide example") when the business has no transactions; closed ("Show example") once it has some; it closes itself when a file is chosen, so the column matching is in view
      - if the sample file is missing, the panel says "The example couldn't be shown: … See the README's section on bank files." instead of the example
    - **The layout test** covers 28 screens, adding the import page of a new business, and fails if the example table is wider than the page.
46. **Typing examples (Step 21b):**
    - **Why:** the examples go where a wrong entry would silently give a wrong answer: a rate typed as a decimal (0.075 for 7.5%) or a drop typed without its minus sign.
    - **Setup** (`start_page.py`): `question(parent, text, example="")` shows a bold question with a grey example; "1. Business name" gets `NAME_EXAMPLE` ("e.g. Corner Cafe"). The balance's example is in `BALANCE_NOTE` under its box ("e.g. 12500 or $12,500.00", the same as its error message), because next to the question it didn't fit the narrow setup panel.
    - **"What if…?"** (`what_if_page.py`):
      - `CUSTOM_QUESTIONS` (key, question, example) gives Build your own an example column ("-10 = 10% less; 5 = 5% more", "e.g. 8000 for a repair", "e.g. 1200 for a lease", "e.g. Slow winter"); its boxes are now 14 wide
      - `CATEGORY_HINT` sits under "Change a cost category by a %"
      - the presets' intro says to type the emergency amount first (e.g. 10000)
      - **the presets are one per line**, because the old two-column grid was 117 px past its box's edge at 940×600 (from Step 19b; found by the new check below)
    - **Settings** (`settings_page.py`):
      - Profile hints: "$, e.g. 12500", "YYYY-MM-DD, e.g. 2026-11-30", "e.g. 65 means 65%", "e.g. 8 means 8%". The old date hint was 66 px past the edge; its explanation is now a sentence under the boxes ("The opening cash balance is what was in the bank on the opening cash date. Transactions after that date are added to it.").
      - `LOAN_QUESTIONS` (key, question, example) uses the sample coffee shop's loan: "e.g. Equipment loan", "e.g. 27746.25", "e.g. 7.5 means 7.5%", "e.g. 1202.28", "e.g. 25". The loan name's label is now just "Loan name", and its boxes are 18 wide.
      - Alerts & assumptions gets no examples, because each box already shows its current value.
    - **Tests:** every example is typed into the app and must be accepted, with the expected result (e.g. -10 → "Revenue -10%: -$…"; the 7.5% loan saves as 7.5).
    - **The layout test** (`measure_layout`'s `cut_off`) also reports anything past the right edge of a box it's in (`past_an_edge`: Labels, Buttons, Checkbuttons, Radiobuttons, Entries, Comboboxes; it stops at a scroll area's canvas). A first attempt that compared whole boxes' requested widths gave false alarms (wrapping text asks for more than it needs). It covers 29 screens, adding "what if: build your own".

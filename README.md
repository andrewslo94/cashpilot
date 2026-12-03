# CashPilot — A Virtual CFO for Small Businesses

CashPilot is a menu-driven Python program that acts as a "virtual CFO" for a small business
that can't afford one. You import the business's bank transactions as a CSV file, and CashPilot
turns them into a monthly financial routine. It categorizes the spending, builds a cash-basis
P&L and budget comparison, and forecasts cash and runway. It also flags financial and
internal-control risks and compares decisions like buying equipment or taking a loan. It
stress-tests "what if" shocks and writes reports for the owner, a lender, or investors. Every
screen and report leads with the few things that matter most, so the owner gets answers
without having to read every number.

> **Disclaimer:** CashPilot provides decision support based on your data and stated assumptions.
> It is not financial, legal, or tax advice. Consult a qualified professional before major
> decisions.

Built for INFO SYS 201 (AI in Business) with an AI coding agent. The program itself uses **no
AI and no internet**. Development notes are in [DEVLOG.md](DEVLOG.md), and test evidence is in
[TESTING.md](TESTING.md).

---

## Who it's for and the problem it solves

**Intended user:** the owner or operator of a small business with about 1–50 employees and no
finance staff, such as a coffee shop, an early-stage tech startup, or a service agency.

**The problem:** most small businesses can't afford a CFO (often $150,000 or more a year), and
most owners aren't trained in finance. They have bank data, but no clear answers to:

- Am I profitable, and where is my money going?
- Am I sticking to my budget?
- How long will my cash last?
- What risks am I exposed to?
- Can I afford this purchase, hire, or loan, and how should I pay for it?
- How do I explain my numbers to a lender, investor, or board?

**People who read the reports:** lenders, investors, and advisors, through the generated
reports.

---

## Features

The menu follows the owner's monthly routine: **set up → import → budget & performance → cash
forecast → risk check → decision lab → stress test → stakeholder reports.** All features share
the same saved business data.

| # | Feature | What it does |
|---|---|---|
| 1 | **Business setup** | Create, open, or switch businesses. Four industry templates (coffee shop, SaaS startup, service agency, general) supply categories, keyword rules, margin targets, and industry KPIs. All settings can be edited later. |
| 2 | **Import & categorize** | Imports a bank CSV and checks every row: bad rows are listed with their row number and skipped, and duplicates are skipped. Keyword rules sort transactions into categories. Anything left over is grouped on a review screen, where you can save a rule so it's automatic next time. |
| 3 | **Budget & performance** | Monthly cash-basis P&L with change vs last month, budget vs actual (On track / Over budget / Under target), margin targets, a 12-month trend, and industry KPIs. Budgets can be suggested from your last 3 months. |
| 4 | **Cash forecast & runway** | A 12-month projection, burn rate, runway, and the month cash would drop below your safety cushion or run out. The assumptions are always shown. |
| 5 | **Risk & controls check** | 12 checks, including low runway, margins below target, spending spikes, budget overruns, duplicate payments, large payments, customer and vendor concentration, debt coverage (DSCR), and uncategorized spending. Each flag says what was found, why it matters, and what to consider, and you can mark it reviewed. |
| 6 | **Decision lab** | Compare up to 4 uses of money (an investment, a new hire, paying down a loan) by NPV, IRR, payback, cash, and runway against your own criteria. Compare a bank loan, a line of credit, and equity for the same amount. |
| 7 | **What-if stress test** | 8 preset shocks (revenue −10/−20/−30%, largest customer leaves, rent +10%, payroll +15%, an emergency expense, interest rates +2 points) plus custom scenarios, each shown as current pace vs scenario. |
| 8 | **Stakeholder reports** | One self-contained HTML file per report for the owner, a lender, or investors/board, with seaborn charts, the assumptions, and the disclaimer. It opens in any browser with no internet. |

Also included:

- **"3 things to know" dashboard:** the most important items, ranked.
- **Status line:** every screen's header shows the open flag count.
- **Activity history:** an audit log of every import, rule, budget, review, decision, scenario,
  and report.
- **Cancel anywhere:** type `q` at any question to go back.

### Screenshots

_(Screenshots will be added here.)_

<!--
![Dashboard](screenshots/s1_dashboard.png)
![Budget vs actual](screenshots/s1_budget_vs_actual.png)
![Cash forecast](screenshots/s2_nimbus_forecast.png)
![Owner report](screenshots/s1_owner_report.png)
-->

---

## Requirements

- **Python 3.10 or newer** (tested with Python 3.13). Check with `python3 --version` on Mac or
  `py --version` on Windows.
- **pandas 2.3.3** and **seaborn 0.13.2** (seaborn installs matplotlib). These are listed in
  `requirements.txt` and installed in step 3 below.
- Works on **Mac and Windows**. No internet is needed after installing.

---

## Setup and run

### Mac (Terminal or the VS Code terminal)

1. **Get the project.** Either:
   - clone it: `git clone https://github.com/andrewslo94/cashpilot.git` then `cd cashpilot`, or
   - download it: on GitHub, click **Code → Download ZIP**, unzip it, and `cd` into the folder.
2. **Create and turn on a virtual environment** (a private Python setup just for this
   project):
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   Your prompt now starts with `(.venv)`.
3. **Install the two packages:**
   ```
   pip install -r requirements.txt
   ```
4. **Start CashPilot:**
   ```
   python main.py
   ```

### Windows (Command Prompt or PowerShell)

1. **Get the project.** Clone it as above, or download and unzip the ZIP, then `cd` into the
   folder.
2. **Create and turn on a virtual environment:**
   ```
   py -m venv .venv
   .venv\Scripts\activate
   ```
   In PowerShell, if activation is blocked, run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again.
3. **Install the packages:**
   ```
   pip install -r requirements.txt
   ```
4. **Start CashPilot:**
   ```
   python main.py
   ```

Next time, you only need to turn the virtual environment on (step 2's second line) and run
`python main.py`. Run the commands from the project folder so CashPilot can find its files.

### Or start with a double-click

You can skip typing commands:

- **Mac:** double-click **`Start CashPilot.command`** in Finder. A Terminal window opens and
  CashPilot starts.
- **Windows:** double-click **`Start CashPilot.bat`** in File Explorer. A Command Prompt window
  opens and CashPilot starts.

The first time, the launcher does setup steps 2 and 3 for you: it creates the virtual
environment and installs pandas and seaborn. This takes about a minute and needs internet once.
After that, it starts right away. Python 3.10 or newer must already be installed (from
[python.org](https://www.python.org); on Windows, tick **"Add python.exe to PATH"** during the
install).

If your computer blocks the launcher:

- **Mac, "can't be opened":** right-click the file, choose **Open**, then **Open** again. On newer
  macOS you may instead need **System Settings → Privacy & Security → Open Anyway**.
- **Mac, it opens as a text file:** in Terminal, from the project folder, run
  `chmod +x "Start CashPilot.command"` once.
- **Windows, "Windows protected your PC":** click **More info**, then **Run anyway**.

---

## Try it in 2 minutes

The sample businesses are **simulated** (made up) and have problems planted on purpose, so
every feature has something to show.

1. Run `python main.py` (or double-click the launcher). On the business menu, choose **3** (Load
   a sample business), then **1** (Riverbend Coffee Co.). It loads 18 months of transactions,
   already categorized.
2. Choose **1, Dashboard.** You'll see the 3 things to know: a November loss, a $3,480 repair
   spike, and gross margin below target. You'll also see cash, runway, and budget status at a
   glance.
3. Choose **4, Budget & performance**, then **1** for the November P&L and **2** for budget vs
   actual. Repairs are 1,292% over budget, and card sales are 28% under target.
4. Choose **6, Risk & controls.** Pick the duplicate Sysco payment to see what was found, why
   it matters, and what to consider, then mark it **Reviewed – OK**.
5. Choose **9, Generate stakeholder report**, then **1** (Owner). Answer **y** to open it in
   your browser.

Then try the other two samples (on the main menu choose **12, Switch business**, then **3**):

- **Nimbus Labs** (a SaaS startup with about 5 months of runway): try **5**, Cash forecast.
  Then try **7 → 2**, Decision lab → compare raising $250,000 with a 9% loan vs equity at a
  $2,000,000 pre-money valuation.
- **Brightpath Agency** (one client is about 45% of revenue): try **8 → 4**, Stress test →
  Largest customer leaves.

Don't want to run anything? Open the finished reports in [`sample_reports/`](sample_reports/) in
any browser.

Every planted issue and the result CashPilot should give is listed in
[`sample_data/PLANTED_ISSUES.md`](sample_data/PLANTED_ISSUES.md).

---

## Importing your own bank data (CSV format)

Export your transactions from your bank (or a spreadsheet) as a **CSV** file. Create a business
(business menu **2**), then choose **2, Import transactions** and type the file's location, or
drag the file into the terminal window.

| Column | Required? | Notes |
|---|---|---|
| `date` | Yes | `YYYY-MM-DD` (2026-11-30) or `MM/DD/YYYY` (11/30/2026) |
| `description` | Yes | The bank's description, e.g. `SYSCO FOODS INV 55120` |
| `amount` | Yes | **Positive = money in, negative = money out.** `$`, thousands commas (`1,234.56`), and accounting-style `(45.00)` are accepted. |
| `counterparty` | No | The customer's or vendor's name. Needed for the customer and vendor concentration checks and the "largest customer leaves" scenario. |
| `account` | No | Which bank account, e.g. `Checking` |

Example:

```
date,description,amount,counterparty
2026-11-02,SQUARE DEPOSIT,1523.40,
2026-11-10,BLUE BOTTLE ROASTERS WHOLESALE,-1210.00,Blue Bottle Roasters
11/12/2026,RENT - MILLRACE PROPERTIES LLC,-4800.00,Millrace Properties LLC
```

How CashPilot handles the file:

- **Column names** can use any capitals and extra spaces. Other columns are ignored and listed.
- **Bad rows are skipped and listed,** with their row number and the original values. That
  includes a missing or invalid date, a blank description, and a missing, non-numeric, or zero
  amount. The rest of the file still imports.
- **Exact duplicates are skipped and counted** (same date, description, and amount, whether
  saved before or repeated in the file). Importing the same file twice never counts anything
  twice.
- **Nothing is saved until you confirm** the import summary: rows read, ready to import, dates,
  money in and out, how many were categorized, and what was skipped and why.
- **Encodings:** files saved by Excel (UTF-8, with or without its hidden marker) or older
  Windows programs (cp1252) both work.

Try the problem file [`sample_data/malformed_transactions.csv`](sample_data/malformed_transactions.csv)
to see the import report.

---

## Running the tests

With the virtual environment on, from the project folder:

```
python -m unittest discover tests
```

Expected result: `Ran 302 tests ... OK` (about 8 seconds; drawing the report charts takes a
moment). The tests:

- check the finance formulas against textbook answers (loan payment, NPV, IRR)
- check the P&L against hand-calculated fixtures in `tests/fixtures/`
- check that every planted issue in the sample data is found
- build all three reports for all three sample businesses

See [TESTING.md](TESTING.md) for the rubric scenarios with expected vs actual results.

Two helper scripts rebuild the committed sample files:

```
python scripts/generate_sample_data.py       # the sample CSVs, profiles, budgets, answer key
python scripts/generate_sample_reports.py    # the three reports in sample_reports/
```

Both give the same files every time (the sample data uses fixed random seeds).

---

## Project structure

```
cashpilot/
├── main.py                  # start here: menus and screens only
├── Start CashPilot.command  # Mac: double-click to set up (first time) and start
├── Start CashPilot.bat      # Windows: double-click to set up (first time) and start
├── config.json              # default thresholds (runway, budget, risk checks, ...)
├── requirements.txt         # pandas, seaborn (pinned versions)
├── README.md  TESTING.md  DEVLOG.md  CLAUDE.md (the full project specification)
├── cashpilot/               # all the rules and calculations (no menus), each one tested
│   ├── ui_helpers.py        # input questions with checking, money/percent formatting
│   ├── storage.py           # reading and saving files, business folders, audit log
│   ├── profile.py           # business profiles, templates, settings, sample businesses
│   ├── importer.py          # CSV import, row checks, import report
│   ├── categorizer.py       # keyword rules, grouping uncategorized transactions
│   ├── statements.py        # P&L, budget vs actual, trend, KPIs, current cash
│   ├── forecast.py          # 12-month forecast, burn rate, runway, cash cushion
│   ├── risk.py              # the 12 risk and control checks, flag reviews
│   ├── insights.py          # "3 things to know" and good news
│   ├── finance_math.py      # loan payment, amortization, NPV, IRR, payback, equity
│   ├── decisions.py         # Decision lab: uses of money and ways to raise it
│   ├── scenarios.py         # what-if stress tests
│   ├── charts.py            # seaborn charts for the reports
│   └── reports.py           # self-contained HTML reports
├── templates/               # industry templates (categories, rules, targets, KPIs)
├── sample_data/             # simulated sample CSVs, profiles, budgets, answer key,
│                            #   malformed test file, PLANTED_ISSUES.md
├── sample_reports/          # one finished report per sample business
├── scripts/                 # generate_sample_data.py, generate_sample_reports.py
├── tests/                   # 16 test files + fixtures/ (hand-calculated data)
└── businesses/              # created when you use CashPilot (not in git): one folder per
                             #   business with its profile, transactions, rules, budget,
                             #   decisions, scenarios, flag reviews, audit log, reports
```

Your data stays on your computer in `businesses/`. Settings you change are saved there too, as
overrides of `config.json`.

---

## Assumptions and limitations

- **Cash basis only.** CashPilot counts money when it goes in or out of the bank. It isn't
  accrual accounting, and there's no balance sheet, invoices owed, or bills due. Transfers
  between your own accounts are left out. Loan or investor money received is cash, not revenue.
- **"Latest month" = the latest complete month in your data.** A month counts once the data
  reaches within 3 days of its end. Most checks use the last 3 complete months.
- **Forecasts repeat your average month.** They don't model seasonality. Revenue growth is 0%
  unless you change it in Settings, and one-time equipment purchases aren't repeated. Every
  forecast, decision, and scenario lists its assumptions.
- **Categories come from the industry template.** You can't add your own categories or change
  a category that's already set (yet), but you can save keyword rules.
- **Customer and vendor checks need names** in the `counterparty` column. Card and online
  payment deposits combine many customers, so those checks say "unavailable" rather than guess.
- **Simplified financing.** The line of credit is interest-only, equity uses the valuation you
  enter, and debt paydown is one extra payment now.
- **One user, one computer.** There are no logins, approvals, or cloud sync.
- **The sample data is simulated.** Riverbend Coffee Co., Nimbus Labs, and Brightpath Agency are
  fictional and labeled SIMULATED SAMPLE DATA. Default margin targets in the templates are rough
  starting points, not industry benchmarks.
- **Not advice.** CashPilot checks options against *your* criteria and shows trade-offs. It never
  tells you what to do. It doesn't produce tax returns, audited statements, or SEC filings.

---

## Future roadmap (not in this version)

- Full accrual accounting and a balance sheet
- Accounts receivable/payable aging and working-capital management
- Direct imports from QuickBooks, Xero, and bank-specific formats
- Seasonality-aware forecasting
- M&A target valuation
- Pricing elasticity and break-even analysis
- Estimated tax set-aside (clearly labeled as an estimate)
- Industry KPI benchmarking
- Multi-user access with roles and approvals
- A web interface
- Capital-markets financing for larger companies (IPOs, bonds)
- Investor cap-table modeling

---

## Disclaimer

CashPilot provides decision support based on your data and stated assumptions. It is not
financial, legal, or tax advice. Consult a qualified professional before major decisions. All
sample businesses and transactions are simulated.

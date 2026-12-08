# CashPilot — A Virtual CFO for Small Businesses

CashPilot is a Python program that acts as a "virtual CFO" for a small business that can't
afford one. It opens in a simple window, with pages named after an owner's questions:

- How am I doing?
- Will I run out of cash?
- What needs my attention?
- Can I afford it?

You import the business's bank transactions as a CSV file, and CashPilot turns them into a
monthly financial routine:

- It sorts the transactions into categories.
- It builds a cash-basis P&L and budget comparison.
- It forecasts cash and runway.
- It flags financial and internal-control risks.
- It compares decisions like buying equipment or taking a loan.
- It stress-tests "what if" shocks.
- It writes reports for the owner, a lender, or investors.

Every screen and report leads with the few things that matter most, so the owner gets answers
without reading every number. A terminal version with the same features is included for
advanced users.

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

The pages follow the owner's monthly routine: **set up → import → budget & performance → cash
forecast → risk check → decisions → what-ifs → reports.** All of them share the same saved
business data.

| # | Feature | Where in the window | What it does |
|---|---|---|---|
| 1 | **Business setup** | Start screen, Settings | Try a sample, open a business, or set one up with three questions (name, type of business, today's bank balance). Four industry templates (coffee shop, SaaS startup, service agency, general) supply categories, keyword rules, margin targets, and industry KPIs. Settings changes profile values, alert levels, and loans. |
| 2 | **Import & categorize** | Import a bank file, Transactions | Pick the bank's CSV with a file picker. CashPilot matches its columns (common bank names and Debit/Credit columns are recognized, and you can match them by hand), checks every row, lists bad rows with their row number, and skips duplicates. Keyword rules sort transactions into categories. You sort the rest, change any category, and save rules for next time. |
| 3 | **Budget & performance** | How am I doing? | A short summary first, then tabs: the monthly cash-basis P&L with change vs last month, budget vs actual (On track / Over budget / Under target), a 12-month trend, and industry KPIs, with charts. The budget editor can suggest a budget from your last 3 months. |
| 4 | **Cash forecast & runway** | Will I run out of cash? | The answer first, then a 12-month projection with a chart, burn rate, runway, and the month cash would drop below your safety cushion or run out. The assumptions are always shown. |
| 5 | **Risk & controls check** | What needs my attention? | 12 checks, including low runway, margins below target, spending spikes, budget overruns, duplicate payments, large payments, customer and vendor concentration, debt coverage (DSCR), and uncategorized spending. Each flag says what was found, why it matters, and what to consider, and you can mark it reviewed. |
| 6 | **Decision lab** | Can I afford it? | A quick check for one purchase gives a plain answer ("Yes, you can afford it" / "Not comfortably" / "No"). Under Advanced, compare up to 4 uses of money (an investment, a new hire, paying down a loan) by NPV, IRR, payback, cash, and runway against your own criteria, or compare a bank loan, a line of credit, and equity for the same amount. |
| 7 | **What-if stress test** | What if...? | 8 preset shocks (revenue −10/−20/−30%, largest customer leaves, rent +10%, payroll +15%, an emergency expense, interest rates +2 points) plus your own scenarios, each shown as current pace vs scenario. |
| 8 | **Stakeholder reports** | Share a report | One self-contained HTML file per report for the owner, a lender, or investors/board, with charts, the assumptions, and the disclaimer. It opens in any browser with no internet. |

Also included:

- **Home screen:** "3 things to know", next steps, and four traffic-light cards (cash, profit,
  budget, attention) that answer in plain sentences.
- **"What's this?" buttons:** plain-English explanations of the finance terms on the page,
  such as runway, cash cushion, gross margin, DSCR, and NPV.
- **Monthly check-in:** the routine as a seven-step checklist that ticks itself off from your
  data.
- **Activity history:** a record of every import, rule, category change, budget, review,
  decision, scenario, report, and settings change.
- **The terminal version** (`python main.py`) has every feature too, for people who prefer
  typing.

### Screenshots

_(Screenshots will be added here.)_

<!--
![Home screen](screenshots/w1_01_home.png)
![How am I doing?](screenshots/w1_05_pl.png)
![Will I run out of cash?](screenshots/w2_02_nimbus_cash.png)
![Owner report](screenshots/w1_07_owner_report.png)
-->

---

## Requirements

- **Python 3.10 or newer** (tested with Python 3.13), **including tkinter**, Python's built-in
  window toolkit. The installers from [python.org](https://www.python.org) include it. (Some
  other installs, such as Homebrew's Python on a Mac, leave it out. Use python.org's instead,
  or run the terminal version.) Check with `python3 --version` on Mac or `py --version` on
  Windows.
- **pandas 2.3.3** and **seaborn 0.13.2** (seaborn installs matplotlib). These are listed in
  `requirements.txt` and installed in step 3 below.
- Works on **Mac and Windows**, on screens at least 940 × 600. No internet is needed after
  installing.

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
   python app.py
   ```
   The CashPilot window opens. If it opens behind VS Code, look for the Python icon in the
   Dock. For the terminal version, run `python main.py` instead.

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
   python app.py
   ```
   For the terminal version, run `python main.py` instead.

Next time, you only need to turn the virtual environment on (step 2's second line) and run
`python app.py`. Run the commands from the project folder so CashPilot can find its files.

### Or start with a double-click

You can skip typing commands:

- **Mac:** double-click **`Start CashPilot.command`** in Finder.
- **Windows:** double-click **`Start CashPilot.bat`** in File Explorer.

A Terminal (or Command Prompt) window opens first and shows the setup progress, then the
CashPilot window opens. Leave the first window open while you use CashPilot, and close it after
CashPilot closes.

The first time, the launcher does setup steps 2 and 3 for you: it creates the virtual
environment and installs pandas and seaborn. This takes about a minute and needs internet once.
After that, it starts right away. Python 3.10 or newer must already be installed, from
[python.org](https://www.python.org). On Windows, tick **"Add python.exe to PATH"** during the
install. If your Python can't open windows (no tkinter), the launcher says so and explains what
to do.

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

1. Start CashPilot (`python app.py` or double-click the launcher). Under **Try a sample
   business**, click **Riverbend Coffee Co.** It loads 18 months of transactions, already
   categorized.
2. **Home** shows the 3 things to know: a November loss (net margin below target), a spending
   spike in Repairs & Maintenance, and gross margin below target. Below them are four
   traffic-light cards. Click any card's **What's this?** for plain-English explanations.
3. Click **How am I doing?**: November revenue was $41,138, 29.9% below October. On the
   **Budget vs actual** tab, Repairs & Maintenance is 1,292% over budget and Card Sales is 28%
   under.
4. Click **What needs my attention?**, then **Open** on "Possible duplicate payment: SYSCO
   FOODS INV 88213" to see what was found, why it matters, and what to consider. Mark it
   **Reviewed – OK**.
5. Click **Share a report**, then **Make this report** for the Owner report, then **Open** to see
   it in your browser.

Then try the other two samples (**Switch business** at the bottom of the menu):

- **Nimbus Labs** (a SaaS startup with about 5 months of runway): try **Will I run out of
  cash?** Then try **Can I afford it? → Advanced: raise money**: $250,000 as a 9% loan over
  60 months vs equity at a $2,000,000 pre-money valuation.
- **Brightpath Agency** (one client is about 45% of revenue): try **What if...? → Largest
  customer leaves**.

Finally, open **Monthly check-in** to see what's done and what's left for the month.

Don't want to run anything? Open the finished reports in [`sample_reports/`](sample_reports/) in
any browser.

Every planted issue and the result CashPilot should give is listed in
[`sample_data/PLANTED_ISSUES.md`](sample_data/PLANTED_ISSUES.md).

---

## Importing your own bank data (CSV format)

Download your transactions from your bank's website as a **CSV** file (look for "Export" or
"Download"). Set up your business on the start screen, then click **Import a bank file**.

Not sure what your file should look like? The import page shows **"What your file should look
like"**: the first rows of the sample coffee shop's file as Excel or Numbers would show them,
and the few rules a file has to follow. **Save an example file...** saves those rows as a CSV
file, so you can open it in Excel or Numbers to see the layout, or replace the rows with your
own transactions and import it. The example is open until your business has transactions;
after that, click **Show example**.

Then click **Choose a CSV file...** and pick your file. Nothing is saved until you've checked
it:

1. **Match your columns.** CashPilot guesses which column holds what from the column names,
   and shows an example from your file next to each guess. Change any that look wrong.
2. **Check before saving.** It shows rows read, ready to import, dates, money in and out, how
   many were categorized, and what was skipped and why. Then click **Import**.

| What CashPilot needs | Required? | Column names it recognizes (any capitals or punctuation) |
|---|---|---|
| Date | Yes | `date`, `transaction date`, `posted date`, `posting date`, ... Format `YYYY-MM-DD` (2026-11-30) or `MM/DD/YYYY` (11/30/2026) |
| Description | Yes | `description`, `memo`, `narrative`, ... e.g. `SYSCO FOODS INV 55120` |
| Amount | Yes, or the next two | `amount`, `amount ($)`, `transaction amount`, ... **Positive = money in, negative = money out.** `$`, thousands commas (`1,234.56`), and accounting-style `(45.00)` are accepted. |
| Money in / money out | Instead of one amount | `credit`/`debit`, `deposits`/`withdrawals`, `money in`/`money out`, ... |
| Customer or vendor name | No | `counterparty`, `payee`, `name`, `merchant`, `vendor`, `customer`. Needed for the customer and vendor concentration checks and the "largest customer leaves" scenario. |
| Account | No | `account`, `account name`, `account number` |

The full list of names is `COLUMN_NAMES` in [`cashpilot/importer.py`](cashpilot/importer.py).
If your file uses other names, match the columns by hand on the import page. For a credit card
file where purchases are positive numbers, tick **"money going out is a positive number"**.

Example:

```
date,description,amount,counterparty
2026-11-02,SQUARE DEPOSIT,1523.40,
2026-11-10,BLUE BOTTLE ROASTERS WHOLESALE,-1210.00,Blue Bottle Roasters
11/12/2026,RENT - MILLRACE PROPERTIES LLC,-4800.00,Millrace Properties LLC
```

How CashPilot handles the file:

- **Bad rows are skipped and listed,** with their row number and the original values. That
  includes a missing or invalid date, a blank description, and a missing, non-numeric, or zero
  amount. The rest of the file still imports.
- **Exact duplicates are skipped and counted** (same date, description, and amount, whether
  saved before or repeated in the file). Importing the same file twice never counts anything
  twice.
- **Columns CashPilot doesn't use are listed** and ignored.
- **Encodings:** files saved by Excel (UTF-8, with or without its hidden marker) or older
  Windows programs (cp1252) both work.
- **Not handled yet:** extra lines above the column names (some banks add account details
  there), or files with no column names at all. Delete those lines first.

Try the problem file [`sample_data/malformed_transactions.csv`](sample_data/malformed_transactions.csv)
to see the import report. The terminal version (`python main.py`, option 2) imports the same
files and recognizes the same column names; it just can't match columns by hand.

---

## Running the tests

With the virtual environment on, from the project folder:

```
python -m unittest discover tests
```

Expected result: `Ran 479 tests ... OK` (about 35 seconds: drawing charts and making reports
takes a moment). The tests:

- check the finance formulas against textbook answers (loan payment, NPV, IRR)
- check the P&L against hand-calculated fixtures in `tests/fixtures/`
- check that every planted issue in the sample data is found
- build all three reports for all three sample businesses
- open every page of the windowed app with real (hidden) windows, click its buttons, and read
  what it shows
- check that nothing is cut off at the smallest window size (this one briefly opens an invisible
  window)

The window tests are skipped automatically on a computer without a screen. See
[TESTING.md](TESTING.md) for the rubric scenarios with expected vs actual results.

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
├── app.py                   # start here: the windowed app (python app.py)
├── main.py                  # the terminal version (python main.py): menus and screens
├── Start CashPilot.command  # Mac: double-click to set up (first time) and start the window
├── Start CashPilot.bat      # Windows: double-click to set up (first time) and start the window
├── config.json              # default thresholds (runway, budget, risk checks, ...)
├── requirements.txt         # pandas, seaborn (pinned versions)
├── README.md  TESTING.md  DEVLOG.md  CLAUDE.md (the full project specification)
├── gui/                     # the window's pages (they show things; no calculations)
│   ├── widgets.py           # shared look: colors, fonts, tables, charts, "What's this?"
│   ├── start_page.py        # try a sample, open a business, 3-question setup
│   ├── home_page.py         # 3 things to know, next steps, traffic-light cards
│   ├── check_in_page.py     # the Monthly check-in
│   ├── import_page.py       # file picker, column matching, check before saving
│   ├── transactions_page.py # sort uncategorized, change any category, rules
│   ├── performance_page.py  # How am I doing? (P&L, budget + editor, trend, KPIs)
│   ├── cash_page.py         # Will I run out of cash?
│   ├── attention_page.py    # What needs my attention? (flags and reviews)
│   ├── afford_page.py       # Can I afford it? (quick check, saved decisions)
│   ├── decision_lab.py      # Advanced: compare options, ways to raise money
│   ├── what_if_page.py      # What if...? (presets, your own, saved)
│   ├── share_page.py        # Share a report
│   ├── activity_page.py     # Activity history
│   └── settings_page.py     # profile, alerts and assumptions, loans
├── cashpilot/               # all the rules and calculations (no screens), each one tested
│   ├── ui_helpers.py        # terminal input questions, money/percent formatting
│   ├── storage.py           # reading and saving files, business folders, audit log
│   ├── profile.py           # business profiles, templates, settings, sample businesses
│   ├── importer.py          # CSV import, column matching, row checks, import report
│   ├── categorizer.py       # keyword rules, grouping and changing categories
│   ├── statements.py        # P&L, budget vs actual, trend, KPIs, current cash
│   ├── forecast.py          # 12-month forecast, burn rate, runway, cash cushion
│   ├── risk.py              # the 12 risk and control checks, flag reviews
│   ├── insights.py          # "3 things to know", home cards, next steps, check-in
│   ├── glossary.py          # plain-English meanings for "What's this?"
│   ├── finance_math.py      # loan payment, amortization, NPV, IRR, payback, equity
│   ├── decisions.py         # Decision lab: uses of money and ways to raise it
│   ├── scenarios.py         # what-if stress tests
│   ├── charts.py            # seaborn charts for the window and the reports
│   └── reports.py           # self-contained HTML reports
├── templates/               # industry templates (categories, rules, targets, KPIs)
├── sample_data/             # simulated sample CSVs, profiles, budgets, answer key,
│                            #   malformed test file, PLANTED_ISSUES.md
├── sample_reports/          # one finished report per sample business
├── scripts/                 # generate_sample_data.py, generate_sample_reports.py
├── tests/                   # 18 test files + fixtures/ (hand-calculated data)
└── businesses/              # created when you use CashPilot (not in git): one folder per
                             #   business with its profile, transactions, rules, budget,
                             #   decisions, scenarios, flag reviews, audit log, reports
```

Your data stays on your computer in `businesses/`. Settings you change are saved there too, as
overrides of `config.json`. The window and the terminal version use the same files, so you can
switch between them.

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
- **Categories come from the industry template.** You can change any transaction's category
  and save keyword rules, but you can't add categories of your own. The type of business can't
  be changed after setup.
- **Customer and vendor checks need names** in a customer or vendor column. Card and online
  payment deposits combine many customers, so those checks say "unavailable" rather than guess.
- **Simplified financing.** The line of credit is interest-only, equity uses the valuation you
  enter, and debt paydown is one extra payment now.
- **One user, one computer.** There are no logins, approvals, or cloud sync. Python must be
  installed: a one-click installer would need a packaging tool outside this project's allowed
  packages.
- **The sample data is simulated.** Riverbend Coffee Co., Nimbus Labs, and Brightpath Agency are
  fictional and labeled SIMULATED SAMPLE DATA. Default margin targets in the templates are rough
  starting points, not industry benchmarks.
- **Not advice.** CashPilot checks options against *your* criteria and shows trade-offs. It never
  tells you what to do. It doesn't produce tax returns, audited statements, or SEC filings.

---

## Future roadmap (not in this version)

- Full accrual accounting and a balance sheet
- Accounts receivable/payable aging and working-capital management
- Direct imports from QuickBooks, Xero, and more bank-specific formats
- Seasonality-aware forecasting
- M&A target valuation
- Pricing elasticity and break-even analysis
- Estimated tax set-aside (clearly labeled as an estimate)
- Industry KPI benchmarking
- Multi-user access with roles and approvals
- A web or phone version, and a one-click installer
- Capital-markets financing for larger companies (IPOs, bonds)
- Investor cap-table modeling

---

## Disclaimer

CashPilot provides decision support based on your data and stated assumptions. It is not
financial, legal, or tax advice. Consult a qualified professional before major decisions. All
sample businesses and transactions are simulated.

# CashPilot — Testing Evidence

This file is the testing evidence for the INFO SYS 201 capstone. CashPilot was tested in three
ways:

1. **Automated tests:** 482 `unittest` tests. They check every module, including known-answer
   finance formulas, hand-calculated P&L fixtures, every planted issue in the sample data, and
   every page of the windowed app.
2. **The three rubric scenarios, run in the windowed app** (`python app.py`, 2026-12-04):
   normal use, a different meaningful scenario, and problem cases. Each lists the steps, the
   expected result, the actual result, pass/fail, and the evidence.
3. **The same scenarios in the terminal version** (`python main.py`, 2026-12-03), recorded in
   section 6.

**Where the expected values come from:**

- **The answer key:** [`sample_data/expected_totals.json`](sample_data/expected_totals.json),
  written by the sample-data generator.
- **The planted issues:** [`sample_data/PLANTED_ISSUES.md`](sample_data/PLANTED_ISSUES.md),
  which lists each planted problem and the result CashPilot should give.
- **Hand calculations:** written out at the top of the fixture-based test files.

**Where the actual results come from:** the windowed app was driven by a script on 2026-12-04
(the same clicks and typing as the steps below), in a fresh folder with freshly loaded sample
businesses, and the text on screen was recorded. Screenshot file names are in the Evidence
column, and the screenshots go in a `screenshots/` folder.

> Tip for repeating these tests: load each sample business fresh (on the start screen, click
> it and choose **Start over** if it's already loaded), so earlier changes don't affect the
> numbers. Report file names use the day you make them.

---

## 1. Automated tests

**Command** (virtual environment on, from the project folder):

```
python -m unittest discover tests
```

**Expected:** every test passes, with no errors or failures.
**Actual (2026-12-08, after Step 21b):**

```
Ran 482 tests in 34.383s

OK
```

**Result: Pass.** Earlier, on 2026-12-04, the same command passed all 471 tests of that time
(`Ran 471 tests in 31.936s`, OK) on a **fresh `git clone` from GitHub**
(https://github.com/andrewslo94/cashpilot, at the Step 20a commit), after following the README
setup steps exactly: a new virtual environment, then `pip install -r requirements.txt`
(pandas 2.3.3, seaborn 0.13.2, tkinter 8.6). The 11 tests added since then cover the import
page's example file (Step 21a) and the typing examples (Step 21b).

| Test file | Tests | What it checks |
|---|---|---|
| `test_templates.py` | 11 | All 4 industry templates are complete and valid, and no keyword rule is hidden behind another |
| `test_sample_data.py` | 17 | The generator is reproducible, the committed sample files are current, and every planted issue is really in the data |
| `test_storage.py` | 17 | Saving and reading files, business folders, the audit log, and damaged-file messages |
| `test_profile.py` | 32 | Creating, validating, and editing business profiles, loans, and settings, and loading or resetting samples |
| `test_ui_helpers.py` | 17 | Terminal questions re-ask on bad answers (negative, blank, out of range), `q` cancels, and number/money formatting |
| `test_importer.py` | 48 | The malformed file's import report; file problems; duplicates; encodings; **bank column names** ("Posting Date", "Memo", Debit/Credit); columns matched by hand; credit-card files; loading samples; **the example file** comes from the sample data and imports cleanly |
| `test_categorizer.py` | 34 | Word-start keyword rules, custom rules first, grouping uncategorized transactions, **changing any category**, what a new rule would reach, and category totals that match the answer key |
| `test_statements.py` | 30 | The P&L against a **hand-calculated fixture**; every sample month against the answer key; budget vs actual thresholds; KPIs; a zero-revenue month |
| `test_forecast.py` | 20 | Burn, runway, cushion, and the 12-month projection against a hand-calculated example; Nimbus's 5.0-month runway |
| `test_risk.py` | 22 | Each of the 12 checks at its exact threshold, **every planted issue flagged with the right severity**, no critical flags for Riverbend, and flag reviews |
| `test_insights.py` | 38 | "3 things to know" ranking and good news; the home screen's traffic-light cards and next steps against hand-worked numbers and the answer key; the Monthly check-in's statuses |
| `test_glossary.py` | 6 | Every "What's this?" explanation is short and complete, and its default numbers match `config.json` |
| `test_finance_math.py` | 10 | **Textbook known answers:** $10,000 at 6% for 12 months = $860.66/month; a $100,000 30-year mortgage at 6% = $599.55; NPV vs the annuity formula; IRR = 2.9229%/month (41.30%/year) |
| `test_decisions.py` | 22 | Decision lab results, invalid inputs rejected with clear messages, Nimbus loan vs equity, and saving or reloading decisions |
| `test_scenarios.py` | 20 | Every stress test against a hand-calculated baseline; Brightpath losing Lumen; "unavailable" without customer names |
| `test_charts.py` | 5 | Each chart is a real PNG image, or "nothing to draw" when there's no data |
| `test_reports.py` | 13 | All 3 reports for all 3 samples have every required part, contain no outside links, escape names safely, and the committed sample reports are complete |
| `test_gui.py` | 120 | **The windowed app:** every page opens; buttons are clicked and the text on screen is checked (the rubric scenarios' numbers included); problems give friendly messages; unexpected errors are logged; the typing examples are shown and **typing them works**; and **nothing is cut off at the smallest window size** on 29 screens, including anything pushed past the edge of its box |

---

## 2. Scenario 1 — Normal use: Riverbend Coffee Co. (windowed app)

**What was tested:** an owner's normal monthly routine. Set up the business from the sample,
import and categorize transactions, check the P&L and budget, and produce an owner report.

**Steps:**

1. Run `python app.py`. Under **Try a sample business**, click **Riverbend Coffee Co.**
2. To show a first import, click **Switch business**. Under **Set up your business**, enter
   "My Coffee Test", choose **Coffee shop / cafe / restaurant**, and enter `110000`. Click
   **Create my business**. Then:
   - click **Import a bank file**, then **Choose a CSV file...**, and pick
     `sample_data/riverbend_coffee_transactions.csv`
   - click **Check the file**, then **Import 1,315 new transactions**
3. Click **Import a bank file** again, choose the same file, and click **Check the file**.
4. Click **Switch business**, then **Riverbend Coffee Co.** (**Open it as it is**). Click
   **Transactions** and pick the **VENMO PAYMENT** group. Choose **Owner Draws**, leave "Save a
   rule for future imports" ticked, and click **Sort 1 transaction**.
5. Click **How am I doing?** (it opens on Nov 2026) and look at the summary and the **Profit &
   loss** tab.
6. Click the **Budget vs actual** tab.
7. Click **Share a report**, then **Make this report** under Owner report, then **Open**.

| # | Check | Expected | Actual | Result | Evidence |
|---|---|---|---|---|---|
| 1 | Load the sample | 1,315 transactions; current cash $154,838 (answer key: $154,838.12); the planted November problems first | Home: "1,315 transactions from 2025-06-01 to 2026-11-30." 3 things to know: "1. Net margin below target in Nov 2026", "2. Spending spike: Repairs & Maintenance", "3. Gross margin below target in Nov 2026". Cards: "$154,838 in the bank: about 65.0 months at your current pace."; "6 things to look at: 5 warnings, 1 info." | Pass | `w1_01_home.png` |
| 2 | First import and categorizing | Columns matched by name; 1,315 rows; in $947,387.73 and out $902,549.61 (answer key); 1,309 categorized, 6 left | Guesses: date, description, amount, counterparty, account. "Rows read: 1,315", "Ready to import: 1,315", "Money in: $947,387.73", "Money out: $902,549.61", "Categorized by your rules: 1,309. Left to sort: 6." Then "Saved 1,315 transactions from riverbend_coffee_transactions.csv." and "6 didn't match any rule." | Pass | `w1_02_import_check.png` |
| 3 | Re-import doesn't double-count | 0 new rows, all 1,315 skipped as duplicates | "Ready to import: 0", "1,315 already saved, or repeated in this file", "Nothing new to import, so there's nothing to save." (no Import button) | Pass | `w1_03_reimport.png` |
| 4 | Sort uncategorized with a rule | 6 transactions in 4 groups (the 3 AMZN rows grouped together); the rule is saved | Tabs "To sort (6)" and "All transactions (1,315)"; groups "MOBILE CHECK DEPOSIT (1)", "CHECK (1)", "AMZN MKTP (3)", "VENMO PAYMENT (1)". After: "DONE Sorted 1 transaction into Owner Draws. Rule saved: future transactions with "VENMO PAYMENT" get this category too." Tab now "To sort (5)" | Pass | `w1_04_sort.png` |
| 5 | November 2026 P&L | Revenue $41,138.00, -29.9% vs Oct $58,644.01; gross margin 57.7%; net margin -16.6% | "Revenue: $41,138 (-29.9% vs Oct 2026)", "Net cash income: -$6,828 (net margin -16.6%)", "WARNING Gross margin 57.7% is below your 65% target." P&L tab: Gross margin 57.7% vs 65.9% (-8.2 pts); Net margin -16.6% vs 14.0% (-30.6 pts) | Pass | `w1_05_pl.png` |
| 6 | Budget vs actual | Repairs & Maintenance over budget; Card Sales -28.0% and Delivery App Sales -26.9% under target | "WARNING 1 category over budget and revenue below its budget." Repairs & Maintenance: $250 budget, $3,480 actual, +$3,230 (+1292.0%), Over budget. Card Sales: -$13,422 (-28.0%), Under target. Delivery App Sales: -$672 (-26.9%), Under target | Pass | `w1_06_budget_vs_actual.png` |
| 7 | Owner report | An HTML file in the business's reports folder with the sample banner, charts, assumptions, and disclaimer | "Saved the owner report." with an Open button: `businesses/riverbend_coffee/reports/2026-12-04_owner.html`. The file has the SIMULATED SAMPLE DATA banner, 4 charts, the assumptions, and the disclaimer | Pass | `w1_07_owner_report.png` |

**Also checked by automated tests:** `test_statements.TestSampleBusinesses` (every month's P&L
matches the answer key), `test_risk.TestSampleBusinesses.test_riverbend` (all five Riverbend
planted issues flagged), `test_gui.TestImportPage`, `TestTransactionsPage`,
`TestPerformancePage`, and `test_reports.TestSampleReports`.

---

## 3. Scenario 2 — A different meaningful scenario: Nimbus Labs and Brightpath Agency (windowed app)

**What was tested:** businesses in very different situations. A startup burning cash compares
ways to raise money and reports to investors. A profitable agency that depends on one client
sees the risk and stress-tests losing that client.

**Steps (Nimbus Labs):**

1. On the start screen, click **Nimbus Labs**. Click **What needs my attention?**, then
   **Will I run out of cash?**
2. Click **Can I afford it?**, then the **Advanced: raise money** tab. Enter:
   - amount `250000`
   - bank loan: rate `9`, term `60`
   - untick the line of credit
   - pre-money valuation `2000000`
   - Click **Compare**, then **Save this comparison**.
3. Click **Share a report**, then **Make this report** under Investor / board report.

**Steps (Brightpath Agency):**

4. Click **Switch business**, then **Brightpath Agency**. Click **What needs my attention?**
5. Click **What if...?**, then **Largest customer leaves**.
6. Click **Share a report**, then **Make this report** under Lender report.

| # | Check | Expected | Actual | Result | Evidence |
|---|---|---|---|---|---|
| 1 | Nimbus low runway flagged | Runway 5.0 months: a warning (under 6, not under 3) | "Open flags: 6 warnings, 4 info." First flag: "Low runway: about 5.0 months of cash left"; also "Cash falls below your safety cushion in Feb 2027" | Pass | `w2_01_nimbus_attention.png` |
| 2 | Nimbus cash forecast | Burn $62,325.77/month; below the $180,651.48 cushion in Feb 2027; cash runs out in May 2027 | "WARNING $314,201 in the bank: about 5.0 months at your current pace." "It falls below your safety cushion of $180,651 in Feb 2027. At this pace, it runs out in May 2027." Numbers: burn rate $62,326; runway "5.0 months (under your 6-month warning level)" | Pass | `w2_02_nimbus_cash.png` |
| 3 | $250,000 loan vs equity at a $2M pre-money valuation | The loan fails debt coverage (Nimbus loses money every month); equity sells 11.1% | Bank loan: monthly cost $5,190, total interest $61,375, DSCR -12.01, runway 8.4 mo, Affordable **No**: "Does not meet your criteria because: DSCR would be -12.01 (your minimum is 1.25)." Equity: you keep 88.9%, runway 9.1 mo, "post-money valuation $2,250,000" | Pass | `w2_03_nimbus_raise_money.png` |
| 4 | Investor report | An HTML investor/board report including the saved funding comparison | Saved `2026-12-04_investor.html`; it shows runway 5.0 months, +12.6% revenue growth, and "11.1%" under Use of funds | Pass | `w2_04_nimbus_investor_report.png` |
| 5 | Brightpath customer concentration | Lumen Health Partners at 44.8% of revenue: critical (over 40%) | "Open flags: 1 critical." "CRITICAL One customer is 44.8% of revenue: Lumen Health Partners" | Pass | `w2_05_brightpath_attention.png` |
| 6 | Stress test: largest customer leaves | Net cash flow about -$19,300 a month; runway about 9 months (PLANTED_ISSUES.md) | Net cash flow +$7,723 → **-$19,277** a month; runway no limit → **8.9 mo**; below the cushion **Mar 2027**; cash runs out **Aug 2027**; marked **CRITICAL** | Pass | `w2_06_brightpath_what_if.png` |
| 7 | Lender report | An HTML lender report with debt coverage and stress tests | Saved `2026-12-04_lender.html`; it shows "No debt" for DSCR and the stress tests, including Lumen leaving | Pass | `w2_07_brightpath_lender_report.png` |

**Also checked by automated tests:** `test_forecast.test_nimbus_runs_low`,
`test_decisions.test_nimbus_loan_vs_equity`, `test_risk.test_brightpath`,
`test_scenarios.test_brightpath_loses_lumen`,
`test_gui.TestAffordPage.test_ways_to_raise_money_scenario_2`,
`test_gui.TestWhatIfPage.test_largest_customer_leaves`, and `test_reports` (the investor and
lender reports).

---

## 4. Scenario 3 — Problem cases (windowed app)

**What was tested:** the mistakes and missing data an owner is likely to run into. The app should
explain each problem and keep running, never crash.

**Setup for cases 2–5:** on the start screen, set up "Problem Test" with **General small
business** and `1000`.

| # | Problem case | Steps | Expected | Actual | Result | Evidence |
|---|---|---|---|---|---|---|
| 1 | Bad answers in the setup | Leave the name blank, enter `-5` as the balance, click **Create my business** | Every problem listed at once; nothing created | "Please check your answers: Business name can't be blank. Today's bank balance can't be below $0." No business folder was made | Pass | `w3_01_setup_problems.png` |
| 2 | A file that isn't a CSV | **Import a bank file** and choose any `.txt` file (here `notes.txt`) | A clear message; nothing imported | "That file couldn't be imported: notes.txt is not a .csv file. In Excel or Numbers, export or save your bank data as CSV first." | Pass | `w3_02_not_a_csv.png` |
| 3 | Column names CashPilot doesn't know | Import a CSV with the columns `When,What,How much` (e.g. the line `2026-10-03,COFFEE SUPPLIES,-42.50`); click **Check the file**, then match the columns by hand | It asks for the missing columns, then imports once they're matched | Each guess was "(not in this file)". "Please check the columns: Choose the column that holds the date. Choose the column that holds the description. Choose an Amount column, or Money in and Money out columns." After choosing When, What, How much: "Ready to import: 1" | Pass | `w3_03_match_columns.png` |
| 4 | Malformed file | Import `sample_data/malformed_transactions.csv` and click **Check the file** | 11 rows read, 5 imported, 6 skipped (one each: missing amount, "abc", invalid date, blank description, zero amount, duplicate); in $2,503.40, out $14,160.25 | "Rows read: 11", "Ready to import: 5", "Skipped: 6" (one row each with invalid date, blank description, missing amount, amount is not a number, zero amount; "1 already saved, or repeated in this file"); money in $2,503.40, out $14,160.25. Rows 3–7 listed, e.g. `Row 4: amount is not a number. In the file: date "2026-11-04", description "GUSTO PAYROLL", amount "abc".` and `Row 5: invalid date. In the file: date "2026-13-45", ...` | Pass | `w3_04_malformed_import.png` |
| 5 | Zero-revenue month | Import `tests/fixtures/zero_revenue_month.csv` (October: rent and software, plus $5,000 the owner put in, no sales); open **How am I doing?** for Oct 2026 | Margins show N/A; no divide-by-zero crash | "Revenue: $0", "Net cash income: -$1,660 (net margin N/A)", "Gross margin: N/A, because there was no revenue.", "Net margin: N/A, because there was no revenue." | Pass | `w3_05_zero_revenue.png` |
| 6 | Negative and blank numbers in the Decision lab | Riverbend → **Can I afford it?** → Quick check: cost `-5`, then a blank cost | Each is rejected with a clear message | `-5`: "That couldn't be calculated: Upfront cost must be $0 or more." Blank: "Please check your answers: Cost: please enter a number." | Pass | `w3_06_decision_bad_numbers.png` |
| 7 | "Largest customer leaves" with no customer names | Nimbus Labs (its Stripe deposits have no customer name) → **What if...?** → **Largest customer leaves** | An explanation that the scenario is unavailable | "That scenario can't run: This scenario isn't available: it needs customer names (the counterparty column) on your revenue. Deposits from card or online payment processors combine many customers..." | Pass | `w3_07_no_customer_names.png` |

**Other problem cases covered by automated tests:**

- **Damaged saved files:** a hand-damaged `profile.json`, `transactions.csv`, `rules.json`,
  `budget.json`, `flag_reviews.json`, `decisions.json`, or `scenarios.json` gives a friendly
  message (in the window, a "File problem" page or message).
- **Bad import files:** an empty file, a missing column, a column named twice, a non-text file,
  or column choices that don't make sense (a column used twice, both an amount and Debit/Credit).
- **Bad values anywhere:** invalid budgets, settings out of range (or a warning level below its
  critical level), loans that don't add up, notes that are too long, keywords that are too
  short.
- **Rules that reach too far:** a keyword that would also sort other transactions is shown
  before it's saved, and the owner chooses.
- **Not enough data:** with no complete month of data, every page explains what it needs.
- **Unexpected errors:** an error after any click shows a short apology and saves the details
  to `businesses/error_log.txt`, without closing the app.
- **Small windows:** nothing is cut off at the smallest window size (940 × 600) on 29 screens.
- **Damaged sample files:** a damaged sample file leaves nothing half-loaded.
- **Unusual names:** a business name with `<`, `>`, `&`, or `'` shows safely in a report.

**Result: no crash or error message dump in any case.** No unexpected error happened in these
runs (`businesses/error_log.txt` was never created).

---

## 5. Summary

| Scenario | Checks | Passed |
|---|---|---|
| Automated tests | 482 | 482 |
| 1. Normal use (Riverbend), windowed app | 7 | 7 |
| 2. Different scenario (Nimbus, Brightpath), windowed app | 7 | 7 |
| 3. Problem cases, windowed app | 7 | 7 |
| The same scenarios in the terminal version (section 6) | 20 | 20 |

---

## 6. The terminal version (2026-12-03)

The terminal version (`python main.py`) has every feature too. It was tested with the same
three scenarios on 2026-12-03, in a fresh copy with freshly loaded sample businesses. The
results below are quoted from that run's recorded output, and they match the windowed app's
numbers above.

### Scenario 1 (terminal): Riverbend Coffee Co.

Steps: business menu **3** → **1**; business menu **2** to create "My Coffee Test" (Coffee shop,
$110,000 as of 2025-05-31) and **2** to import `sample_data/riverbend_coffee_transactions.csv`;
in Riverbend, import the same file again; **3** to sort VENMO PAYMENT into Owner Draws with a
rule; **4** → **1** and **2**; **9** → **1**.

| # | Check | Actual (terminal) | Result |
|---|---|---|---|
| 1 | Load the sample | "Loaded. Its profile, budget, and 1,315 transactions are ready." Header: `Current cash: $154,838`, `1,315, from 2025-06-01 to 2026-11-30 (6 uncategorized)`, `Status: [WARNING] 5 warnings, 1 info` | Pass |
| 2 | First import and categorizing | Rows read 1,315; ready 1,315; money in $947,387.73; money out $902,549.61; "Categorized: 1,309 by your rules, 6 left to review" | Pass |
| 3 | Re-import doesn't double-count | "Ready to import: 0", "1,315 duplicate", "Nothing new to import, so nothing was saved." | Pass |
| 4 | Review uncategorized | "6 transactions in 4 groups"; "Rule saved. 1 transaction now in Owner Draws." | Pass |
| 5 | November 2026 P&L | Revenue $41,138 vs $58,644 (-29.9%); gross margin 57.7% vs 65.9% (-8.2 pts); net cash income -$6,828; net margin -16.6% | Pass |
| 6 | Budget vs actual | "[WARNING] Over budget: Repairs & Maintenance" ($3,480 vs $250, +1292.0%); "[WARNING] Revenue under target: Card Sales, Delivery App Sales" (-28.0%, -26.9%) | Pass |
| 7 | Owner report | "Saved: businesses/riverbend_coffee/reports/2026-12-03_owner.html" with the banner, 4 charts, the assumptions, and the disclaimer | Pass |

### Scenario 2 (terminal): Nimbus Labs and Brightpath Agency

Steps: Nimbus: **6**, **5**, **7** → **2** (amount 250000; loan 9% for 60 months; no line of
credit; equity at 2000000; save), **9** → **3**. Brightpath: **6**, **8** → **4**, **9** → **2**.

| # | Check | Actual (terminal) | Result |
|---|---|---|---|
| 1 | Nimbus low runway flagged | `Status: [WARNING] 6 warnings, 4 info`; "1) [WARNING] Low runway: about 5.0 months of cash left" | Pass |
| 2 | Nimbus cash forecast | "Runway: 5.0 months [WARNING] (below your 6-month warning level)"; below the cushion in Feb 2027; "[CRITICAL] ... cash would run out (go below $0) in May 2027" | Pass |
| 3 | Loan vs equity | Bank loan $5,190/month, DSCR -12.01, Affordable No, runway 8.4 mo; equity keeps 88.9%, post-money $2,250,000, runway 9.1 mo | Pass |
| 4 | Investor report | `2026-12-03_investor.html` with runway 5.0 months, +12.6% revenue growth, and "11.1% of the company" | Pass |
| 5 | Brightpath concentration | `Status: [CRITICAL] 1 critical`; "1) [CRITICAL] One customer is 44.8% of revenue: Lumen Health Partners" | Pass |
| 6 | Largest customer leaves | Net cash flow +$7,723 → -$19,277; runway no limit → 8.9 mo; below the cushion Mar 2027; out of cash Aug 2027; [CRITICAL] | Pass |
| 7 | Lender report | `2026-12-03_lender.html` with "DSCR: No debt" and the stress-test table, including Lumen leaving | Pass |

### Scenario 3 (terminal): problem cases

Setup: business menu **2**, "Problem Test" (General small business, $1,000 as of 2026-09-30).

| # | Problem case | Actual (terminal) | Result |
|---|---|---|---|
| 1 | Invalid menu choice (`x`, `99`) | "'x' is not an option. Please type one of: 1, 2, 3, ... 12, 0"; the menu keeps working | Pass |
| 2 | File not found (`nope.csv`) | "That file couldn't be imported: File not found: .../nope.csv. Check the spelling and the folder." | Pass |
| 3 | Malformed file | Rows read 11; ready 5; skipped 6 by reason; rows 3–7 listed with their problem and original values; in $2,503.40; out $14,160.25; "Saved 5 transactions." | Pass |
| 4 | Zero-revenue month | "Revenue: $0", "Margins: gross N/A (no revenue); net N/A (no revenue)"; P&L margins N/A | Pass |
| 5 | Negative and blank numbers in the Decision lab | "Please enter a number of at least 0." then "Please enter a number, like 1250 or 12.5." | Pass |
| 6 | "Largest customer leaves" without customer names | "That scenario can't run: This scenario isn't available: it needs customer names (the counterparty column) on your revenue..." | Pass |

---

## 7. Screenshots to capture

Take these in the **windowed app**, and put them in a `screenshots/` folder with these names (the
Evidence column above). On a Mac, **Shift-Command-4**, then **Space**, then click the CashPilot
window captures just that window.

| File | Screen |
|---|---|
| `w1_01_home.png` | Riverbend's Home screen after loading the sample |
| `w1_02_import_check.png` | "Check before saving" for `riverbend_coffee_transactions.csv` in "My Coffee Test" |
| `w1_03_reimport.png` | Importing the same file again: 1,315 already saved, nothing new |
| `w1_04_sort.png` | Transactions → To sort, after sorting VENMO PAYMENT (the DONE line) |
| `w1_05_pl.png` | How am I doing? for Nov 2026: the summary and the Profit & loss tab |
| `w1_06_budget_vs_actual.png` | The Budget vs actual tab |
| `w1_07_owner_report.png` | The top of the owner report in a browser |
| `w2_01_nimbus_attention.png` | Nimbus: What needs my attention? |
| `w2_02_nimbus_cash.png` | Nimbus: Will I run out of cash? (the answer, the numbers, and the chart) |
| `w2_03_nimbus_raise_money.png` | Nimbus: Can I afford it? → Advanced: raise money results |
| `w2_04_nimbus_investor_report.png` | The top of the Nimbus investor report in a browser |
| `w2_05_brightpath_attention.png` | Brightpath: What needs my attention? (the critical Lumen flag) |
| `w2_06_brightpath_what_if.png` | Brightpath: What if...? → Largest customer leaves |
| `w2_07_brightpath_lender_report.png` | The Brightpath lender report's stress-test section |
| `w3_01_setup_problems.png` | The setup's "Please check your answers" message |
| `w3_02_not_a_csv.png` | "That file couldn't be imported" for a .txt file |
| `w3_03_match_columns.png` | Match your columns, with the columns chosen by hand |
| `w3_04_malformed_import.png` | The malformed file's "Check before saving" with the skipped rows |
| `w3_05_zero_revenue.png` | How am I doing? for Oct 2026 with margins N/A |
| `w3_06_decision_bad_numbers.png` | The "-5" or blank cost message in the Quick check |
| `w3_07_no_customer_names.png` | "That scenario can't run" for Nimbus |
| `tests_passing.png` | The terminal showing `Ran 482 tests ... OK` |

Optional, for the presentation: the Monthly check-in, a "What's this?" explanation, and the
start screen.

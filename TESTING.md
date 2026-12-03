# CashPilot — Testing Evidence

This file is the testing evidence for the INFO SYS 201 capstone. CashPilot was tested in two
ways:

1. **Automated tests:** 302 `unittest` tests that check every module, including known-answer
   finance formulas, hand-calculated P&L fixtures, and every planted issue in the sample data.
2. **The three rubric scenarios, run in the app:** normal use, a different meaningful
   scenario, and problem cases. Each lists the steps, the expected result, the actual result,
   pass/fail, and the evidence.

**Where the expected values come from:**

- **The answer key:** [`sample_data/expected_totals.json`](sample_data/expected_totals.json),
  written by the sample-data generator.
- **The planted issues:** [`sample_data/PLANTED_ISSUES.md`](sample_data/PLANTED_ISSUES.md),
  which lists each planted problem and the result CashPilot should give.
- **Hand calculations:** written out at the top of the fixture-based test files.

**Where the actual results come from:** the app was run on 2026-12-03 with the steps below, in a
fresh copy with freshly loaded sample businesses. Screenshot file names are listed in the
Evidence column, and the screenshots go in a `screenshots/` folder.

> Tip for repeating these tests: load or reset each sample business first (business menu **3**,
> then choose **Reset** if it's already loaded), so earlier changes don't affect the numbers.

---

## 1. Automated tests

**Command** (virtual environment on, from the project folder):

```
python -m unittest discover tests
```

**Expected:** every test passes, with no errors or failures.
**Actual (2026-12-03):**

```
Ran 302 tests in 8.238s

OK
```

**Result: Pass.** The same run also passed on a fresh `git clone` of the repository, after
following the README setup steps exactly (new virtual environment, then
`pip install -r requirements.txt`).

| Test file | Tests | What it checks |
|---|---|---|
| `test_templates.py` | 11 | All 4 industry templates are complete and valid, and no keyword rule is hidden behind another |
| `test_sample_data.py` | 17 | The generator is reproducible, the committed sample files are current, and every planted issue is really in the data |
| `test_storage.py` | 17 | Saving and reading files, business folders, the audit log, and damaged-file messages |
| `test_profile.py` | 32 | Creating, validating, and editing business profiles, loans, and settings, and loading or resetting samples |
| `test_ui_helpers.py` | 17 | Input questions re-ask on bad answers (negative, blank, out of range), `q` cancels, and number/money formatting |
| `test_importer.py` | 33 | The malformed file's import report, file problems (missing, wrong type, empty, missing column, binary), duplicates, encodings, and loading samples |
| `test_categorizer.py` | 23 | Word-start keyword rules, custom rules first, grouping uncategorized transactions, and category totals that match the answer key |
| `test_statements.py` | 30 | The P&L against a **hand-calculated fixture**; every sample month against the answer key; budget vs actual thresholds; KPIs; a zero-revenue month |
| `test_forecast.py` | 20 | Burn, runway, cushion, and the 12-month projection against a hand-calculated example; Nimbus's 5.0-month runway |
| `test_risk.py` | 22 | Each of the 12 checks at its exact threshold, **every planted issue flagged with the right severity**, no critical flags for Riverbend, and flag reviews |
| `test_insights.py` | 10 | "3 things to know" ranking, one item per subject, and good news |
| `test_finance_math.py` | 10 | **Textbook known answers:** $10,000 at 6% for 12 months = $860.66/month; a $100,000 30-year mortgage at 6% = $599.55; NPV vs the annuity formula; IRR = 2.9229%/month (41.30%/year) |
| `test_decisions.py` | 22 | Decision lab results, invalid inputs rejected with clear messages, Nimbus loan vs equity, and saving or reloading decisions |
| `test_scenarios.py` | 20 | Every stress test against a hand-calculated baseline; Brightpath losing Lumen; "unavailable" without customer names |
| `test_charts.py` | 5 | Each chart is a real PNG image, or "nothing to draw" when there's no data |
| `test_reports.py` | 13 | All 3 reports for all 3 samples have every required part, contain no outside links, escape names safely, and the committed sample reports are complete |

---

## 2. Scenario 1 — Normal use: Riverbend Coffee Co.

**What was tested:** an owner's normal monthly routine. Set up the business from the sample,
import and categorize transactions, check the P&L and budget, and produce an owner report.

**Steps:**

1. Run `python main.py`, then choose **3** (Load a sample business) and **1** (Riverbend
   Coffee Co.).
2. To show a first import: business menu **2**, create "My Coffee Test" with the Coffee shop
   template, $110,000 opening cash as of 2025-05-31, and the default answers. Then choose **2**
   (Import transactions) and enter `sample_data/riverbend_coffee_transactions.csv`.
3. In Riverbend, choose **2** and import the same file again.
4. Choose **3** (Review uncategorized), pick **VENMO PAYMENT**, then category **Owner Draws**,
   and save the rule.
5. Choose **4** (Budget & performance), then **1** (Monthly P&L) and **2** (Budget vs actual).
6. Choose **9** (Generate stakeholder report), then **1** (Owner report).

| # | Check | Expected | Actual | Result | Evidence |
|---|---|---|---|---|---|
| 1 | Load the sample | 1,315 transactions; current cash $154,838 (answer key: $154,838.12); 6 uncategorized | "Loaded. Its profile, budget, and 1,315 transactions are ready." Header: `Current cash: $154,838`, `1,315, from 2025-06-01 to 2026-11-30 (6 uncategorized)`, `Status: [WARNING] 5 warnings, 1 info` | Pass | `s1_01_loaded.png` |
| 2 | First import and categorizing | 1,315 rows; in $947,387.73 and out $902,549.61 (answer key); 1,309 categorized, 6 left | Rows read 1,315; ready 1,315; 2025-06-01 to 2026-11-30; money in $947,387.73; money out $902,549.61; "Categorized: 1,309 by your rules, 6 left to review" | Pass | `s1_02_import_summary.png` |
| 3 | Re-import doesn't double-count | 0 new rows, all 1,315 skipped as duplicates | "Ready to import: 0", "1,315 duplicate", "Nothing new to import, so nothing was saved." | Pass | `s1_03_reimport.png` |
| 4 | Review uncategorized | 6 transactions in 4 groups (3 AMZN rows grouped together); the rule is saved | "6 transactions in 4 groups"; "'VENMO PAYMENT' matches the transaction in this group." "Rule saved. 1 transaction now in Owner Draws." The header then shows 5 uncategorized | Pass | `s1_04_review.png` |
| 5 | November 2026 P&L | Revenue $41,138.00, -29.9% vs Oct $58,644.01; gross margin 57.7%; net margin -16.6% | Revenue $41,138 vs $58,644 (-29.9%); gross margin 57.7% vs 65.9% (-8.2 pts); net cash income -$6,828; net margin -16.6% | Pass | `s1_05_pl.png` |
| 6 | Budget vs actual | Repairs & Maintenance over budget; Card Sales -28.0% and Delivery App Sales -26.9% under target | "[WARNING] Over budget: Repairs & Maintenance" ($3,480 vs $250, +1292.0%); "[WARNING] Revenue under target: Card Sales, Delivery App Sales" (-28.0%, -26.9%) | Pass | `s1_06_budget_vs_actual.png` |
| 7 | Owner report | An HTML file in the business's reports folder with the sample banner, charts, assumptions, and disclaimer | "Saved: businesses/riverbend_coffee/reports/2026-12-03_owner.html". The file has the SIMULATED SAMPLE DATA banner, 4 charts, the assumptions, and the disclaimer | Pass | `s1_07_owner_report.png` |

**Also checked by automated tests:** `test_statements.TestSampleBusinesses` (every month's P&L
matches the answer key), `test_risk.TestSampleBusinesses.test_riverbend` (all five Riverbend
planted issues flagged), and `test_reports.TestSampleReports`.

---

## 3. Scenario 2 — A different meaningful scenario: Nimbus Labs and Brightpath Agency

**What was tested:** businesses in very different situations. A startup burning cash compares
ways to raise money and reports to investors. A profitable agency that depends on one client
sees the risk and stress-tests losing that client.

**Steps (Nimbus Labs):**

1. Business menu **3**, then **2** (Nimbus Labs).
2. Choose **6** (Risk & controls), then **5** (Cash forecast).
3. Choose **7** (Decision lab), then **2** (Compare ways to raise money). Enter:
   - amount `250000`
   - include a loan: **y**, rate `9`, term `60` months
   - line of credit: **n**
   - equity: **y**, pre-money valuation `2000000`
   - Save the comparison: **y**.
4. Choose **9**, then **3** (Investor / board report).

**Steps (Brightpath Agency):**

5. Choose **12** (Switch business), then **3** → **3** (Brightpath Agency).
6. Choose **6** (Risk & controls).
7. Choose **8** (What-if stress test), then **4** (Largest customer leaves).
8. Choose **9**, then **2** (Lender report).

| # | Check | Expected | Actual | Result | Evidence |
|---|---|---|---|---|---|
| 1 | Nimbus low runway flagged | Runway 5.0 months: a warning (under 6, not under 3) | Header `Status: [WARNING] 6 warnings, 4 info`; "1) [WARNING] Low runway: about 5.0 months of cash left"; "3) [WARNING] Cash falls below your safety cushion in Feb 2027" | Pass | `s2_01_nimbus_risk.png` |
| 2 | Nimbus cash forecast | Burn $62,325.77/month; below the $180,651.48 cushion in Feb 2027; cash runs out in May 2027 | "Runway: 5.0 months [WARNING] (below your 6-month warning level)"; "[WARNING] Projected cash falls below your cushion in Feb 2027"; "[CRITICAL] ... cash would run out (go below $0) in May 2027" | Pass | `s2_02_nimbus_forecast.png` |
| 3 | $250,000 loan vs equity at a $2M pre-money valuation | The loan fails debt coverage (Nimbus loses money every month); equity sells 11.1% | Bank loan: $5,190/month, DSCR -12.01, Affordable **No**, runway 8.4 mo. Summary: "Does not meet your criteria because: DSCR would be -12.01 (your minimum is 1.25)". Equity: ownership kept 88.9% (11.1% sold), post-money $2,250,000, runway 9.1 mo | Pass | `s2_03_nimbus_funding.png` |
| 4 | Investor report | An HTML investor/board report including the saved funding comparison | Saved `businesses/nimbus_labs/reports/2026-12-03_investor.html`; it shows runway 5.0 months, +12.6% revenue growth, and "11.1% of the company" under Use of funds | Pass | `s2_04_nimbus_investor_report.png` |
| 5 | Brightpath customer concentration | Lumen Health Partners at 44.8% of revenue: critical (over 40%) | Header `Status: [CRITICAL] 1 critical`; "1) [CRITICAL] One customer is 44.8% of revenue: Lumen Health Partners" | Pass | `s2_05_brightpath_risk.png` |
| 6 | Stress test: largest customer leaves | Net cash flow about -$19,300 a month; runway about 9 months (PLANTED_ISSUES.md) | Net cash flow +$7,723 → **-$19,277**; runway no limit → **8.9 mo**; below the cushion in **Mar 2027**; cash runs out **Aug 2027**; marked [CRITICAL] | Pass | `s2_06_brightpath_stress.png` |
| 7 | Lender report | An HTML lender report with debt coverage and stress tests | Saved `businesses/brightpath_agency/reports/2026-12-03_lender.html`; it shows "DSCR: No debt" and the stress-test table, including Lumen leaving | Pass | `s2_07_brightpath_lender_report.png` |

**Also checked by automated tests:** `test_forecast.test_nimbus_runs_low`,
`test_decisions.test_nimbus_loan_vs_equity`, `test_risk.test_brightpath`,
`test_scenarios.test_brightpath_loses_lumen`, and `test_reports` (the investor and lender
reports).

---

## 4. Scenario 3 — Problem cases

**What was tested:** the mistakes and missing data an owner is likely to run into. The app should
explain each problem and keep running, never crash.

**Setup:** business menu **2**, create "Problem Test" with the General small business template,
$1,000 opening cash as of 2026-09-30, and the default answers.

| # | Problem case | Steps | Expected | Actual | Result | Evidence |
|---|---|---|---|---|---|---|
| 1 | Invalid menu choice | On the main menu, type `x`, then `99` | The choice is re-asked with the valid options | "'x' is not an option. Please type one of: 1, 2, 3, ... 12, 0" (the same for '99'); the menu keeps working | Pass | `s3_01_invalid_choice.png` |
| 2 | File not found | **2**, then `nope.csv` | A clear message and back to the menu | "That file couldn't be imported: File not found: .../nope.csv. Check the spelling and the folder." | Pass | `s3_02_file_not_found.png` |
| 3 | Malformed file | **2**, then `sample_data/malformed_transactions.csv`; **y** to show rows; **y** to save | 11 rows read, 5 imported, 6 skipped (one each: missing amount, "abc", invalid date, blank description, zero amount, duplicate); in $2,503.40, out $14,160.25 | Rows read 11; ready 5; skipped 6, counted by reason; rows 3-7 are listed with their problem and original values, e.g. `Row 4: amount is not a number. In the file: date "2026-11-04", description "GUSTO PAYROLL", amount "abc"` and `Row 5: invalid date. In the file: date "2026-13-45"...`; in $2,503.40; out $14,160.25; "Saved 5 transactions." | Pass | `s3_03_malformed_import.png` |
| 4 | Zero-revenue month | **2**, then `tests/fixtures/zero_revenue_month.csv` (October: rent and software costs, plus $5,000 the owner put in, no sales); then **4** and **1** | Margins show N/A; no divide-by-zero crash | Summary: "Revenue: $0", "Margins: gross N/A (no revenue); net N/A (no revenue)". P&L: Gross margin N/A, Net margin N/A | Pass | `s3_04_zero_revenue.png` |
| 5 | Negative and blank numbers in the Decision lab | **7** → **1** → **1** (Investment); at "Upfront cost" type `-5`, then press Enter on a blank | Each is rejected and re-asked | "Please enter a number of at least 0." then "Please enter a number, like 1250 or 12.5."; a valid number is then accepted and the comparison runs | Pass | `s3_05_decision_lab_bad_numbers.png` |
| 6 | "Largest customer leaves" with no customer names | Open **Nimbus Labs** (its Stripe deposits have no counterparty), then **8** → **4** | An explanation that the scenario is unavailable | "That scenario can't run: This scenario isn't available: it needs customer names (the counterparty column) on your revenue..." | Pass | `s3_06_no_counterparty.png` |

**Other problem cases covered by automated tests:**

- **Damaged saved files:** a hand-damaged `transactions.csv`, `rules.json`, `budget.json`,
  `flag_reviews.json`, `decisions.json`, or `scenarios.json` gives a friendly message.
- **Bad import files:** a wrong file type, an empty file, a missing column, a column named
  twice, or a non-text file.
- **Cancelling and invalid values:** typing `q` cancels any question, and invalid profile values
  are rejected.
- **Not enough data:** with no complete month of data, the forecast, risk checks, Decision lab,
  stress test, and reports each explain what they need.
- **Damaged sample files:** a damaged sample file leaves nothing half-loaded.
- **Unusual names:** a business name with `<`, `>`, `&`, or `'` shows safely in a report.

**Result: no crash or error dump in any case.** An unexpected error would show a short apology
and save the details to `businesses/error_log.txt`. That never happened in these tests.

---

## 5. Summary

| Scenario | Checks | Passed |
|---|---|---|
| Automated tests | 302 | 302 |
| 1. Normal use (Riverbend) | 7 | 7 |
| 2. Different scenario (Nimbus, Brightpath) | 7 | 7 |
| 3. Problem cases | 6 | 6 |

---

## 6. Screenshots to capture

Put them in a `screenshots/` folder with these names (the Evidence column above):

| File | Screen |
|---|---|
| `s1_01_loaded.png` | Riverbend main menu header after loading the sample |
| `s1_02_import_summary.png` | The import summary for `riverbend_coffee_transactions.csv` in "My Coffee Test" |
| `s1_03_reimport.png` | Re-importing the same file: 1,315 duplicates, nothing new |
| `s1_04_review.png` | The Review uncategorized group list and the "Rule saved" message |
| `s1_05_pl.png` | The November 2026 P&L |
| `s1_06_budget_vs_actual.png` | Budget vs actual with the warning lines |
| `s1_07_owner_report.png` | The top of the owner report in a browser |
| `s2_01_nimbus_risk.png` | Nimbus Risk & controls list |
| `s2_02_nimbus_forecast.png` | Nimbus Cash forecast & runway summary |
| `s2_03_nimbus_funding.png` | The loan vs equity table and summaries |
| `s2_04_nimbus_investor_report.png` | The top of the Nimbus investor report in a browser |
| `s2_05_brightpath_risk.png` | Brightpath Risk & controls (the critical Lumen flag) |
| `s2_06_brightpath_stress.png` | The "Largest customer leaves" result |
| `s2_07_brightpath_lender_report.png` | The Brightpath lender report's stress-test section |
| `s3_01_invalid_choice.png` | "'x' is not an option" |
| `s3_02_file_not_found.png` | The file-not-found message |
| `s3_03_malformed_import.png` | The malformed file's import summary and listed rows |
| `s3_04_zero_revenue.png` | The October summary with margins N/A |
| `s3_05_decision_lab_bad_numbers.png` | The "-5" and blank rejections |
| `s3_06_no_counterparty.png` | "That scenario can't run" for Nimbus |
| `tests_passing.png` | The terminal showing `Ran 302 tests ... OK` |

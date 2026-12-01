# CashPilot Development Log

This log records how I built CashPilot with a coding agent (Claude Code in VS Code).
It is the source for my AI Use Memo.

Each entry lists: the date, the step, what I asked the coding agent to do, what was built,
what I checked/tested/changed myself, problems and how they were fixed, and decisions made
and why.

---

## 2026-12-01 - Planning: spec review

**What I asked the coding agent to do:** Read CLAUDE.md (my full project spec) before writing
any code, summarize the product, user, features, constraints, and working rules, and list
questions or concerns about the spec.

**What was built:** Nothing. Planning only.

**What I checked, tested, or changed myself:**
- Checked that the agent's summary matched what I intended.
- Answered its questions: the deadline (within 2 weeks), my team setup (I write all the code
  with the agent; my partner builds the presentation), how to count files per step, permission
  to install pandas and seaborn, and that I run all git commands myself.

**Problems found:** The agent found gaps in the spec that would have caused bugs or failing
tests later:
- Investor money (Nimbus Labs' seed round) had no correct category. Counting it as revenue would
  make one month look hugely profitable; counting it as a transfer would make the cash disappear.
- The spec didn't say how "current cash" is calculated.
- The forecast could count loan payments twice (once in expense averages, once from the loan list).
- Several risk checks only look at the latest month, so planted issues placed in earlier months
  would never be flagged.
- The "interest rates +2 points" stress test had nothing to act on, because loans weren't marked
  fixed or variable.
- Emoji symbols can show as boxes in some Windows terminals.

**Decisions made and why:** I asked the agent to choose the best fix for each gap while following
the rubric. The fixes are recorded in CLAUDE.md section 15.1. The main ones:
- Add a `financing` category type: it counts toward cash but not toward profit.
- Current cash = opening balance + transactions after the opening-balance date.
- Forecast debt payments come from the loan list, not from expense averages.
- Planted sample issues go in the months the checks actually look at.
- Loans can be marked variable-rate.
- The terminal uses plain-text markers like [OK] and [WARNING].

---

## 2026-12-01 - Step 1: Setup

**What I asked the coding agent to do:** Set up the project: virtual environment, pinned
requirements, .gitignore, folder structure, config.json with default thresholds, this DEVLOG,
and a skeleton main.py with the welcome screen and menus. Unbuilt features must be clearly
labeled, with no fake output.

**What was built:**
- `.venv/` virtual environment with pandas 2.3.3 and seaborn 0.13.2 installed.
- `requirements.txt` with pinned versions.
- `.gitignore` that excludes the venv, Python cache files, system files, and `businesses/`
  (user data created when the app runs).
- `config.json` with every default threshold from spec section 9.
- `main.py` with the welcome screen (purpose, intended user, disclaimer), the business menu,
  and the main menu. Every unbuilt item says "(not built yet)" and names the step that will
  build it. Invalid menu choices re-prompt instead of crashing, and Ctrl+C exits cleanly.
- Empty folders: `cashpilot/`, `templates/`, `sample_data/sample_profiles/`, `sample_reports/`,
  `scripts/`, `tests/fixtures/`.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The newest pandas (3.x) requires Python 3.11+, but our spec promises
Python 3.10+. We pinned pandas 2.3.3 instead, which supports Python 3.10 through 3.13.

**Decisions made and why:**
- The menus list every planned feature and label unbuilt ones, so I can see the whole plan
  without any fake buttons.
- `businesses/` is git-ignored because it holds data created at runtime. Sample businesses are
  rebuilt from `sample_data/` whenever they're loaded, so nothing is lost.
- I run all git commands myself; the agent only suggests the commit command.

---

## 2026-12-01 - Step 2a: Industry templates

**What I asked the coding agent to do:** Build the four industry templates (coffee shop, SaaS
startup, service agency, general small business). Each one has categories, keyword rules,
default targets, and industry KPIs.

**What was built:**
- `templates/coffee_shop.json`, `saas_startup.json`, `service_agency.json`,
  `general_small_business.json`. Each has 20-23 categories that cover every category type, so
  any transaction has somewhere to go. Each has 77-96 keyword rules in priority order (first
  match wins), default margin targets, and 3-4 industry KPIs with plain-English descriptions.
- `tests/test_templates.py`: 11 automated checks. They cover required fields, valid category
  types, rules that point to real categories, no repeated keywords, valid KPIs, and no rule
  "hidden" behind an earlier rule that would always match first.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- Plain substring matching would put "FIRST NATIONAL BANK" under Taxes (it contains "IRS") and
  "PARENT CO" under Rent (it contains "RENT"). We decided keywords must match at the start of a
  word.
- Rule order matters. For example, "MAINTENANCE FEE" (a bank fee) must come before
  "MAINTENANCE" (repairs). The new test catches this mistake automatically. We confirmed it
  fails on a deliberately wrong order.

**Decisions made and why:**
- Rules are a flat list of keyword-to-category pairs, the same format as each business's custom
  `rules.json`, so there's only one rule format to understand.
- Investment and transfer rules come first in every template, so "LOAN PROCEEDS" or
  "SEED ROUND" isn't mistaken for a loan payment or a sale.
- Default targets (for example, 65% gross margin for a coffee shop) are rough starting points
  that the owner edits in Settings. They're not presented as official industry benchmarks.
- KPIs are described by "kind" (for example, "ingredient cost as % of revenue"), so one
  calculation in Step 6 can serve many templates.

---

## 2026-12-01 - Step 2b: Sample data generator

**What I asked the coding agent to do:** Build the sample data generator, PLANTED_ISSUES.md, and
ready-made profiles and budgets for the three sample businesses.

**What was built:**
- `scripts/generate_sample_data.py` uses fixed random seeds, so running it again gives identical
  files. It writes:
  - three transaction CSVs: Riverbend Coffee (1,315 rows, 18 months), Nimbus Labs (601 rows,
    12 months), and Brightpath Agency (357 rows, 12 months)
  - `malformed_transactions.csv`
  - a `profile.json` and `budget.json` for each sample business
  - `expected_totals.json`, an answer key with monthly totals for every business
- `sample_data/PLANTED_ISSUES.md`: every planted issue, where it is in the data, the expected
  flag, and what should NOT be flagged.
- `tests/test_sample_data.py`: 17 new tests (28 in total). They cover reproducibility, clean CSV
  files, every row landing in its intended category, and every planted issue being present.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The first run missed some targets, so the agent measured the data and
adjusted it. The test file now checks all of these automatically:
- Nimbus runway came out at 6.2 months instead of about 5. Fixed by lowering its opening cash.
- The duplicate Sysco payment pushed October's margin below target too, which blurred the
  "one low-margin month" story. Fixed by making the duplicate a second payment of a regular
  delivery invoice, so only one payment is extra.
- Brightpath's largest contractor was 42% of its direct costs, which would trigger an unplanned
  vendor-concentration flag. Fixed by rebalancing two freelancers' monthly amounts.
- A test helper crashed for a business with no named customers (Nimbus). Fixed to return
  "none" instead.
- Git on Windows can change line endings when it checks out files. That would make the
  "committed files are up to date" test fail on a Windows computer, like the professor's, even
  though the data is identical. The test now ignores line-ending differences.

**Decisions made and why:**
- Planted issues come from a realistic story instead of random noise. For example, Riverbend's
  espresso machine breaks in November, which causes the low-margin month, the repair spike, and
  the revenue drop together. This makes the demo easier to explain.
- The generator records the category it intended for every row. That gives an answer key that
  doesn't depend on CashPilot's own code, so later steps can be checked against it.
- Card-processor deposits (Square, Stripe) have no customer name, because they combine many
  customers. Otherwise "Square" would look like one giant customer and trigger a false
  concentration alarm.
- PLANTED_ISSUES.md also lists what should NOT be flagged, so we can catch false alarms
  (especially on the healthy Riverbend sample).

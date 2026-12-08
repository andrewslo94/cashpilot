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

---

## 2026-12-01 - Step 3a: Storage and business profiles (logic layer)

**What I asked the coding agent to do:** Start Step 3 (Feature 1: profiles, storage, audit log,
input helpers). It needed about 8 files, so the agent split it into 3a (logic) and 3b (menus) to
follow the 4-5-files-per-step rule.

**What was built:**
- `cashpilot/__init__.py` makes `cashpilot/` a package and explains the rule that the package
  has no menus.
- `cashpilot/storage.py` handles where files live, safe JSON reading and saving, folder names
  ("slugs"), listing and safely deleting business folders, and the audit log (`audit_log.csv`).
- `cashpilot/profile.py` handles:
  - industry templates
  - building and checking profiles; every value is validated and all problems are listed at
    once in plain English
  - creating a business and loading or resetting sample businesses
  - combining config.json defaults with each business's own settings
  - editing values and loans, with every change written to the audit log
- `tests/test_storage.py` (14 tests) and `tests/test_profile.py` (30 tests), for 72 tests in
  total. All tests use temporary folders and never touch the real `businesses/` folder.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** All tests passed on the first run. The agent confirmed the tests
didn't create a real `businesses/` folder, then tried the code by hand (load a sample, change a
target, try invalid values). The invalid values were rejected with clear reasons.

**Decisions made and why:**
- Profiles are plain dictionaries saved as JSON, not classes, so they're easy to read, save, and
  explain.
- Validation returns all problems at once, so the user can fix everything in one go instead of
  one error at a time.
- Each loan's monthly payment must be more than its monthly interest. Otherwise the loan would
  never be paid off, which is almost certainly a typo.
- Resetting a sample business deletes only that sample's folder, and never a real business that
  happens to have the same name. It's also refused for any folder outside `businesses/`.
- Renaming a business keeps its folder name, so nothing that points to the folder breaks.

---

## 2026-12-01 - Step 3b: Input helpers and working menus

**What I asked the coding agent to do:** Finish Step 3: the reusable input helpers, and connect
the menus so I can create, open, and switch businesses, load the samples, edit settings, and see
the activity history.

**What was built:**
- `cashpilot/ui_helpers.py` contains:
  - question helpers (`ask_text`, `ask_float`, `ask_int`, `ask_choice`, `ask_yes_no`,
    `ask_date`, `ask_menu_key`) that check the answer and ask again until it's valid. They accept
    "$1,250" and "12%", show suggested values in [brackets], and let the user type `q` to cancel.
  - formatting (`$12,346`, `12.3%`) and screen layout helpers.
- `main.py` now has working screens for:
  - Open a business, Create a new business (a guided form with a summary to check before
    saving), and Load a sample (or reopen or reset it)
  - Activity history (newest first)
  - Settings: business profile values, all 21 alert thresholds (with "go back to the standard
    value"), and loans (add or remove)
  - Switch business
  Features from later steps are still clearly labeled "(not built yet)".
- Safety net: every screen runs through `run_safely()`. Cancelling, invalid values, and damaged
  files show friendly messages. Unexpected errors show a short apology, and the technical
  details go to `businesses/error_log.txt`. No error dumps are shown to the user.
- `cashpilot/profile.py` got small additions: a name check, so the create screen rejects a
  duplicate name right away, and a check that saved settings don't conflict with each other.
- `tests/test_ui_helpers.py` (17 tests) and 2 new profile tests: 91 tests in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent ran five scripted sessions in a scratch copy of the app:
loading a sample and editing settings, creating a business with bad inputs, resetting a sample,
a damaged profile file with input ending mid-question, and a forced unexpected error. There were
no crashes or error dumps. It fixed three small things it noticed:
- "1 entries" now says "1 entry".
- The activity history showed raw numbers like "60.0" and "15000.0". It now shows "60" and
  "$15,000.00".
- A long "name already exists" message ran past the screen width. It now wraps.

**Decisions made and why:**
- Typing `q` cancels at any question. One consistent way out keeps the mental load low, which
  is the Brain Fry principle.
- Creating a business ends with a summary and "Create this business?", so nothing is saved
  until the owner checks it.
- Settings shows all thresholds with a `*` marking the owner's own values, so it's clear what
  was changed from the standard values.
- Resetting a sample business needs two confirmations, because it erases changes.

---

## 2026-12-02 - Step 4: Importing bank transactions

**What I asked the coding agent to do:** Build the transaction importer (Feature 2, part 1):
read a bank CSV, check every row, skip bad rows and duplicates, and show an import report. Also
make "Load a sample business" bring in the sample's transactions.

**What was built:**
- `cashpilot/importer.py` reads a CSV and checks it in two steps:
  - `check_file()` checks every row but saves nothing, so the owner sees a summary first: rows
    read, ready to import, date range, money in and out, and rows skipped by reason.
  - `save_import()` saves only after the owner says yes, then records it in the activity
    history.
  - Bad rows are skipped and listed with their row number and original values: missing or
    invalid date, blank description, and missing, non-numeric, or zero amount.
  - Exact duplicates (same date, description, and amount) are skipped and counted, whether
    they were already saved or repeated in the same file.
- `cashpilot/storage.py` can now load and save each business's `transactions.csv`, and gives a
  clear message if the file has been damaged.
- Loading a sample business now imports its transactions too: 1,315 for Riverbend, 601 for
  Nimbus, and 357 for Brightpath.
- `main.py`:
  - Main menu option 2 (Import transactions) works.
  - The header shows how many transactions are saved and their date range.
  - File problems show a friendly message.
- Tests: `tests/test_importer.py` (31 tests) and 3 new storage tests, for 125 tests in total.
  They check the malformed file against `PLANTED_ISSUES.md` (11 read, 5 imported, 6 skipped,
  in $2,503.40, out $14,160.25). They also check that each sample's opening cash plus all its
  transactions equals the generator's ending cash, so no row was lost or changed.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent ran scripted sessions in a scratch copy of the app:
- importing the malformed file, and importing it again
- a missing file, a folder, a `.txt` file, and a file missing a column
- typing `q`, and a dragged-in path with quotes and spaces
- a hand-damaged `transactions.csv`, and resetting a sample

There were no crashes or error dumps. It improved three things:
- "File not found" now shows the full location CashPilot looked in, not just the name typed.
- The damaged-file message now says which file to fix.
- An error message said "1 rows" and was reworded.

**Decisions made and why:**
- **Check first, save second.** The owner sees what will be imported and what was skipped
  before anything is saved. Skipped rows are shown only if they ask: summary first, details on
  request, following the Brain Fry principle.
- **Uncategorized for now.** Every imported transaction is marked "Uncategorized" until Step 5
  builds the categorizer, instead of the app showing categories that don't exist yet.
- **Amounts are never guessed.** "$1,234.56" and accounting-style "(45.00)" are accepted, but
  something unclear like "1.234,56" is rejected and reported.
- **Row numbers match a spreadsheet** (the header is row 1), so the owner can find the bad row
  in Excel or Numbers.
- **Loading a sample is all or nothing.** If a sample file is damaged, the half-loaded sample
  is removed and the message explains how to re-create it.
- **The import summary shows cents** so the owner can match it to their bank statement.
  Everywhere else money is shown in whole dollars.
- **This step changed 6 files instead of about 5.** The extra one is 3 small tests in
  `tests/test_storage.py`, so storage's new functions are tested in storage's own test file.

---

## 2026-12-02 - Step 5a: Categorizer (the rules engine)

**What I asked the coding agent to do:** Start Step 5, which sorts transactions into categories.
Step 5 needed more files than the per-step limit, so it was split like Step 3: 5a is the logic
and its tests, and 5b connects it to importing and builds the "Review uncategorized" screen.

**What was built:**
- `cashpilot/categorizer.py`:
  - **Keyword rules.** "SYSCO" means "Ingredients & Supplies". Keywords match at the start of
    a word, ignoring capitals, so "RENT" matches "RENTAL" but not "PARENT".
  - **Rule order.** The business's own rules (saved in `rules.json`) are checked first, newest
    first, then the template's. The first match wins.
  - **Grouping.** Uncategorized transactions with similar descriptions are grouped together
    (for example, three "AMZN MKTP US*..." payments), with the biggest dollar amounts first.
  - **Two ways to fix a group:** give it a category once, or save a rule so future imports
    are categorized automatically.
  - **Re-running the rules** on transactions that are still Uncategorized, such as the ones
    imported in Step 4.
- `cashpilot/storage.py`:
  - knows the `rules.json` file
  - has a new audit action, `category_assigned`, so every category change is recorded
- `tests/test_templates.py` now uses the app's own keyword-matching function instead of a copy.
- `tests/test_categorizer.py`: 23 new tests, for 148 in total.
  - The rules are run on all three sample files, and every category's total matches the
    generator's answer key. Only Riverbend's 6 planted rows are left Uncategorized.
  - Riverbend's 6 rows form 4 groups, and the three AMZN rows are in one group.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** All the new tests passed on the first run. The agent timed
categorizing Riverbend's 1,315 transactions at 0.06 seconds. It also renamed one helper that
looked like a class, to keep the code easy to explain.

**Decisions made and why:**
- **Newest rule first.** A rule the owner just made always takes effect, instead of being
  blocked by an older, broader rule.
- **Rules never overwrite a category that's already set.** They only fill in Uncategorized
  transactions, so a choice the owner made is never silently changed.
- **Grouping stops before reference numbers** like "*2K41L0" or "1047", which change every
  time, so repeat payments to the same vendor appear together and are reviewed once instead of
  one by one (Brain Fry principle).
- **Every category change is recorded** in the activity history, not only rule creation.
  Changing categories changes the P&L, so it's an internal-control issue.
- **A broad keyword can match more than intended.** For example, "CHECK" also matches "MOBILE
  CHECK DEPOSIT". So the review screen (5b) will show what a keyword matches before the rule is
  saved.

---

## 2026-12-02 - Step 5b: Categorizing on import + Review uncategorized screen

**What I asked the coding agent to do:** Finish Step 5. Imports and sample businesses should be
categorized automatically, and the owner should be able to sort whatever is left on the "Review
uncategorized" screen and save rules for the future.

**What was built:**
- **Importing** now runs the business's own rules and the template's rules before the owner
  saves. The summary says how many were categorized and how many are left to review.
- **Loading a sample** categorizes it the same way. Riverbend has 6 planted transactions left to
  review; Nimbus and Brightpath have none.
- **Opening a business** re-runs the rules on any transactions still marked Uncategorized, so
  data imported in Step 4 is categorized automatically. The header now shows "(N
  uncategorized)".
- **Review uncategorized (menu 3):**
  - Similar transactions are grouped, biggest amounts first.
  - The owner picks a group and a category. Each category's type is explained in plain words,
    such as "cost of goods sold".
  - Then they choose whether to save a rule. The suggested keyword is the group's name, such as
    "AMZN MKTP".
  - Every change appears in the activity history ("Rule created" or "Categorized").
- 2 new importer tests (one shows a saved rule being used on the next import), for 150 in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent ran scripted sessions in a scratch copy:
- saving a rule for the 3 AMZN payments
- trying the keyword "CHECK" (the screen warned that it would also catch "MOBILE CHECK DEPOSIT")
- trying "PAYMENT" (the screen warned that it matches 6 loan payments that already have a
  category)
- categorizing without a rule, and importing a new file after saving a rule
- opening a business whose transactions were all Uncategorized, an empty review screen, and a
  hand-damaged `rules.json`

There were no crashes. It fixed two things it noticed:
- After declining a broad keyword, the only way out was to cancel the whole group. Now the owner
  can try another keyword or skip the rule.
- A message said "1 transaction ... sort them". It was reworded.

**Decisions made and why:**
- **Categorize before saving.** The import summary shows how much was categorized, so the owner
  knows right away whether there's anything to review.
- **No questions when the rule is safe.** When the keyword matches exactly this group, the rule
  is saved without an extra question. The owner is asked only when a rule would reach beyond the
  group, which is when it could cause a mistake (Brain Fry: fewer, more meaningful decisions).
- **Plain-English type labels.** The owner doesn't need to know what "COGS" means to pick the
  right category.
- **Re-running rules on open,** so no one has to remember a "re-categorize" step.

---

## 2026-12-02 - Step 6a: Statements logic (P&L, budgets, targets, trend, KPIs)

**What I asked the coding agent to do:** Start Step 6, Budget & Performance (Feature 3). It
needed more files than the per-step limit, so it was split like Steps 3 and 5: 6a is the
calculations and their tests, and 6b builds the screens.

**What was built:**
- `cashpilot/statements.py`:
  - **Monthly P&L** (cash basis): revenue, COGS, gross profit and margin, operating expenses by
    category, operating income, debt service, net cash income and margin. Memo lines show
    equipment purchases, owner draws, loan or investment money received, and uncategorized
    money in and out.
  - **Budget vs actual** for each category: variance in $ and %, and a status of On track /
    Over budget / Under target / No budget.
  - **Budget suggestions** from the last 3 months' averages, and adjusting them by a percentage.
    Budgets are saved to and loaded from `budget.json`, and saving is recorded in the activity
    history.
  - **Targets check**, **trend** (revenue, expenses, net cash income by month), the template's
    **industry KPIs**, and the **top customer's share** of revenue.
  - **Current cash**, and the rule for the **latest complete month**.
- `tests/fixtures/small_cafe/transactions.csv`: a tiny made-up business with 3 months of data.
  Every expected number was worked out by hand and is written out at the top of
  `tests/test_statements.py`. It includes a refund, an equipment purchase, an owner draw, a loan
  received, a transfer, and uncategorized items.
- `tests/test_statements.py`: 29 new tests, for 179 in total.
  - Every month of all three sample businesses matches the generator's answer key.
  - Every planted number in `PLANTED_ISSUES.md` is checked, such as Riverbend's November gross
    margin of 57.7%, Nimbus's Cloud Hosting at 35.8% over budget, and Lumen at 44.8% of
    Brightpath's revenue.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** All 29 new tests passed on the first run. The answer key showed
that Riverbend's planted November net margin (−16.6%) only works out if uncategorized
transactions are left out of the P&L, which settled how they are handled.

**Decisions made and why:**
- **Uncategorized transactions stay out of the P&L until they're sorted,** but they're shown
  as a memo line. CashPilot doesn't guess whether an unknown deposit is a sale, and nothing is
  hidden.
- **Margins show "N/A" when there's no revenue,** so a slow month never crashes the program
  with a divide-by-zero error.
- **"Latest complete month" uses only the data, not today's date,** so the same data always
  gives the same results. A month counts if the data reaches within 3 days of its end, because
  banks don't post on weekends.
- **Budget suggestions leave out equipment purchases.** A one-time $2,500 grinder shouldn't
  become an $833-a-month spending allowance.
- **Exactly 10% over budget is still "On track";** only more than 10% is flagged. This follows
  the spec's "greater than" rule, and a test checks it.

---

## 2026-12-02 - Step 6b: Budget & performance screens

**What I asked the coding agent to do:** Finish Step 6: build the screens for the P&L, budget
vs actual, targets, KPIs and trend; the budget editor in Settings; and show current cash in
the main-menu header.

**What was built (all in `main.py`):**
- **Header:** now shows **current cash**: the opening balance plus everything since, leaving
  out transfers between your own accounts.
- **Budget & performance (menu 4):**
  - It opens on the latest complete month with a five-line summary: revenue vs last month,
    net cash income, margins vs targets, budget status, and any uncategorized money left out.
  - Details are one choice away:
    - **Monthly P&L,** with last month and the change in $ and % next to each line
    - **Budget vs actual,** with a warning line naming anything over budget or under target
    - **Margin targets and industry KPIs,** each with a plain-English explanation
    - **Trend** for the last 12 months, with a one-line summary and averages
  - Any month in the data can be chosen.
- **Settings → Budget:** get a suggested budget from the last 3 months (shown next to the
  current one before replacing it), change one category, or raise or lower everything by a
  percentage (previewed before saving). Every change is recorded in the activity history.
- `statements.py`: one note was reworded so it doesn't print with nested parentheses.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent ran scripted sessions in a scratch copy:
- every screen for Riverbend, Nimbus, and Brightpath
- choosing a different month, including invalid ones
- suggesting, editing, and adjusting a budget
- a new business with no transactions

The numbers on screen matched the answer key (for example -29.9%, 57.7%, -16.6%, +1,292% for
repairs, 44.8% for Lumen). It fixed:
- Category names were cut off in the budget table ("Ingredients & Suppli"). The column now
  fits the longest name in any template.
- "uncategorized money in $0" was shown when there was none. Only the parts that exist are
  shown now.
- "18 categorys" became "18 categories".
- A note printed with nested parentheses.

**Decisions made and why:**
- **Summary first.** The Budget & performance screen opens with five lines that answer "how
  did this month go?" The full P&L and tables are one choice away (Brain Fry: summary first,
  details on request).
- **Change vs last month on every P&L line,** so the owner sees what moved without comparing
  two screens.
- **Previews before saving.** Replacing or adjusting a budget always shows old and new side by
  side first, because it changes every month's comparison.
- **Plain-text markers** ([OK], [X], [WARNING]) so the screens work on Windows terminals too.

---

## 2026-12-02 - Step 7: Cash forecast & runway

**What I asked the coding agent to do:** Build Feature 4: a 12-month cash forecast, burn rate,
runway, the cash cushion check, and the assumptions behind it. Also fill in the burn and runway
KPIs, and confirm the "about" numbers in `PLANTED_ISSUES.md`.

**What was built:**
- `cashpilot/forecast.py`:
  - **Burn rate and runway** from the actual average net cash flow of the last 3 complete
    months.
  - **12-month projection** that repeats the "average month". Revenue can grow by the growth
    setting. Loan payments come from the profile and stop when each loan is paid off.
    One-time equipment purchases and investment money aren't projected.
  - **Cash cushion check:** the first month cash would fall below the cushion, and the month it
    would run out.
  - **Assumptions in plain English,** returned with every forecast.
- **Cash forecast & runway (menu 5)** in `main.py`:
  - shows current cash, burn rate, runway (with [OK]/[WARNING]/[CRITICAL] against your
    thresholds), the cushion check, and the assumptions every time
  - shows the month-by-month table if you ask for it
- The SaaS template's **burn rate and runway KPIs** now show real numbers.
- `PLANTED_ISSUES.md` now has the exact numbers:
  - Nimbus: runway 5.0 months; cash drops below its cushion in Feb 2027 and runs out in May 2027
  - Riverbend: runway 65.0 months, and cash stays above its cushion
  - Brightpath: cash-flow positive
- `tests/test_forecast.py`: 20 new tests, for 199 in total. A hand-calculated example is
  written out at the top of the file. The tests cover loans that get paid off, revenue growth,
  a business already below its cushion, running out of cash, limited data, and all three
  samples.
- This step changed 6 files instead of about 5. The extra two are small: one KPI test in
  `tests/test_statements.py`, and the confirmed numbers in `PLANTED_ISSUES.md`.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** All 20 new tests passed on the first run. The agent ran the forecast
screen in a scratch copy:
- for all three samples, matching the answer key
- for a business with no complete month, which shows a clear message
- the KPI screen for Nimbus

No fixes were needed.

**Decisions made and why:**
- **Two calculations, explained on screen.**
  - The spec defines **runway** from actual past cash flow, which includes one-time purchases.
  - The **projection** leaves one-time equipment purchases out, so one big purchase isn't
    repeated 12 times.
  - That's why Riverbend burns $2,382/month but its projected cash falls only about $299/month.
    The assumptions list says this in plain English.
- **The assumptions are always shown,** not hidden behind an option, because the spec says every
  forecast must state them.
- **Summary first.** The screen leads with a few key lines and markers. The 12-row table is
  shown only if the owner asks for it (Brain Fry principle).
- **KPI screen passes cash data in.** `statements.kpis` doesn't calculate the forecast itself;
  the screen passes the cash position in. This keeps the two modules from depending on each
  other.

---

## 2026-12-02 - Step 8a: Risk & controls checks and "3 things to know" (logic)

**What I asked the coding agent to do:** Start Step 8: the risk and control checks (Feature 5),
flag reviews, and the "3 things to know" ranking. It was split like Steps 3, 5, and 6: 8a is the
logic and tests, and 8b builds the Dashboard and Risk screens.

**What was built:**
- `cashpilot/risk.py`:
  - **All 12 checks from the spec:** low runway, cash cushion breach, gross and net margin vs
    target, spending spikes, budget overruns, possible duplicate payments, large payments,
    customer concentration, vendor concentration, weak debt coverage (DSCR), and uncategorized
    spending.
  - **What each flag says:** what was found (with numbers), why it matters, and a safeguard to
    consider, plus a severity (critical / warning / info) and an area (Financial / Operational /
    Internal Control).
  - **Checks that can't run** (for example, no customer names) are listed as "unavailable"
    instead of guessed.
  - **Flag reviews:** the owner can mark a flag "Reviewed – OK", "Needs action", or "Dismiss"
    with a note. It's saved in `flag_reviews.json` and recorded in the activity history. A
    hidden flag comes back if its numbers change.
- `cashpilot/insights.py`:
  - picks the **"3 things to know"**: most serious first, then biggest dollar amount, and only
    one item per subject
  - finds **good news** (revenue up, cash-flow positive, margins on target, under budget)
  - writes the **header's one-line status**
- `cashpilot/storage.py` knows the `flag_reviews.json` file.
- Tests: `tests/test_risk.py` (22) and `tests/test_insights.py` (10), for 231 in total. They
  test each check with a few made-up transactions, including the exact thresholds, and check
  that every planted issue is flagged with the right severity and nothing else:
  - Riverbend: 5 warnings and 1 info, no critical
  - Nimbus: low runway, cushion, cloud spike and overrun, and AWS
  - Brightpath: one critical flag for Lumen's 44.8%

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** All the new tests passed on the first run. Running the checks on the
samples gave exactly the flags listed in `PLANTED_ISSUES.md`. Riverbend's DSCR came out at 4.16
(the answer key says "about 4.2"). Nimbus's customer concentration is correctly reported as
unavailable, because Stripe deposits have no customer names.

**Decisions made and why:**
- **One item per subject in "3 things to know".** Riverbend's repairs bill is both a spike and
  a budget overrun. Showing both would waste one of the three places, so the dashboard shows it
  once (Brain Fry: fewer, more useful items).
- **"Needs action" stays visible.** "Reviewed – OK" and "Dismiss" hide a flag, but "Needs
  action" keeps it on the list, because the owner still has something to do.
- **Hidden flags come back if the numbers change,** for example a larger duplicate payment. A
  review only covers what the owner actually saw.
- **Recent activity only.** Duplicates and large payments are checked over the last 3 complete
  months, so the list stays about things the owner can still act on.
- **"Unavailable" instead of guessing.** Missing customer names means the check says it can't
  run, rather than showing 0% concentration.

---

## 2026-12-02 - Step 8b: Dashboard, Risk & controls screen, header status

**What I asked the coding agent to do:** Finish Step 8 by building the screens on top of the
risk checks: the Dashboard with "3 things to know", the Risk & controls screen where I review
flags, and a one-line status in the header.

**What was built (in `main.py`):**
- **Header:** now shows a status line on every main-menu screen, e.g. "[WARNING] 5 warnings,
  1 info (see option 6)" or "[CRITICAL] 1 critical".
- **Dashboard (menu 1):** leads with the **3 things to know**, each with the numbers behind it.
  Then "at a glance": current cash, runway, revenue and net cash income vs last month, budget
  status, and open flags.
- **Risk & controls (menu 6):**
  - Lists open flags, most serious first, and says which months were checked and which checks
    couldn't run (and why).
  - Choosing a flag shows what was found, why it matters, and what to consider. I can mark it
    Reviewed – OK, Needs action, or Dismiss, with a note.
  - Reviewed flags disappear from the list and the header count, and every review appears in
    the activity history.
- Two small shared helpers (the revenue line and the budget line) are now used by both the
  Budget & performance summary and the Dashboard, so they always match.
- `PLANTED_ISSUES.md` now lists what each sample's dashboard should lead with.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent ran scripted sessions in a scratch copy:
- Riverbend's dashboard, marking the duplicate payment Reviewed – OK with a note, and the
  Repairs spike as Needs action
- checking the header count and the activity history
- Brightpath's dashboard (one critical flag plus good news)
- Nimbus's flag list (with "Couldn't check: customer concentration")
- a business with only part of a month of data

All matched `PLANTED_ISSUES.md`. It fixed one message ("1 reviewed flag hidden; they come
back...") and replaced a one-line trick (`next(...)`) with a plain loop that's easier to
explain.

**Decisions made and why:**
- **The header status is on every screen,** so the owner always knows if something needs
  attention without opening the risk screen (spec section 5).
- **The dashboard starts with 3 things to know,** then about 6 key numbers. Everything else is
  one choice away (Brain Fry: lead with what matters).
- **"What to consider", not "what to do".** CashPilot gives decision support, not advice
  (spec section 2.5).
- **A review needs one choice and an optional note,** so reviewing is quick but still leaves an
  audit trail for internal control.

---

## 2026-12-02 - Step 9a: Finance math + Decision lab logic

**What I asked the coding agent to do:** Start Step 9, the Decision lab (Feature 6). It was
split like the earlier steps: 9a is the math and decision logic with tests, and 9b builds the
screens.

**What was built:**
- `cashpilot/finance_math.py`: loan payments, amortization schedules, NPV, IRR (found by
  bisection, using only the standard library), payback, line-of-credit interest, and equity
  dilution.
- `cashpilot/decisions.py`:
  - **Capital allocation:** compare 1 to 4 options. The options are an investment or
    purchase (paid from cash or with a new loan), a new hire, or paying down an existing
    loan. Each option gets:
    - NPV, IRR, and payback
    - cash after the upfront cost and the lowest cash in the next 12 months
    - the new runway
    - a criteria check (NPV above $0, payback within limits, stays above the cushion, and
      debt coverage if it's paid with a loan)
  - **Funding comparison:** for one amount, compare a bank loan, a line of credit, and an equity
    raise, with a plain-English summary of the trade-offs for each.
  - **Assumptions** are listed for every comparison.
  - **Saving:** comparisons can be saved to `decisions.json` and are recorded in the activity
    history.
- `cashpilot/storage.py` knows the `decisions.json` file.
- Tests: `tests/test_finance_math.py` (10 known-answer tests) and `tests/test_decisions.py` (22),
  for 263 in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Textbook answers checked.** The math was checked against known answers before the tests
  were written: $10,000 at 6% for 12 months = $860.66 a month; the standard $100,000 30-year
  mortgage = $599.55; NPV matches the annuity formula; and the IRR of paying down Riverbend's
  7.5% loan is exactly 7.76% a year (7.5% compounded monthly).
- **Payback rule changed.** The agent noticed that "payback" for a hire with no upfront cost
  came out as month 0, even when the hire only cost money. It changed the rule: with no upfront
  cost, payback is the first month the option is actually ahead.
- **Clearer messages.** Failed affordability checks now state the limit, e.g. "DSCR would be
  -12.01 (your minimum is 1.25)".
- **Simpler code.** A few compact Python tricks (`lambda` lists, `next(...)`, `all(...)`) were
  rewritten as plain loops that are easier to explain.

**Decisions made and why:**
- **Debt paydown is one extra payment now,** with the same monthly payment, so the loan ends
  sooner. That makes it comparable with other ways of using the same cash.
- **NPV doesn't depend on how something is paid for.** NPV, IRR, and payback judge the
  investment itself, which is standard practice. A loan changes the cash, runway, and debt
  coverage results instead. This is how a debt-funded option gets the spec's "DSCR stays ≥ 1.25
  if debt-funded" check.
- **The ranking label is worded accurately.** The spec says to rank by NPV, but its suggested
  label says "Ranked by your criteria". The label now reads "Ranked by NPV, with your criteria
  checked for each. This is decision support, not advice."
- **Nimbus check (TESTING.md scenario 2).** A $250,000 loan at 9% over 5 years costs $5,190 a
  month and fails debt coverage, because Nimbus loses money every month. Equity sells 11.1% and
  extends runway to 9.1 months (vs 8.4 with the loan). CashPilot shows the trade-off; it doesn't
  pick one.

---

## 2026-12-02 - Step 9b: Decision lab screens

**What I asked the coding agent to do:** Finish Step 9 by building the Decision lab screens
(menu 7) on top of the 9a logic.

**What was built (in `main.py`):**
- **Decision lab menu.** It shows today's starting point: cash, net cash flow, runway, cushion,
  and debt coverage. Then there are three choices.
- **Compare uses of money:**
  - Add up to 4 options: an investment or purchase (paid from cash or with a new loan), a new
    hire, or paying down a loan.
  - The results:
    - a side-by-side table (upfront cash, monthly effect, payback, NPV, IRR, cash after,
      lowest cash in the next 12 months, runway, DSCR, and whether it meets all your
      criteria)
    - each option's criteria marked [OK]/[X]/N/A
    - "Ranked by NPV ... decision support, not advice"
    - the assumptions
- **Compare ways to raise money:** a bank loan, a line of credit, and equity for the same
  amount. It shows a side-by-side table, a plain-English trade-off for each, and the
  assumptions.
- **Saving and viewing.** Comparisons can be saved for the reports (Step 11). Saved ones are
  listed newest first and can be opened again. Saving is recorded in the activity history.
- `PLANTED_ISSUES.md`: the confirmed Nimbus loan-vs-equity numbers for TESTING.md scenario 2.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent ran scripted sessions in a scratch copy:
- Nimbus $250,000 loan vs line of credit vs equity (scenario 2), saving it, and opening it
  again
- Riverbend espresso machine vs barista vs paying down the espresso loan, typing a negative and
  a blank cost first (scenario 3)
- Brightpath with a loan-funded second office
- choosing no funding option, and typing `q` partway through an option

There were no crashes, and the bad numbers were re-asked with clear messages. It fixed one
thing: the default name for a loan paydown was cut off mid-word ("...(Cascad"). It now leaves
out the bank name in brackets.

**Decisions made and why:**
- **Starting point first.** The Decision lab opens with today's numbers, so every comparison is
  read against where the business is now.
- **Numbered columns.** The comparison table uses #1-#4 with a legend above it, so 4 options fit
  on an 80-character screen.
- **The assumptions are always printed under the results,** as the spec requires for every
  decision. A "decision support, not advice" line appears after each comparison
  (spec section 2.5).
- **Very large IRRs show as "over 1,000%".** The exact figure (for example 84,000% for a hire
  that pays back in 2 months) is mathematically right but meaningless to an owner.

---

## 2026-12-02 - Step 10: What-if stress test

**What I asked the coding agent to do:** Build Feature 7: preset and custom "what if"
scenarios that show how a shock would change cash, runway, and debt coverage, compared with
the current pace, and can be saved for reports.

**What was built:**
- `cashpilot/scenarios.py`:
  - **The presets from the spec:** revenue -10/-20/-30%, largest customer leaves, rent +10%,
    payroll +15%, a one-time emergency expense, and interest rates +2 points.
  - **Custom scenarios** that combine a revenue change, changes to any cost categories, a
    one-time cost, and a new monthly cost.
  - **What each scenario recomputes:** average net cash income, net cash flow, runway, the month
    cash falls below the cushion, the month it runs out, and DSCR. It also writes a
    plain-English summary.
  - **When a scenario can't run, it says why.** "Largest customer leaves" needs customer names;
    "Rent +10%" needs a rent or lease category.
  - **Interest rates +2 points** re-prices variable-rate loans. It also describes what a saved
    proposed loan from the Decision lab would cost at the higher rate.
  - **Saving:** scenarios can be saved to `scenarios.json` for the reports and are recorded in
    the activity history.
- **What-if stress test (menu 8)** in `main.py`: it shows the current pace, then each result as
  "What changes", a Current pace vs Scenario table, a summary with [OK]/[WARNING]/[CRITICAL],
  notes, and the assumptions.
- `tests/test_scenarios.py`: 20 new tests, for 283 in total.
- `PLANTED_ISSUES.md`: the confirmed Brightpath numbers.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Two test expectations were wrong; the code was right.** I'd assumed cash wouldn't run out
  with 10% monthly growth, but the revenue loss grows too, and it does run out in month 9. And
  Riverbend's fixed-rate loan gave a "no effect" note that didn't mention the fixed rate.
- **Notes now name the exact case.** The agent reworded the interest-rate notes to say which
  case applies (fixed-rate loans, no loans, or only a proposed loan). It also added each month's
  projected cash to the results, so the tests (and later the reports) can check the whole path.
- **One-time costs are summarized correctly.** The summary used to say "net cash flow would go
  from -$2,382 to -$2,382". It now says how much cash drops right away.
- **Scripted sessions.** The agent ran Brightpath losing Lumen (and saving and reopening it),
  Nimbus's unavailable scenario, a $50,000 emergency, rates +2 after saving a proposed loan, and
  a custom "Bad winter" scenario. There were no crashes.

**Decisions made and why:**
- **The cushion stays fixed.** The cash cushion stays at today's level in every scenario. It's
  the owner's safety target, and moving it would make the comparison confusing.
- **A proposed loan isn't added to the numbers.** The +2 points scenario describes it in a note
  instead, because the business hasn't taken it.
- **Rent is found by word, not by exact name.** Each template names rent differently ("Rent",
  "Office Lease", "Office & Coworking"), so the scenario looks for words starting with RENT,
  LEASE, or COWORKING, using the same matching rule as the categorizer.
- **Brightpath (TESTING.md scenario 2).** Losing Lumen turns +$7,723 a month into -$19,277, so
  runway is 8.9 months: below the cushion in Mar 2027 and out of cash in Aug 2027.

---

## 2026-12-02 - Step 11a: Charts + HTML stakeholder reports (logic)

**What I asked the coding agent to do:** Start Step 11, the stakeholder reports (Feature 8). It
was split like the earlier steps: 11a builds the charts and the reports with tests, and 11b
adds the menu and the committed sample reports.

**What was built:**
- `cashpilot/charts.py`:
  - **Four seaborn charts:** revenue vs expenses by month; the 12-month cash forecast with the
    cushion line; where the money went this month; and budget vs actual.
  - **Readable:** each has a title, axis labels, dollar labels like "$25K", and
    colorblind-friendly colors.
  - **Built into the page:** each chart is turned into text (base64) so it can sit inside the
    HTML file.
- `cashpilot/reports.py`: builds three reports as single, self-contained HTML files that work
  offline and can be emailed:
  - **Owner report:** 3 things to know, P&L, budget vs actual, cash forecast, open risk flags,
    and saved decisions and scenarios.
  - **Lender report:** business overview, revenue and operating cash flow trend, existing debt
    and DSCR, cash cushion, standard stress tests, and whether a saved proposed loan could be
    paid.
  - **Investor / board report:** 3 things to know, revenue growth and gross margin, burn rate
    and runway, key metrics, top risks, use of funds, and the outlook.
  - **Every report has:** the business name, report date, data range, "Prepared with CashPilot
    — figures are cash-basis...", the assumptions, and the disclaimer. Sample businesses get a
    "SIMULATED SAMPLE DATA" banner.
- Tests: `tests/test_charts.py` (6) and `tests/test_reports.py` (10), for 298 in total. They
  build all 3 reports for all 3 sample businesses (the spec's Definition of Done) and check:
  - the required parts are in every report
  - no internet links or scripts
  - the planted numbers appear in the right report
  - names with special characters are shown safely
  - saving the file and logging it

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:** The agent looked at the charts as images, and rendered the reports
to images with macOS Quick Look, to check how they really look. It fixed:
- **Empty header bars.** Two-column fact tables showed an empty grey header bar; they now have
  no header row.
- **Cramped table cells.** The stress-test tables repeated "No limit (cash-flow positive)" in
  narrow cells; they now say "no limit" or "8.9 mo".
- **A failed edit.** One edit didn't apply because the file had an actual "→" character rather
  than the escape code the agent searched for. It noticed the error, checked the file, and
  made the edit correctly.

**Decisions made and why:**
- **One file per report.** Charts are embedded as text and the styling is inside the page. An
  owner can email a single file to a lender, and it opens anywhere with no internet (spec
  Feature 8).
- **Each report fits its reader.**
  - The lender report leads with debt coverage and stress tests.
  - The investor report leads with growth and runway.
  - The owner report leads with what needs attention.
  - All three start with the most important facts (Brain Fry principle).
- **The lender report runs standard stress tests even if none were saved,** because a lender
  will always ask "what if revenue drops?"
- **A saved proposed loan is recalculated with today's data,** so the lender sees whether the
  business can pay it now, not when the comparison was saved.
- **All text from the data is escaped,** so an unusual business or vendor name can never break
  the page.

---

## 2026-12-02 - Step 11b: Report menu + committed sample reports

**What I asked the coding agent to do:** Finish Step 11: make the reports available from the
menu, and commit one finished sample report per sample business for the professor.

**What was built:**
- **Generate stakeholder report (menu 9)** in `main.py`:
  - Choose the owner, lender, or investor/board report, or all three.
  - The reports are saved in the business's `reports/` folder and recorded in the activity
    history.
  - CashPilot shows where each report was saved and offers to open it in the web browser.
  - A business without a full month of data gets a clear message instead.
- `scripts/generate_sample_reports.py`:
  - It loads the three samples into a temporary folder, so my own businesses aren't touched.
  - It saves the Decision lab and what-if examples from TESTING.md.
  - It writes `sample_reports/riverbend_coffee_owner.html`, `nimbus_labs_investor.html`, and
    `brightpath_agency_lender.html`.
- 3 new tests (301 in total) check:
  - the script makes all three reports with the expected content
  - the committed sample reports exist and are complete
  - the disclaimer in the app matches the one in the reports, word for word

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Fast startup.** Loading the chart libraries would add about 0.6 seconds to every CashPilot
  start, so the report code now loads only when menu 9 is opened.
- **Readable file paths.** The saved report's full file path was long and wrapped mid-name. It
  now shows the short form, starting at the CashPilot folder.
- **Repeatable sample reports.** The agent checked that running the script twice gives
  byte-for-byte identical files, and ran menu 9 in a scratch copy for "All three", a single
  report, and a business with no complete month.

**Decisions made and why:**
- **One report per sample is committed,** each matching a TESTING.md scenario:
  - the owner report for Riverbend (normal use)
  - the investor report for Nimbus (low runway and the funding comparison)
  - the lender report for Brightpath (customer concentration and the "largest customer leaves"
    stress test)
- **The sample reports use a fixed date** (2026-12-01, the day after the sample data ends), so
  they don't change every time the script runs.
- **"Open in your browser now?" defaults to yes,** because seeing the report is the point, but
  the file path is always shown too.

---

## 2026-12-03 - Step 12: Polish & QA (README, TESTING, final checks)

**What I asked the coding agent to do:** Polish and check the finished app:
- run all the tests
- write the README and TESTING.md the rubric requires
- tidy the menus
- check that a fresh download of the project works by following the README

**What was built or changed:**
- `README.md`: everything the rubric asks for:
  - the problem and the intended user, and the feature list
  - setup and run steps for **Mac and Windows**
  - a **"Try it in 2 minutes"** walkthrough with the sample businesses
  - the **CSV format** for importing my own bank data
  - how to run the tests, the project structure, assumptions and limitations, the roadmap,
    and the disclaimer
- `TESTING.md`: the testing evidence. It has a table of the 302 automated tests, then the three
  rubric scenarios. For each check it gives the steps, expected result, actual result,
  pass/fail, and the screenshot file name to take:
  - Riverbend normal use
  - Nimbus and Brightpath
  - six problem cases
- `main.py`:
  - removed the leftover "not built yet" code now that every feature works
  - added a welcome-screen hint ("New here? Choose 3 to load a sample business...")
  - wrapped the last two over-long lines
- `tests/fixtures/zero_revenue_month.csv` and one new test: a month with costs but no sales, to
  demonstrate the rubric's "zero-revenue month" problem case (margins show N/A, no crash).
  302 tests in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Fresh-clone check passed.** The agent cloned the repository into an empty folder, made a new
  virtual environment, ran `pip install -r requirements.txt` from the README, and ran the tests
  (all passed) and the app (it worked).
- **Every scenario passed in the app.** It ran all three TESTING.md scenarios in a scratch copy
  and recorded what the app actually showed. Every result matched the answer key, for example
  money in $947,387.73 and out $902,549.61 on import, a 57.7% gross margin, Nimbus's loan DSCR
  of -12.01, and -$19,277 a month if Brightpath loses Lumen.
- **No crashes.** None of the problem cases crashed.
- **Accurate wording.** It corrected two TESTING.md entries to quote the app exactly instead of
  paraphrasing it, and made one README sentence match the spec.

**Decisions made and why:**
- **"Actual" means what the app really showed.** The TESTING.md "actual" column records what the
  app displayed on 2026-12-03, quoted wherever possible, and I confirm each one when I take its
  screenshot. The evidence should match what the app really shows.
- **The README is written for someone who has never seen the project,** like the professor
  cloning it, with exact commands for both Mac and Windows and a 2-minute tour that shows every
  feature using the sample businesses.
- **The zero-revenue problem case gets its own small file,** so I can show it live in the app,
  not only in a test.

---

## 2026-12-03 - Step 13: Drafting the submission materials

**What I asked the coding agent to do:** Draft the submission materials the course requires
(CLAUDE.md section 14.4), using DEVLOG.md and TESTING.md as sources.

**What was built:** `submission/SUBMISSION_DRAFT.md`, one file with all five parts:
1. **The public project link:** https://github.com/andrewslo94/cashpilot
2. **The Strategic Impact Memo** (about 775 words, within the 500-800 limit). It covers every
   required point, including the Brain Fry connection, a limitation that needed careful thought
   (no customer names, so "unavailable" rather than a guess), and a tradeoff (a terminal app vs
   windows and buttons).
3. **The evidence of testing:** a summary table of the three rubric scenarios with expected vs
   actual results, the test-suite output, and where the screenshots go.
4. **The AI Use Memo:** how I used the agent, real examples of my requests, what I checked
   myself, the problems we hit and how they were fixed, and a reflection.
5. **The contribution note** for our group of two.

**What I checked, tested, or changed myself:** _(fill in after editing the drafts)_

**Problems/bugs and fixes:** Before handing the drafts over, the agent checked every claim
against the code and the DEVLOG, and corrected four that were inaccurate:
- the memo said every screen leads with "3 things to know" (really the dashboard and two of the
  reports)
- it said the disclaimer appears on every screen (really the welcome screen and every report)
- it said "at most five files per step" (two steps changed six)
- the contribution note credited me with writing the spec, which the agent can't confirm, so
  that's now marked for me to fill in

**Decisions made and why:**
- **Nothing personal is invented.** Anything only I can supply is left as a clearly marked
  **[BRACKETED]** item: names, a specific idea from the Brain Fry article (the agent hasn't read
  it), what I checked myself, and my reflection. The memos have to be honest and in my own
  words.
- **One draft file.** All five parts are in one file so they're easy to paste into Word or
  Google Docs and export as a single PDF.

---

## 2026-12-03 - Extra: Double-click launchers

**What I asked the coding agent to do:** Make CashPilot start with a double-click instead of
typing commands in a terminal, for my demo and for anyone who downloads it.

**What was built:**
- `Start CashPilot.command` (Mac) and `Start CashPilot.bat` (Windows). Double-clicking one:
  - opens a terminal window and goes to the CashPilot folder
  - the first time only, creates the virtual environment and installs pandas and seaborn
    (needs internet once)
  - starts CashPilot
  - After the first time, it starts immediately.
- `README.md`: a new "Or start with a double-click" section, including what to do if macOS or
  Windows blocks the file. The launchers are also listed in the project structure.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Mac launcher tested.** The agent tested it from a fresh copy with no virtual environment,
  starting it from a different folder. The first run set everything up and started CashPilot;
  the second run skipped setup.
- **Windows launcher not tested.** It couldn't be run on a Mac, so it's still untested on
  Windows.
- **Windows line endings.** The `.bat` file was written with Windows line endings (CRLF),
  which the Windows command window expects.

**Decisions made and why:**
- **CashPilot stays a terminal app.** The launcher just removes the typing (Brain Fry: fewer
  steps for the owner), instead of a full windowed interface. That would have meant rebuilding
  every screen close to the deadline.
- **Setup happens automatically the first time,** so a professor or owner who downloads the
  project only needs Python installed.
- **Interrupted setups are retried.** A small marker file is written only after a complete
  install, so a setup that's interrupted (say, by losing internet) is retried next time instead
  of leaving a broken setup.

## 2026-12-03 - Decision: build a windowed app (Steps 14-20)

**What happened:** I showed CashPilot to my professor. He thought it covers a real business
need, but that a small coffee shop owner might not get over the hurdle of learning a terminal
tool. I asked the coding agent whether a windowed app was possible and what else would make
CashPilot easier to use.

**What the agent suggested:** a windowed app built with tkinter (part of Python's standard
library, so no new packages), plus 8 usability fixes:
1. Pages named after an owner's questions ("How am I doing?", "Will I run out of cash?", "What
   needs my attention?", "Can I afford it?", "What if...?", "Share").
2. A 3-question setup: business name, type of business, today's bank balance. Everything else
   uses defaults and moves to Settings.
3. Importing with a file picker and a "match your columns" step for real bank files (different
   column names, separate Debit/Credit columns).
4. A traffic-light home screen with plain sentences and a button for the next step.
5. "What's this?" explanations next to every finance term.
6. A transactions table where any category can be changed.
7. A simple "Can I afford it?" check, with the full Decision lab under Advanced.
8. A "Monthly check-in" checklist: import, sort, review, report.

**Decisions made and why:**
- **Build it, in 7 phases (Steps 14-20), within one week.** Steps 14-18 are essential.
- **All 8 usability fixes.**
- **Keep the terminal version** (`python main.py`) as an advanced mode. It's finished and
  tested.
- **My condition: every core feature must still be in the windowed app**, not only in the
  terminal. The agent mapped all 8 features to windowed pages (CLAUDE.md section 15.1, #34).
- **The calculations stay in `cashpilot/`** with tests. The windows only display results, the
  same rule `main.py` follows. This is the payoff of keeping the math separate from the menus.
- **This replaces the earlier decision** (in the launcher entry above) to stay a terminal app.
  The professor's feedback changed the trade-off.
- **One hurdle stays:** the owner still needs Python installed. A one-click installer would
  need PyInstaller, which isn't an allowed package.

## 2026-12-03 - Step 14a: Home-screen logic and the glossary

**What I asked the coding agent to do:** Start the windowed app. The agent split phase 1 into
14a (the new logic, with tests) and 14b (the window), to keep each step small.

**What was built:**
- `cashpilot/insights.py`, two new functions for the home screen:
  - `health_cards()` returns four traffic-light cards, each answering an owner's question in
    plain sentences, with a level and a page to open next:
    - "Will I run out of cash?": cash, runway, and the safety cushion
    - "Am I making money?": the latest month's result and margins vs targets
    - "Am I on budget?": the biggest differences
    - "What needs my attention?": the open flags
  - `next_steps()` gives a short to-do list for the monthly routine: import newer data, sort
    uncategorized transactions, look at warnings, set a budget, share a report. Only the top
    3 are shown.
- `cashpilot/glossary.py` (new): plain-English meanings of 43 finance terms for the "What's
  this?" buttons, from revenue and gross margin to DSCR, NPV, IRR, and post-money valuation.
- `tests/test_insights.py`: 21 new tests. `tests/test_glossary.py` (new): 6 tests.
  329 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Sentences in the wrong order.** Nimbus's cash card first said cash runs out in May 2027,
  then that it drops below the cushion in Feb 2027. The agent reordered them by time.
- **Misleading word.** The flag step said "warnings" even when one was critical. It now says
  "things that need your attention".
- **Checked against the answer key.** The cards' numbers were compared with
  `expected_totals.json` and PLANTED_ISSUES.md:
  - Riverbend: 57.7% and -16.6% margins
  - Nimbus: 5.0-month runway, below the cushion in Feb 2027, Cloud Hosting $2,864 over budget
  - Brightpath: one customer at 44.8%
  The sample tests read those numbers straight from the answer key.
- **Testing the test.** The agent pretended `config.json` changed the cash cushion to 3 months
  and confirmed the glossary test fails, so the explanations can't silently go out of date.

**Decisions made and why:**
- **Cards use the same levels as the risk checks,** so the home screen and "What needs my
  attention?" never disagree. Nimbus's cash card is amber (5 months), not red, matching its
  runway warning.
- **Card levels:** "none" means there's no complete month of data yet. Each such card says
  so and points to Import.
- **"Am I making money?" is green only when** you made money and both margins meet their
  targets. Otherwise it's amber, and the detail line explains why.
- **An "import newer data" step** appears when the transactions are more than 31 days old.
  It's never shown for sample businesses, which can't get newer data.
- **Default numbers in the glossary say "by default",** because the owner can change them,
  and a test checks they match `config.json`.

## 2026-12-03 - Step 14b: The window (start screen, setup, home screen)

**What I asked the coding agent to do:** Build the windowed app's first screens: start
CashPilot in a real window, try a sample or set up a business, and see the traffic-light
home screen.

**What was built:**
- `app.py` (new): start the windowed version with `python app.py`. It contains:
  - the window and the left-hand menu, with pages named after the owner's questions
  - opening businesses
  - friendly error messages
- `gui/start_page.py` (new): the start screen. It has the purpose, who it's for, and the
  disclaimer, then three ways in:
  - try a sample
  - open a saved business
  - set up a new business with 3 questions: name, type of business, today's bank balance
- `gui/home_page.py` (new): the home screen:
  - "3 things to know" and "Next steps" (each step with a button)
  - the four traffic-light cards from Step 14a, each with a "What's this?" button and a
    button to its page
- `gui/widgets.py` (new): shared pieces: colors, fonts, wrapping text, a scrolling page,
  level badges, the "What's this?" button, and a small choice dialog.
- `gui/__init__.py` (new): one line saying what the `gui` package is.
- `tests/test_gui.py` (new): 23 tests that click through the real (hidden) windows.
  352 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Text cut off in a small window.** The agent measured every screen at the normal and the
  smallest window size, looking for any text or button with less room than it needs. At
  940x600 the cards' "What's this?" buttons were cut off, so they moved up next to the level
  badge. Now nothing is cut off at either size, and a test checks this.
- **A test that froze.** The layout test hung forever. The agent traced two causes:
  - **Wrapping text looped forever.** It re-wrapped on every resize, and each re-wrap caused
    another resize. Fixed: it only re-wraps when the width really changes.
  - **A second window session froze on a Mac.** On a Mac, showing a window from a second Tk
    session in one program freezes. The tests make many sessions; the real app only ever
    makes one. Fixed: the layout test runs in its own Python process with a 2-minute limit,
    so it can never freeze the test run.
- **A screenshot attempt.** The agent tried to screenshot the window to check the layout, but
  the capture showed a different window on my screen. It deleted the captures and checked the
  layout by measuring instead.

**Decisions made and why:**
- **Pages not built yet are honest.** They say "Not built yet in the windowed app (coming in
  Step N)" and name the terminal option that already does it. Every core feature stays usable
  in the meantime.
- **Setup asks only 3 questions** (usability fix #2). Margin targets come from the type of
  business; safety limits use the defaults. Both can be changed in Settings (Step 19).
- **Today's bank balance is dated today,** so importing past transactions later doesn't count
  them twice (they're dated before the balance).
- **"3 things to know" comes first on Home,** next to "Next steps", then the cards. This
  follows the spec's rule that every main screen leads with the 3 things.
- **Levels always show a word** (CRITICAL, WARNING, INFO, GOOD, NO DATA YET), not just a
  color, so colorblind owners can read them.
- **Errors after any click show a message, never a crash,** using the same wording as the
  terminal version. Unexpected errors are saved to `businesses/error_log.txt`.
- **The same "clam" look on Mac and Windows,** so the colors work the same on both.

## 2026-12-03 - Step 15: Importing a bank file in the window (file picker + column matching)

**What I asked the coding agent to do:** Build the windowed Import page, including usability
fix #3: a file picker instead of typing a path, and a "match your columns" step so real bank
exports work.

**What was built:**
- `cashpilot/importer.py`:
  - **Common bank column names are recognized,** like "Transaction Date", "Posting Date",
    "Memo", "Payee", or "Amount ($)". Capitals, spaces, and punctuation don't matter.
  - **Separate Debit/Credit (or Withdrawals/Deposits) columns** are combined into one amount.
  - **The owner can choose which column holds what,** for files whose names CashPilot doesn't
    know.
  - **A credit-card option** handles files where money going out is a positive number.
  - **The audit log records** the columns that were chosen.
  - The terminal version and the samples get the automatic name matching too, with no
    changes to `main.py`.
- `gui/import_page.py` (new), in three steps, saving nothing until the owner clicks Import:
  1. Choose the file with the normal file picker.
  2. Match your columns: one drop-down per field, set to CashPilot's guess, with an example
     value from the file next to it.
  3. Check before saving: what's ready, what was skipped and why (with the file's values),
     then Import. Afterwards, "Sort them now" leads to the uncategorized transactions.
- `app.py`: the Import page is now built, and the app has the file picker.
- Tests: 12 new importer tests and 7 new window tests. 371 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **An old test had to change.** A test expected a file with a "Memo" column to fail with
  "missing description". Recognizing "Memo" is now the point, so the test uses a name
  CashPilot doesn't know ("Reference"), and a new test shows "Memo" works.
- **The layout test caught a real problem.** At the smallest window size, the example values
  next to the column choices were cut off. The drop-downs are now narrower, and long names
  and examples wrap onto a second line.
- **Wording.** "1 with amount is not a number" became "1 row: amount is not a number".

**Decisions made and why:**
- **The importer guesses, the owner confirms.** Guessing alone could silently read the wrong
  column, and choosing alone is a chore. Guess-and-check with real examples from the file
  keeps it quick and safe.
- **The more likely name wins.** If a file has two matching columns (like "Transaction Date"
  and "Posted Date"), the one earlier in CashPilot's list is used, and the other is listed as
  not used.
- **Money in/out signs are ignored.** Some banks write debits as "-45.00" in the Debit
  column. The column, not the sign, decides the direction.
- **The credit-card option is a checkbox, not a guess.** CashPilot can't tell from the
  numbers whether a file shows money out as positive, so the owner says so.
- **Not handled yet:** bank files with extra lines above the column names, or with no column
  names at all. The owner would need to delete those lines first. This goes in the README's
  limitations (Step 20).

## 2026-12-04 - Step 16: The Transactions page (sort, change any category, rules)

**What I asked the coding agent to do:** Build the windowed Transactions page, including
usability fix #6 (change any category with a click) and the "What's this?" help. I also
asked it to fix the general template's description however it thought best.

**What was built:**
- `cashpilot/categorizer.py`:
  - `change_category` changes any transaction's category, even one that's already sorted, and
    records the old and new category in the activity history. Before this, a wrong category
    couldn't be fixed.
  - `keyword_reach` checks what a new rule would match. This used to live only in the
    terminal screens; now both versions can use it.
  - `TYPE_LABELS` gives plain words for each category type.
- `gui/transactions_page.py` (new), with two tabs:
  - **To sort:** the uncategorized transactions grouped by similar description. Pick a group,
    choose a category (each one shows its type in plain words, with a "What's this?"), and
    save a rule so future imports sort them automatically. If the rule would also catch
    other transactions, or miss some of this group, I see exactly what it would do and choose
    before anything is saved.
  - **All transactions:** search and filter every transaction, select one or more, and change
    their category, optionally saving a rule for future imports.
  - Each change shows a short "DONE" line instead of a pop-up to close.
- `app.py`: pages can be reopened with a message, so the confirmation shows on the rebuilt
  page.
- `templates/general_small_business.json`: the description no longer says categories can be
  renamed or added, because CashPilot can't do that.
- Tests: 11 new categorizer tests and 14 new window tests. 396 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **The layout test caught another real problem.** At the smallest window size, the "Change
  category" button and the "Showing N of M" count were cut off. The controls are now narrower,
  and the count moved under the table.
- **A test that was wrong, not the code.** One test tried three answers in a row on the same
  group, but the second answer had already sorted it. The agent split it into separate tests.
- **A test that couldn't fail.** One new test compared the saved data with itself. The agent
  noticed and replaced it with a real check that nothing changed and nothing was logged.

**Decisions made and why:**
- **Changing a category is safe from the rules.** Rules only fill in Uncategorized
  transactions, so a category the owner chose is never changed back automatically.
- **A transaction is identified by its date, description, and amount.** The importer never
  saves two identical ones, so this always points to exactly one transaction, with no new ID
  column needed.
- **A rule is checked before it's saved.** A short keyword like "CHECK" can catch more than
  intended ("MOBILE CHECK DEPOSIT"), so the owner sees what it would do and chooses: save it,
  go on without it, or cancel.
- **Confirmations, not pop-ups.** Each change shows one line at the top of the page instead of
  a box to close (Brain Fry: fewer interruptions).
- **"Uncategorized" can't be chosen as a category.** The rules would sort the transaction
  again the next time the business is opened, which would be confusing.

## 2026-12-04 - Step 17: "How am I doing?" and "Will I run out of cash?" in the window

**What I asked the coding agent to do:** Build the two main money pages in the window: budget
and performance (Feature 3) and the cash forecast (Feature 4), with charts.

**What was built:**
- `gui/performance_page.py` (new), "How am I doing?":
  - Pick any month; it opens on the latest complete one.
  - A short summary comes first: revenue vs last month, profit, margins vs my targets, and the
    budget status.
  - Then four tabs: Profit & loss, Budget vs actual, Trend, and Industry KPIs, each with its
    chart.
  - The budget editor lives on the Budget vs actual tab. I can type each category's monthly
    budget, fill in suggestions from my last 3 months, or raise or lower everything by a
    percentage, then save. The activity history records exactly what changed.
- `gui/cash_page.py` (new), "Will I run out of cash?":
  - the answer first (the same words as the home screen)
  - the key numbers (runway, burn rate, safety cushion, when cash falls below it or runs out)
  - the forecast chart
  - the assumptions, always shown
  - the month-by-month table if I ask for it
- `gui/widgets.py`: a simple table and a chart viewer that shrinks charts to fit a small
  window.
- `app.py`: the two pages are built; the home screen's budget buttons open the Budget tab.
- 17 new window tests. 413 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **The layout check caught two more real problems** at the smallest window size: the
  budget editor's percentage row was too wide, and a label on the cash page was squeezed.
  The row was split in two and the labels shortened. The layout check now covers 15 screens,
  including the charts.
- **A wrong number in a test, from the agent.** The agent typed October's revenue for
  Riverbend from memory ($58,683) instead of looking it up. The app's $58,644 was right. The
  test now reads both months from the answer key (`expected_totals.json`), so it can't drift.
- **A test check that could never fail,** again from the agent. It was caught and replaced with
  a real one (the 12-month trend must start at Dec 2025, not Nov 2025).
- **Charts and window size:** a chart drawn before the window had its final size could come
  out too wide. In the real app the window is sized before any page opens, so this only
  affected a test script, and the check now measures after the window is sized.

**Decisions made and why:**
- **Summary first, details in tabs** (Brain Fry): the owner sees the few numbers that matter,
  and opens a tab only if they want more.
- **Charts are drawn only when their tab is opened,** after the page is on screen, so pages
  open instantly. The chart library takes about a second to load the first time.
- **The cash page reuses the home screen's wording,** so the two never disagree, and the
  assumptions are always shown (a spec requirement).
- **The budget editor shows the recent 3-month average next to each box,** so the owner can
  set realistic numbers without calculating anything.

## 2026-12-04 - Step 18: Attention, Share, and Activity history in the window

**What I asked the coding agent to do:** Build "What needs my attention?" (Feature 5),
"Share a report" (Feature 8), and the activity history in the window.

**What was built:**
- `gui/attention_page.py` (new):
  - A one-line summary first ("Open flags: 5 warnings, 1 info"), then each risk flag, most
    serious first.
  - "Open" on a flag shows what was found, why it matters, and what to consider.
  - I can mark it Reviewed - OK, Needs action, or Dismiss, with an optional note. Reviewed
    flags stay hidden until their numbers change, and checks that couldn't run are explained
    at the bottom.
- `gui/share_page.py` (new): the owner, lender, and investor reports, each explaining who it's
  for and what's inside, with "Make this report" (or all three) and "Open" buttons that show
  the report in the browser. Reports already made are listed too.
- `gui/activity_page.py` (new): everything CashPilot has changed, newest first, with a filter
  by kind of activity.
- `app.py`: the three pages are built, and reports open in the web browser.
- 17 new window tests. 430 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **A leftover in a test.** The agent accidentally left three meaningless lines in the layout
  check while writing it. It noticed before running the tests and removed them.
- **Nothing was cut off** at the smallest window size on any of the three new pages, including
  with a flag opened and right after making a report. The layout check now covers 18 screens.

**Decisions made and why:**
- **Flags start closed, with "Open" for the details** (Brain Fry): the owner sees the list and
  the levels at a glance, and reads the full explanation only for the ones they choose.
- **Reports open only when the owner clicks "Open",** rather than popping up browser windows
  by themselves.
- **The chart libraries load only when a report is made,** so the Share page opens instantly.
- **The report names and activity labels are copied** from `reports.py` and `main.py`, with
  tests that they match, so the window and the terminal always use the same words.

## 2026-12-04 - Step 19a: "Can I afford it?" and the Decision lab in the window

**What I asked the coding agent to do:** Start Step 19 (I typed "step 7"; the agent took it as
19, since Step 7 was finished on Dec 2). The agent split Step 19 in two because of the
file-count rule: 19a is the Decision lab (Feature 6), 19b is What if…? and Settings.

**What was built:**
- `gui/afford_page.py` (new), "Can I afford it?", usability fix #7:
  - **Quick check:** describe one purchase (cost, what it brings in or costs each month, how
    long it lasts, cash or loan). The answer comes first in plain words: "Yes, you can afford
    it", "Not comfortably: …", or "No: …". Then the numbers, "Is it worth it?" (payback, NPV,
    IRR), and the assumptions.
  - **Saved decisions:** every saved check or comparison, newest first.
- `gui/decision_lab.py` (new), the Advanced tabs, with the same math and wording as the
  terminal version:
  - **Compare options:** up to 4 purchases, hires, or loan paydowns, side by side, checked
    against my criteria and ranked by NPV.
  - **Raise money:** a bank loan, a line of credit, or equity, side by side, with a summary
    of each.
- `app.py`, `gui/widgets.py`: the page is built, and two checkbox and choice-button styles are
  set up once for every page.
- 13 new window tests. 443 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **TESTING.md scenario 2 matches exactly in the window:** the $250,000 loan is $5,190 a
  month with DSCR -12.01 and "Affordable: No"; equity keeps 88.9% with 9.1 months of runway.
  A test checks these numbers.
- **A hidden bug from Step 17.** Looking at the full test output (not just the last lines)
  showed stray "invalid command name … draw_chart" messages. A page that closed before its
  chart was drawn left a scheduled call behind. The money pages now cancel it when they
  close. The first fix wasn't complete (one message was left, from a chart drawn early); the
  agent found the cause and fixed it, and the test output is now clean.
- **The layout check got stronger and found an old problem.** It now measures checkboxes and
  choice buttons too, and found the Transactions page's "Remember this for future imports
  (save a rule)" cut off in a small window. It's now "Save a rule for future imports".
- **A test that expected too little.** A test expected "It pays for itself in 10 months." as
  a whole line, but the app adds a sentence after it. The test was fixed, not the app.

**Decisions made and why:**
- **The quick check answers the owner's real question first:** can I afford it without
  dropping below my safety cushion (and, for a loan, within my debt limits)? "Is it worth it?"
  (NPV, payback) comes second, because many purchases are needs, not investments.
- **The full Decision lab stays, under Advanced,** so nothing from Feature 6 was dropped. The
  simple version is for the coffee shop owner; the advanced one is for lenders and
  investors.
- **Every problem with the typed answers is listed at once,** so the owner fixes them in one
  go.

## 2026-12-04 - Step 19b: "What if…?" and Settings in the window (feature parity reached)

**What I asked the coding agent to do:** Build "What if…?" (Feature 7) and Settings (the rest
of Feature 1) in the window, the last core features missing there.

**What was built:**
- `gui/what_if_page.py` (new):
  - The current pace first, then three tabs.
  - **Preset scenarios:** one button each for the 8 presets (revenue -10/-20/-30%, largest
    customer leaves, rent +10%, payroll +15%, an emergency expense with its own amount box,
    interest rates +2 points).
  - **Build your own:** revenue %, up to three cost categories, a one-time cost, and a new
    monthly cost.
  - **Saved scenarios.**
  - Every result shows what changes, the current pace next to the scenario, a summary with
    its level (GOOD / WARNING / CRITICAL), any notes, the assumptions, and Save.
- `gui/settings_page.py` (new), four tabs:
  - **Business profile:** name, opening cash and its date, margin targets.
  - **Alerts & assumptions:** every threshold, showing which are my own, with "Use standard"
    to go back.
  - **Loans:** add or remove.
  - **Budget:** a link to the budget editor.
  - Everything is checked before saving and recorded in the activity history.
- `app.py`: both pages are built. All 8 core features now work in the window; only the
  monthly check-in (Step 20) is left.
- 17 new window tests. 460 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **TESTING.md's Brightpath numbers match in the window:** "Largest customer leaves" takes
  net cash flow from +$7,723 to -$19,277 a month, with 8.9 months of runway, below the cushion
  in Mar 2027, and out of cash in Aug 2027. Nimbus gets a clear "isn't available: it needs
  customer names" instead. Tests check both.
- **The layout check found two more problems at the smallest window size:**
  - The settings' names were squeezed by the "your own value" column, so that note moved to
    a small line under each name.
  - A long loan description squeezed its Remove button to nothing, so the button is now
    placed first.
  - Both fixed; the check now covers 26 screens.

**Decisions made and why:**
- **The level of a scenario follows the same rule as the terminal version** (running out of
  cash is critical; otherwise the runway and cushion levels), and a test checks they agree.
- **The type of business can't be changed in Settings,** because the categories and rules come
  from it. Changing it would leave transactions in categories the new type doesn't have.
- **Removing a loan asks first** (the default is Cancel), because the forecast changes when a
  loan's payments disappear.
- **The budget editor stays in one place** ("How am I doing?" → Budget vs actual); Settings
  links to it, rather than keeping a second copy.

## 2026-12-04 - Step 20a: The Monthly check-in

**What I asked the coding agent to do:** Start Step 20. The agent split it in two: 20a is the
Monthly check-in (usability fix #8, the last page); 20b is the launchers and the documents.

**What was built:**
- `cashpilot/insights.py`: `check_in()` turns the monthly routine into seven steps:
  - import
  - sort
  - see how the month went
  - compare with the budget
  - check the cash
  - deal with what needs attention
  - share a report if needed

  Each step is marked DONE, TO DO, LOOK, OPTIONAL, or LATER, worked out from the data only.
- `gui/check_in_page.py` (new): the checklist, with a progress line ("1 of 3 steps done", or
  "You're up to date for this month") and a button on every step that opens the right page.
- `app.py`: the check-in page is built, so every page in the window now works. The old "Not
  built yet" placeholder code was removed, like the leftover code in Step 12.
- Tests: 7 new check-in logic tests, and 4 new window tests (plus one that clicks every menu
  item and checks its page opens without an error). 471 tests pass in total.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **None found in this step.** The layout check (now 27 screens) passed the check-in first
  time, and the test output stayed clean.
- **Checked against the rest of the app:** Riverbend's check-in shows the 6 planted
  uncategorized rows and its 5 warnings, led by the same flag that tops "3 things to know".

**Decisions made and why:**
- **Statuses come from the data, never from which pages were clicked.** "Did you look at the
  forecast?" can't be known, so steps like that say LOOK (with the answer right there)
  instead of pretending to tick them off. A step is DONE only when the data shows it: nothing
  left to sort, nothing urgent open, a report made this month.
- **Sharing a report is OPTIONAL,** because not every owner reports to someone every month,
  so it doesn't count against being "up to date".
- **Sample data is never "out of date",** because it can't be updated.
- **The placeholder code was removed** now that every page exists, so there's no code that
  can never run. A new test opens every page instead.

## 2026-12-04 - Step 20b: Launchers, README, TESTING.md, and the memo for the windowed app

**What I asked the coding agent to do:** Finish Step 20: make the double-click launchers start
the windowed app, and update the documents for it.

**What was built:**
- **The launchers** (`Start CashPilot.command`, `Start CashPilot.bat`) start the windowed app.
  First they check that this Python can open windows (tkinter), and if not, they explain how to
  fix it or how to use the terminal version.
- **README.md:** the windowed app comes first:
  - setup with `python app.py`
  - "Try it in 2 minutes" with clicks instead of menu numbers
  - the import page and the bank column names it recognizes
  - 471 tests, the `gui/` folder in the project structure, and updated limitations
- **TESTING.md:** the three rubric scenarios were run again in the window, with every actual
  result quoted. The terminal results from Dec 3 are kept as their own section. There's a new
  list of 22 window screenshots to take.
- **The submission draft** (not in git):
  - The memo's trade-off now describes building the window after my professor's feedback.
  - The numbers are updated, and it's still under 800 words.
  - The AI Use Memo includes my requests and decisions about the window, and the problems we
    hit.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **All 21 scenario checks passed in the window,** with the same numbers as the answer key and
  the terminal run (e.g. Riverbend November revenue $41,138, -29.9%; Nimbus 5.0-month runway;
  the $250,000 loan at $5,190 a month; Brightpath losing Lumen → -$19,277 a month). No
  unexpected error happened (the error log was never created).
- **The agent's own script mistake.** While collecting results, its script read the P&L row for
  Repairs & Maintenance instead of the budget row (the name is on both tabs). It noticed the
  numbers didn't fit and re-read the budget row: $250 budget, $3,480 actual, +1292.0%.
- **A fresh clone from GitHub** passed all 471 tests after following the README setup exactly
  (a new virtual environment and `pip install -r requirements.txt`).
- **The launcher test touched my .venv.** The Mac launcher was tested on a copy that shared my
  `.venv`, so its first-run setup left its small "installed" marker file there. That's harmless
  (`.venv` isn't in git) and just means my launcher starts straight away.
- **The memo went over 800 words** after the new trade-off paragraph. Wording was tightened
  elsewhere (nothing required was removed) to 795.
- **A test run that looked slow, but wasn't.** One full run took 27 minutes by the clock, but
  unittest itself reported "Ran 471 tests in 32s … OK". The agent checked step by step
  (startup, imports, the window tests alone were all normal) and found the cause in the Mac's
  power log: the laptop kept going to sleep during the run, which pauses programs. Every run
  passed, and unittest's own timer, which ignores sleep, always showed about 31 seconds.

**Decisions made and why:**
- **The window is now the main way in,** with the terminal version kept for people who prefer
  typing. The README and launchers say so.
- **The rubric scenarios were re-run in the window, not just copied,** so the evidence matches
  what the professor will actually use. The terminal results stay as extra evidence.
- **The screenshots are now of the window,** because that's what the professor and an owner
  will see. Terminal screenshots aren't needed; their results are quoted instead.

## 2026-12-08 - Step 21a: An example of a good bank file on the Import page

**What I asked the coding agent to do:** I tried the app as a new user and worried it could
still be confusing. I asked: "Do you think it would be smart to show examples on the actual app
itself what the transactions and any other thing where you need to input data should actually
look like, so it will function correctly". The agent checked the app first: most typing boxes
already had "e.g." hints, but the Import page didn't show what a good file looks like until
after you picked one. I said yes to its plan. It was split like earlier steps: **21a** is the
Import page example; **21b** adds the missing "e.g." hints in the other forms.

**What was built:**
- **`cashpilot/importer.py`:** `example_rows()` gives the column names and first 8 rows of the
  sample coffee shop's file (date, description, amount, counterparty). `write_example_file()`
  saves them as a CSV file.
- **The Import page** (`gui/import_page.py`) has a new **"What your file should look like"**
  panel:
  - the example rows in a small table that looks like a spreadsheet (row numbers, column names
    in row 1, lines around the cells, amounts right-aligned)
  - four short rules: what every row needs; money in positive and money out negative (or
    Money in / Money out columns); the date and amount formats; and that the column names
    don't have to match
  - **Save an example file...**: a normal save dialog (Documents by default), then a green
    "Saved ... in ..." line
  - The panel is open when the business has no transactions yet, and closed (**Show example**)
    once it has some. It closes by itself after you choose a file, so the next step is in
    view.
- **Tests:** 3 importer tests and 5 window tests. The layout check now covers 28 screens and
  makes sure the table fits at the smallest window size. 479 tests pass.
- **README:** the import section describes the example and the save button.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **Two test mistakes, not app bugs.** One test compared the saved file's text, but Python
  changes Windows-style line endings when reading text, so it now compares the raw bytes. The
  other expected hidden widgets to disappear from the list of texts on screen; they're only
  hidden, not deleted, so it now checks whether the example is shown.
- **The width was measured, not guessed.** At the smallest window size the table is 524 pixels
  wide with 585 available, and the layout test now fails if it ever gets too wide.

**Decisions made and why:**
- **The example rows come from the sample coffee shop's file, not made-up rows,** so the
  example is never invented, always matches the samples, and is tested to import cleanly
  (8 rows, none skipped).
- **Only the columns most owners need** (date, description, amount, customer or vendor) are in
  the example. Account is optional and left out to keep it simple.
- **Open for new businesses, closed after that,** so it helps the first time without adding
  reading every month (the Brain Fry idea: don't add to the owner's load).

## 2026-12-08 - Step 21b: Typing examples on setup, "What if...?", and Settings

**What I asked the coding agent to do:** "start step 21b please", the second half of my
request to show what inputs should look like.

**What was built:**
- **The agent checked every typing box in the window first.** The ones most likely to go wrong
  without anyone noticing:
  - **interest rates:** someone could type 0.075 instead of 7.5, and every number after that
    would be wrong without any error
  - **"Change in revenue, %":** nothing said to type -10 for a drop
  - **the setup boxes**
  There were more boxes than fit in one step, so this was split again: **21b** covers setup,
  "What if...?" and Settings; **21c** covers "Can I afford it?" and the Decision lab.
- **Setup:** "1. Business name" now shows "e.g. Corner Cafe", and the balance's note says
  "e.g. 12500 or $12,500.00" (the same example as its error message).
- **"What if...?":**
  - Build your own: an example after each box ("-10 = 10% less; 5 = 5% more", "e.g. 8000 for
    a repair", "e.g. 1200 for a lease"), and a line for the cost categories ("15 means 15%
    more, -10 means 10% less").
  - The presets' intro says to type the emergency amount first (e.g. 10000).
- **Settings:**
  - Business profile: "$, e.g. 12500", "YYYY-MM-DD, e.g. 2026-11-30", "e.g. 65 means 65%".
  - Add a loan: an example after each box, using the sample coffee shop's real loan
    ("e.g. 7.5 means 7.5%", "e.g. 1202.28", "e.g. 25").
- **TESTING.md:** the new test count (482) and the stronger layout check.

**What I checked, tested, or changed myself:** _(fill in after testing)_

**Problems/bugs and fixes:**
- **A stronger layout check found two problems from Step 19b.** The agent noticed that a row
  that's too wide gets cut off at the edge of its box, while each button inside keeps its full
  size, so the old check couldn't see it. A new check looks for anything sticking out past the
  edge of a box. At the smallest window size it found:
  - the right-hand column of the "What if...?" preset buttons was 117 pixels past the edge
    (partly hidden), so the presets are now one per line
  - the Settings date hint was 66 pixels past the edge, so it's shorter now, and the
    explanation moved to a sentence under the boxes
  It also caught one of this step's own examples: the balance example next to its question
  didn't fit the narrow setup panel, so it moved into the sentence under the box. The check is
  now part of the layout test, which covers 29 screens (adding "Build your own").
- **A first attempt that checked whole boxes gave mostly false alarms** (wrapping text asks
  for more room than it needs), so the final check looks at the edges instead.

**Decisions made and why:**
- **Every example is tested by typing it.** The tests type each example (12500, $12,500.00,
  -10, the 7.5% loan) and check that it's accepted and gives the expected result, so an
  example can never show something the app rejects.
- **The examples show which way the numbers go** (minus for less, 7.5 for 7.5%), because a
  wrong sign or a rate typed as a decimal gives a wrong answer with no error message. Those
  are the mistakes an owner wouldn't notice.
- **The loan examples are the sample coffee shop's real loan,** not made-up numbers.
- **Alerts & assumptions has no new examples,** because every box there already holds its
  current value, which works as an example.

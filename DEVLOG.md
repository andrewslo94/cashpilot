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

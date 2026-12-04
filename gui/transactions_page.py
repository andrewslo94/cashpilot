"""
The Transactions page: every transaction and its category, in two tabs.

  1. "To sort": transactions the rules couldn't categorize, grouped by
     similar descriptions, biggest amounts first. The owner picks a group,
     chooses its category, and can save a rule so future ones are sorted
     automatically. If the rule's keyword would also reach other transactions,
     or miss part of the group, the owner sees exactly that before it's saved.
  2. "All transactions": a searchable table of every transaction, newest
     first. The owner selects one or more and changes their category, even
     ones already sorted (for example, when a rule guessed wrong), and can
     save a rule for future imports.

After each change the page is rebuilt with a short confirmation at the top
(no pop-up to close). The saving and the activity history are done by
cashpilot/categorizer.py, the same code the terminal version uses.
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from cashpilot import categorizer, insights
from cashpilot import ui_helpers as ui
from gui import widgets

GROUPS_SHOWN = 20            # uncategorized groups listed at once, biggest first
TABLE_ROWS = 14              # rows the "All transactions" table asks for (it shrinks to fit)
ALL_CATEGORIES = "All categories"

# The glossary entry that explains each category type ("What's this?").
TYPE_TERMS = {
    "revenue": "revenue",
    "cogs": "cogs",
    "operating_expense": "operating_expenses",
    "payroll": "operating_expenses",
    "tax": "operating_expenses",
    "capital_expenditure": "capex",
    "owner_draw": "owner_draw",
    "financing": "financing",
    "transfer": "transfer",
}

INTRO = ("Every transaction has a category, which decides where it counts: sales, costs, loan "
         "payments, and so on. Sort the ones CashPilot couldn't, and fix any that look wrong.")


# ---------------------------------------------------------------------------
# Small helpers (plain functions, so they're easy to test)
# ---------------------------------------------------------------------------

def category_label(category):
    """A category with its type in plain words, e.g. "Rent (operating expense)"."""
    return f"{category['name']} ({categorizer.TYPE_LABELS[category['type']]})"


def group_amount_text(group):
    """A group's money, e.g. "out $293.50" or "in $480.00"."""
    parts = []
    if group["money_in"]:
        parts.append(f"in {ui.format_money(group['money_in'], cents=True)}")
    if group["money_out"]:
        parts.append(f"out {ui.format_money(group['money_out'], cents=True)}")
    return ", ".join(parts)


def reach_text(keyword, reach):
    """
    Explain what a rule's keyword would match, for when it isn't exactly the
    transactions the owner chose (see categorizer.keyword_reach).
    """
    chosen, matched = reach["chosen"], reach["matched"]
    if matched == chosen:
        what = "the transaction" if chosen == 1 else f"all {chosen} transactions"
        lines = [f"\"{keyword}\" matches {what} you chose."]
    else:
        lines = [f"\"{keyword}\" matches only {matched} of the {chosen} transactions you chose. "
                 "They all get the category now, but future ones like the others won't."]
    if reach["others"]:
        examples = ", ".join(sorted({t["description"] for t in reach["others"]})[:3])
        lines.append(f"It would also sort "
                     f"{insights.plural(len(reach['others']), 'other uncategorized transaction')} "
                     f"into this category, such as: {examples}.")
    if reach["already"]:
        has = "has" if reach["already"] == 1 else "have"
        lines.append(f"It also matches {insights.plural(reach['already'], 'transaction')} that "
                     f"already {has} a category. Those won't change, but future imports will "
                     "use your rule for transactions like them.")
    lines.append("Save the rule anyway?")
    return "\n\n".join(lines)


def matches_search(transaction, words):
    """True if the search words appear in the description or the customer/vendor name."""
    return (words in transaction["description"].upper()
            or words in transaction["counterparty"].upper())


def style_tables(widget):
    """The look of tables, tabs, and checkboxes on this page (the "clam" defaults are small)."""
    style = ttk.Style(widget)
    row_height = tkfont.nametofont(widgets.BODY).metrics("linespace") + 8
    style.configure("Treeview", font=widgets.BODY, rowheight=row_height,
                    background=widgets.SURFACE, fieldbackground=widgets.SURFACE)
    style.configure("Treeview.Heading", font=widgets.SMALL_BOLD)
    style.map("Treeview", background=[("selected", widgets.ACCENT)],
              foreground=[("selected", "white")])
    style.configure("TNotebook", background=widgets.BACKGROUND)
    style.configure("TNotebook.Tab", font=widgets.BODY, padding=(14, 6))
    style.configure("Panel.TCheckbutton", background=widgets.SURFACE, font=widgets.BODY)


def make_table(parent, columns, height):
    """A table (ttk.Treeview) with a scrollbar. `columns` is a list of (key, heading, width)."""
    frame = tk.Frame(parent, background=widgets.SURFACE)
    table = ttk.Treeview(frame, columns=[key for key, _heading, _width in columns],
                         show="headings", height=height, selectmode="extended")
    for key, heading, width in columns:
        table.heading(key, text=heading, anchor="w" if key != "amount" else "e")
        table.column(key, width=width, anchor="e" if key == "amount" else "w",
                     stretch=key == "description")
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    return frame, table


class TransactionsPage(tk.Frame):
    """Sort uncategorized transactions, and change any transaction's category."""

    def __init__(self, parent, app, data, message=None, tab=None, search=""):
        super().__init__(parent, background=widgets.BACKGROUND, padx=28, pady=20)
        self.app = app
        self.data = data
        self.transactions = data["transactions"]
        self.categories = categorizer.pickable_categories(data["template"])
        self.labels = [category_label(category) for category in self.categories]
        style_tables(self)

        title = tk.Frame(self, background=widgets.BACKGROUND)
        title.pack(fill="x")
        tk.Label(title, text="Transactions", font=widgets.TITLE, background=widgets.BACKGROUND,
                 foreground=widgets.TEXT).pack(side="left")
        widgets.help_button(title, ["category", "uncategorized", "rule"], app.show_info).pack(
            side="left", padx=12)
        widgets.text(self, INTRO, color=widgets.MUTED, pady=(2, 8))
        if message:
            line = tk.Frame(self, background=widgets.BACKGROUND)
            line.pack(fill="x", pady=(0, 8))
            tk.Label(line, text="DONE", font=widgets.SMALL_BOLD, foreground="white",
                     background=widgets.LEVELS["good"][1], padx=6, pady=1).pack(
                side="left", anchor="n", padx=(0, 8))
            widgets.WrapLabel(line, text=message, font=widgets.BOLD).pack(side="left", fill="x",
                                                                         expand=True)
        if not self.transactions:
            widgets.text(self, "No transactions yet. Import a bank file first.", font=widgets.BOLD,
                         pady=(8, 8))
            ttk.Button(self, text="Import a bank file", style="Primary.TButton",
                       command=lambda: app.go_to("import")).pack(anchor="w")
            return

        self.groups = categorizer.group_uncategorized(self.transactions)
        waiting = sum(len(group["transactions"]) for group in self.groups)
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)
        sort_tab = tk.Frame(self.notebook, background=widgets.SURFACE, padx=16, pady=14)
        all_tab = tk.Frame(self.notebook, background=widgets.SURFACE, padx=16, pady=14)
        self.notebook.add(sort_tab, text=f"To sort ({waiting:,})")
        self.notebook.add(all_tab, text=f"All transactions ({len(self.transactions):,})")
        self.build_sort_tab(sort_tab)
        self.build_all_tab(all_tab, search)
        if tab == "all" or (tab is None and not self.groups):
            self.notebook.select(1)

    def chosen_category(self, label):
        """The category name for a drop-down's text, or None if nothing is chosen."""
        return self.categories[self.labels.index(label)]["name"] if label in self.labels else None

    def category_help(self, label):
        """Explain categories, and the chosen category's type if there is one."""
        terms = ["category"]
        if label in self.labels:
            type_name = self.categories[self.labels.index(label)]["type"]
            if type_name in TYPE_TERMS:
                terms.append(TYPE_TERMS[type_name])
        self.app.show_info("What's this?", widgets.help_text(terms))

    def check_rule(self, keyword, chosen):
        """
        Check a rule's keyword before saving it. Returns the cleaned keyword,
        None to go on without a rule, or False if the owner cancelled.
        """
        keyword = categorizer.clean_keyword(keyword)
        problem = categorizer.keyword_problem(keyword)
        if problem:
            self.app.show_error("Please check the keyword", problem)
            return False
        reach = categorizer.keyword_reach(keyword, chosen, self.transactions)
        if reach["exact"]:
            return keyword
        answer = self.app.ask_choice("Check this rule", reach_text(keyword, reach),
                                     [("rule", "Save the rule"),
                                      ("no_rule", "Go on without a rule")])
        if answer is None:
            return False
        return keyword if answer == "rule" else None

    # --- Tab 1: To sort ----------------------------------------------------------

    def build_sort_tab(self, tab):
        if not self.groups:
            line = tk.Frame(tab, background=widgets.SURFACE)
            line.pack(fill="x")
            widgets.badge(line, "good").pack(side="left", anchor="n", padx=(0, 8))
            widgets.WrapLabel(line, text="Every transaction has a category. Nothing to sort.",
                              font=widgets.BOLD).pack(side="left", fill="x", expand=True)
            widgets.text(tab, "New imports are sorted by your rules automatically. Anything they "
                              "can't sort shows up here.", color=widgets.MUTED, pady=(6, 0))
            return
        waiting = sum(len(group["transactions"]) for group in self.groups)
        widgets.text(tab, f"{insights.plural(waiting, 'transaction')} in "
                          f"{insights.plural(len(self.groups), 'group')} need a category. "
                          "Similar descriptions are grouped, biggest amounts first.",
                     pady=(0, 8))
        columns = tk.Frame(tab, background=widgets.SURFACE)
        columns.pack(fill="both", expand=True)
        left = tk.Frame(columns, background=widgets.SURFACE)
        left.pack(side="left", fill="y")
        self.group_list = tk.Listbox(left, width=30, font=widgets.BODY, activestyle="none",
                                     exportselection=False, highlightthickness=1,
                                     highlightbackground=widgets.BORDER, relief="flat",
                                     selectbackground=widgets.ACCENT)
        for group in self.groups[:GROUPS_SHOWN]:
            count = len(group["transactions"])
            self.group_list.insert("end", f"{group['key']} ({count})")
        if len(self.groups) > GROUPS_SHOWN:
            widgets.text(left, f"...and {len(self.groups) - GROUPS_SHOWN} smaller groups, shown "
                               "as you sort these.", font=widgets.SMALL, color=widgets.MUTED)
        self.group_list.pack(fill="both", expand=True)
        self.group_list.bind("<<ListboxSelect>>", lambda event: self.select_group(
            self.group_list.curselection()[0] if self.group_list.curselection() else 0))
        self.group_area = tk.Frame(columns, background=widgets.SURFACE, padx=16)
        self.group_area.pack(side="left", fill="both", expand=True)
        self.select_group(0)

    def select_group(self, index):
        """Show one group: its transactions, the category choice, and the rule."""
        self.group_index = index
        self.group_list.selection_clear(0, "end")
        self.group_list.selection_set(index)
        for child in self.group_area.winfo_children():
            child.destroy()
        group = self.groups[index]
        area = self.group_area
        count = len(group["transactions"])

        # The bottom part first, so the table above it shrinks in a small window.
        bottom = tk.Frame(area, background=widgets.SURFACE)
        bottom.pack(side="bottom", fill="x")
        widgets.text(bottom, "Which category fits these?", font=widgets.BOLD, pady=(10, 2))
        pick = tk.Frame(bottom, background=widgets.SURFACE)
        pick.pack(fill="x")
        self.sort_category = tk.StringVar()
        ttk.Combobox(pick, textvariable=self.sort_category, state="readonly", font=widgets.BODY,
                     width=34, values=self.labels).pack(side="left")
        ttk.Button(pick, text="What's this?", style="Help.TButton",
                   command=lambda: self.category_help(self.sort_category.get())).pack(
            side="left", padx=8)
        self.save_rule = tk.BooleanVar(value=True)
        ttk.Checkbutton(bottom, style="Panel.TCheckbutton", variable=self.save_rule,
                        text="Remember this for future imports (save a rule)").pack(
            anchor="w", pady=(10, 2))
        keyword_line = tk.Frame(bottom, background=widgets.SURFACE)
        keyword_line.pack(fill="x")
        tk.Label(keyword_line, text="Keyword:", font=widgets.BODY, background=widgets.SURFACE,
                 foreground=widgets.TEXT).pack(side="left")
        self.rule_keyword = tk.StringVar(value=group["key"])
        ttk.Entry(keyword_line, textvariable=self.rule_keyword, font=widgets.BODY,
                  width=24).pack(side="left", padx=8)
        widgets.text(bottom, "Future transactions with a word starting with this keyword get "
                             "this category.", font=widgets.SMALL, color=widgets.MUTED)
        ttk.Button(bottom, text=f"Sort {insights.plural(count, 'transaction')}",
                   style="Primary.TButton", command=self.sort_group).pack(anchor="w",
                                                                         pady=(10, 0))

        widgets.text(area, group["key"], font=widgets.HEADING)
        widgets.text(area, f"{insights.plural(count, 'transaction')}, {group_amount_text(group)}, "
                           f"{group['first_date']} to {group['last_date']}", color=widgets.MUTED,
                     pady=(0, 6))
        frame, table = make_table(area, [("date", "Date", 100), ("description", "Description", 220),
                                         ("amount", "Amount", 110)], height=min(count, 5))
        frame.pack(fill="both", expand=True)
        for number, transaction in enumerate(group["transactions"]):
            table.insert("", "end", iid=str(number), values=(
                transaction["date"], transaction["description"],
                ui.format_money(transaction["amount"], cents=True)))

    def sort_group(self):
        """Give the chosen group its category, with or without a rule."""
        category = self.chosen_category(self.sort_category.get())
        if category is None:
            self.app.show_error("Choose a category",
                                "Choose which category fits these transactions first.")
            return
        group = self.groups[self.group_index]
        keyword = None
        if self.save_rule.get():
            keyword = self.check_rule(self.rule_keyword.get(), group["transactions"])
            if keyword is False:
                return
        folder, template = self.data["folder"], self.data["template"]
        if keyword:
            count = categorizer.create_rule(folder, keyword, category, template)
            # A keyword that misses part of the group: the rest still get the category now.
            count += categorizer.assign_group(folder, group["key"], category, template)
            message = (f"Sorted {insights.plural(count, 'transaction')} into {category}. Rule "
                       f"saved: future transactions with \"{keyword}\" get this category too.")
        else:
            count = categorizer.assign_group(folder, group["key"], category, template)
            message = (f"Sorted {insights.plural(count, 'transaction')} into {category}. "
                       "No rule was saved.")
        self.app.show_page("transactions", message=message, tab="sort")

    # --- Tab 2: All transactions ----------------------------------------------------

    def build_all_tab(self, tab, search):
        filters = tk.Frame(tab, background=widgets.SURFACE)
        filters.pack(fill="x", pady=(0, 8))
        tk.Label(filters, text="Search:", font=widgets.BODY, background=widgets.SURFACE,
                 foreground=widgets.TEXT).pack(side="left")
        self.search = tk.StringVar(value=search)
        ttk.Entry(filters, textvariable=self.search, font=widgets.BODY, width=16).pack(
            side="left", padx=(6, 14))
        tk.Label(filters, text="Category:", font=widgets.BODY, background=widgets.SURFACE,
                 foreground=widgets.TEXT).pack(side="left")
        present = sorted({transaction["category"] for transaction in self.transactions})
        self.filter_category = tk.StringVar(value=ALL_CATEGORIES)
        ttk.Combobox(filters, textvariable=self.filter_category, state="readonly",
                     font=widgets.BODY, width=20, values=[ALL_CATEGORIES] + present).pack(
            side="left", padx=6)

        # The bottom part first, so the table above it shrinks in a small window.
        bottom = tk.Frame(tab, background=widgets.SURFACE)
        bottom.pack(side="bottom", fill="x", pady=(6, 0))
        self.showing = tk.Label(bottom, font=widgets.SMALL, background=widgets.SURFACE,
                                foreground=widgets.MUTED, anchor="w")
        self.showing.pack(fill="x", pady=(0, 8))
        change = tk.Frame(bottom, background=widgets.SURFACE)
        change.pack(fill="x")
        tk.Label(change, text="Change selected to:", font=widgets.BODY,
                 background=widgets.SURFACE, foreground=widgets.TEXT).pack(side="left")
        self.new_category = tk.StringVar()
        ttk.Combobox(change, textvariable=self.new_category, state="readonly", font=widgets.BODY,
                     width=24, values=self.labels).pack(side="left", padx=6)
        ttk.Button(change, text="Change category", style="Primary.TButton",
                   command=self.change_selected).pack(side="left", padx=(4, 0))
        rule = tk.Frame(bottom, background=widgets.SURFACE)
        rule.pack(fill="x", pady=(8, 0))
        self.change_rule = tk.BooleanVar(value=False)
        ttk.Checkbutton(rule, style="Panel.TCheckbutton", variable=self.change_rule,
                        text="Also save a rule for future imports. Keyword:").pack(side="left")
        self.change_keyword = tk.StringVar()
        ttk.Entry(rule, textvariable=self.change_keyword, font=widgets.BODY, width=22).pack(
            side="left", padx=6)
        widgets.text(bottom, "Tip: hold Shift, or Command (Ctrl on Windows), to select several "
                             "rows.", font=widgets.SMALL, color=widgets.MUTED, pady=(6, 0))

        frame, self.table = make_table(tab, [("date", "Date", 100),
                                             ("description", "Description", 260),
                                             ("amount", "Amount", 110),
                                             ("category", "Category", 190)], height=TABLE_ROWS)
        frame.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", lambda event: self.suggest_keyword())
        self.search.trace_add("write", lambda *_args: self.fill_table())
        self.filter_category.trace_add("write", lambda *_args: self.fill_table())
        self.fill_table()

    def fill_table(self):
        """Show the transactions that match the search and category, newest first."""
        words = self.search.get().strip().upper()
        category = self.filter_category.get()
        self.table.delete(*self.table.get_children())
        shown = 0
        for index in range(len(self.transactions) - 1, -1, -1):
            transaction = self.transactions[index]
            if words and not matches_search(transaction, words):
                continue
            if category != ALL_CATEGORIES and transaction["category"] != category:
                continue
            self.table.insert("", "end", iid=str(index), values=(
                transaction["date"], transaction["description"],
                ui.format_money(transaction["amount"], cents=True), transaction["category"]))
            shown += 1
        self.showing.configure(text=f"Showing {shown:,} of {len(self.transactions):,}")

    def selected(self):
        """The transactions selected in the table."""
        return [self.transactions[int(iid)] for iid in self.table.selection()]

    def suggest_keyword(self):
        """Suggest a rule keyword from the first selected transaction's description."""
        chosen = self.selected()
        if chosen:
            self.change_keyword.set(categorizer.group_key(chosen[0]["description"]))

    def change_selected(self):
        """Change the selected transactions' category (and maybe save a rule)."""
        chosen = self.selected()
        if not chosen:
            self.app.show_error("Select transactions first",
                                "Click one or more transactions in the table, then choose a "
                                "category.")
            return
        category = self.chosen_category(self.new_category.get())
        if category is None:
            self.app.show_error("Choose a category", "Choose the new category first.")
            return
        keyword = None
        if self.change_rule.get():
            keyword = self.check_rule(self.change_keyword.get(), chosen)
            if keyword is False:
                return
        folder, template = self.data["folder"], self.data["template"]
        keys = [categorizer.transaction_key(transaction) for transaction in chosen]
        count = categorizer.change_category(folder, keys, category, template)
        if count:
            message = f"Changed {insights.plural(count, 'transaction')} to {category}."
        else:
            message = f"Nothing to change: already in {category}."
        if keyword:
            extra = categorizer.create_rule(folder, keyword, category, template)
            message += f" Rule saved for \"{keyword}\""
            if extra:
                message += (f"; it also sorted "
                            f"{insights.plural(extra, 'uncategorized transaction')}")
            message += "."
        self.app.show_page("transactions", message=message, tab="all",
                           search=self.search.get())

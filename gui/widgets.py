"""
Shared building blocks for CashPilot's windows: colors, fonts, text that
wraps, a scrolling page, level badges, the "What's this?" button, and a
simple choice dialog.

tkinter is Python's built-in toolkit for windows (no extra package needed).
"ttk" is its set of themed widgets (buttons, entry boxes, drop-down lists).
We use the "clam" theme because it looks the same on Mac and Windows and
lets us choose our own colors.
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from cashpilot import glossary

# ---------------------------------------------------------------------------
# Colors. Every level color has white text with enough contrast to read
# easily, and a level is always shown with a word too (never color alone),
# so colorblind owners can read it.
# ---------------------------------------------------------------------------

BACKGROUND = "#F3F4F6"     # the page behind the cards
SURFACE = "#FFFFFF"        # cards and panels
SIDEBAR = "#1F2A37"        # the dark menu on the left
SIDEBAR_HOVER = "#374151"
SIDEBAR_CURRENT = "#2563EB"
TEXT = "#111827"
MUTED = "#4B5563"          # secondary text (still easy to read on white)
ACCENT = "#1D4ED8"
BORDER = "#D1D5DB"

# level: (word shown on the badge, color)
LEVELS = {
    "critical": ("CRITICAL", "#B91C1C"),
    "warning": ("WARNING", "#B45309"),
    "info": ("INFO", "#1D4ED8"),
    "good": ("GOOD", "#15803D"),
    "none": ("NO DATA YET", "#6B7280"),
}

# Font names used by every window (made in setup_style()).
TITLE = "CashPilotTitle"
HEADING = "CashPilotHeading"
BODY = "CashPilotBody"
BOLD = "CashPilotBold"
SMALL = "CashPilotSmall"
SMALL_BOLD = "CashPilotSmallBold"


# ---------------------------------------------------------------------------
# Setting up the look of the app
# ---------------------------------------------------------------------------

def setup_style(root):
    """Create the fonts and button styles. Call once, right after making the window."""
    windowing = root.tk.call("tk", "windowingsystem")      # "aqua" = Mac, "win32" = Windows
    base = 13 if windowing == "aqua" else 11
    family = tkfont.nametofont("TkDefaultFont").actual("family")
    tkfont.nametofont("TkDefaultFont").configure(size=base)
    # Keep the font objects on the window; Python would delete them otherwise.
    root.cashpilot_fonts = [
        tkfont.Font(root, name=TITLE, family=family, size=base + 9, weight="bold"),
        tkfont.Font(root, name=HEADING, family=family, size=base + 3, weight="bold"),
        tkfont.Font(root, name=BODY, family=family, size=base),
        tkfont.Font(root, name=BOLD, family=family, size=base, weight="bold"),
        tkfont.Font(root, name=SMALL, family=family, size=base - 2),
        tkfont.Font(root, name=SMALL_BOLD, family=family, size=base - 2, weight="bold"),
    ]
    root.configure(background=BACKGROUND)
    root.option_add("*TCombobox*Listbox.font", BODY)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TButton", font=BODY, padding=(12, 6), background=SURFACE,
                    bordercolor=BORDER)
    style.map("TButton", background=[("active", "#E5E7EB")])
    style.configure("Primary.TButton", font=BOLD, foreground="white", background=ACCENT,
                    bordercolor=ACCENT)
    style.map("Primary.TButton", background=[("active", "#1E40AF")])
    style.configure("Help.TButton", font=SMALL, foreground=ACCENT, padding=(8, 3))
    for name, color in (("Sidebar.TButton", SIDEBAR), ("Current.Sidebar.TButton", SIDEBAR_CURRENT)):
        style.configure(name, font=BODY, foreground="white", background=color, borderwidth=0,
                        anchor="w", padding=(18, 9), focuscolor=color)
    style.map("Sidebar.TButton", background=[("active", SIDEBAR_HOVER)])
    style.map("Current.Sidebar.TButton", background=[("active", SIDEBAR_CURRENT)])
    style.configure("TEntry", padding=6)
    style.configure("TCombobox", padding=6)
    root.bind_all("<MouseWheel>", scroll_with_wheel, add="+")
    root.bind_all("<Button-4>", scroll_with_wheel, add="+")    # Linux wheel up
    root.bind_all("<Button-5>", scroll_with_wheel, add="+")    # Linux wheel down


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

class WrapLabel(tk.Label):
    """A label whose text wraps to fit the space it's given."""

    def __init__(self, parent, text="", font=BODY, color=TEXT, **options):
        self.wrap_width = options.pop("wraplength", 400)
        super().__init__(parent, text=text, font=font, foreground=color,
                         background=parent.cget("background"), justify="left", anchor="w",
                         wraplength=self.wrap_width, **options)
        self.bind("<Configure>", self.fit_width)

    def fit_width(self, event):
        """
        Wrap the text at the label's current width. Only change it when the
        width really changed: changing it causes another resize event, so
        doing it every time would loop forever.
        """
        width = max(event.width - 4, 80)
        if width != self.wrap_width:
            self.wrap_width = width
            self.configure(wraplength=width)


def text(parent, content, font=BODY, color=TEXT, **pack_options):
    """Add a wrapping line of text to `parent` (packed full width) and return it."""
    label = WrapLabel(parent, text=content, font=font, color=color)
    label.pack(fill="x", anchor="w", **pack_options)
    return label


def badge(parent, level):
    """A small colored tag with the level's word, e.g. WARNING."""
    word, color = LEVELS[level]
    return tk.Label(parent, text=word, font=SMALL_BOLD, foreground="white", background=color,
                    padx=6, pady=1)


def panel(parent, padding=16):
    """A white box with a thin border, for grouping things on a page."""
    return tk.Frame(parent, background=SURFACE, highlightbackground=BORDER,
                    highlightthickness=1, padx=padding, pady=padding)


# ---------------------------------------------------------------------------
# A page that scrolls when it's taller than the window
# ---------------------------------------------------------------------------

class ScrollableFrame(tk.Frame):
    """
    A frame with a vertical scrollbar. Put the page's content in `.inner`.
    The mouse wheel or trackpad scrolls whichever scrolling page is under
    the pointer (see scroll_with_wheel below).
    """

    def __init__(self, parent, background=BACKGROUND):
        super().__init__(parent, background=background)
        self.canvas = tk.Canvas(self, background=background, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, background=background)
        window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        # Keep the scrolling area the size of the content, and the content as wide as the page.
        self.inner.bind("<Configure>", lambda event: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(
            window, width=event.width))


def scroll_with_wheel(event):
    """Scroll the scrolling page under the mouse pointer, if there is one."""
    try:
        widget = event.widget.winfo_containing(event.x_root, event.y_root)
    except (KeyError, AttributeError, tk.TclError):
        return
    while widget is not None and not isinstance(widget, ScrollableFrame):
        widget = widget.master
    if widget is None or widget.canvas.yview() == (0.0, 1.0):    # nothing to scroll
        return
    if event.num == 4:
        steps = -1
    elif event.num == 5:
        steps = 1
    elif widget.tk.call("tk", "windowingsystem") == "aqua":
        steps = -event.delta                    # a Mac sends small steps
    else:
        steps = -1 if event.delta > 0 else 1    # Windows sends multiples of 120
    widget.canvas.yview_scroll(steps, "units")


# ---------------------------------------------------------------------------
# Help and dialogs
# ---------------------------------------------------------------------------

def help_text(keys):
    """The glossary entries for some terms, ready to show in a message box."""
    return "\n\n".join(f"{glossary.entry(key)['term']}\n{glossary.explain(key)}" for key in keys)


def help_button(parent, keys, show_info):
    """A "What's this?" button that explains the given glossary terms."""
    return ttk.Button(parent, text="What's this?", style="Help.TButton",
                      command=lambda: show_info("What's this?", help_text(keys)))


def choose(parent, title, message, options):
    """
    Ask the owner to pick one of several buttons. `options` is a list of
    (key, button text). Returns the chosen key, or None for Cancel.
    """
    dialog = tk.Toplevel(parent, background=SURFACE)
    dialog.title(title)
    dialog.transient(parent)
    dialog.resizable(False, False)
    chosen = {"key": None}

    def pick(key):
        chosen["key"] = key
        dialog.destroy()

    body = tk.Frame(dialog, background=SURFACE, padx=24, pady=20)
    body.pack(fill="both", expand=True)
    tk.Label(body, text=message, font=BODY, background=SURFACE, foreground=TEXT,
             wraplength=440, justify="left").pack(anchor="w")
    buttons = tk.Frame(body, background=SURFACE)
    buttons.pack(anchor="e", pady=(18, 0))
    for key, label in options:
        ttk.Button(buttons, text=label, command=lambda key=key: pick(key)).pack(side="left",
                                                                                padx=(0, 8))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="left")
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()          # the owner must answer before using the main window
    dialog.wait_window()
    return chosen["key"]

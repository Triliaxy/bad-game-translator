"""Shared Tk presentation for the wizard and its modal windows."""
import tkinter as tk
from tkinter import font, ttk


NAVY, MINT = "#19213b", "#7df2ce"
BG, CARD, LINE = "#f3f5fa", "#ffffff", "#dce1ec"
INK, SOFT = "#19213b", "#52607a"
ACCENT, PALE = "#4844c5", "#eeedff"
GREEN, SEA = "#086553", "#e2f7f1"
AMBER, SAND, ERROR = "#8c460c", "#fff3de", "#ac293c"


def install_style(root):
    root.option_add("*Font", "{Segoe UI} 10")
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", CARD)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), background=CARD, foreground=INK)
    for name, bg, fg, hover, border in [
        ("TButton", PALE, ACCENT, "#e1dfff", PALE),
        ("Go", ACCENT, CARD, "#3734a5", ACCENT),
        ("Dark", NAVY, "#e0e5f4", "#313b5c", NAVY),
        ("Mint", MINT, INK, "#a9f6df", MINT),
        ("Plain", CARD, SOFT, BG, CARD),
        ("Choice", CARD, INK, BG, "#c7cfdf"),
        ("Selected", PALE, "#3933ac", "#e4e3ff", ACCENT),
        ("Done", CARD, GREEN, SEA, CARD),
        ("Demo", CARD, GREEN, "#f5fffb", "#a9dcd0"),
        ("Remove", CARD, ERROR, "#fff0f2", CARD),
    ]:
        key = name if name == "TButton" else name + ".TButton"
        compact = name in ("Dark", "Mint", "Done", "Plain", "Remove")
        style.configure(key, background=bg, foreground=fg, anchor="center", width=0,
                        padding=(10, 5) if compact else (10, 7), relief="solid", borderwidth=1,
                        font=("Segoe UI", 10, "bold"), focusthickness=1,
                        focuscolor=CARD if bg in (NAVY, ACCENT) else INK)
        fill = [("disabled", "#e5e9f2"), ("pressed", hover), ("active", hover), ("!disabled", bg)]
        style.map(key, background=fill, lightcolor=fill, darkcolor=fill,
                  bordercolor=[("disabled", LINE), ("focus", MINT if bg == NAVY else INK),
                               ("active", hover if bg == border else border), ("!disabled", border)],
                  foreground=[("disabled", "#65718a"), ("!disabled", fg)])
    for name in ("TCombobox", "TEntry", "TSpinbox"):
        style.configure(name, padding=7, bordercolor="#b6c1d5", lightcolor=CARD, darkcolor=CARD,
                        arrowsize=14, arrowcolor=SOFT, fieldbackground=CARD)
        style.map(name, fieldbackground=[("disabled", BG), ("readonly", CARD)],
                  bordercolor=[("focus", ACCENT), ("active", SOFT)],
                  selectbackground=[("readonly", "focus", PALE), ("readonly", CARD)],
                  selectforeground=[("readonly", INK)])
    style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=LINE, bordercolor=LINE,
                    borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT, thickness=10)
    style.configure("TScrollbar", background="#c6cede", troughcolor=BG, borderwidth=0,
                    arrowcolor=SOFT, arrowsize=13, gripcount=0)
    style.map("TScrollbar", background=[("active", "#a1afc8")])
    style.configure("Treeview", rowheight=font.Font(root, font=("Segoe UI", 10)).metrics("linespace")+12,
                    fieldbackground=CARD, bordercolor=LINE, borderwidth=1)
    style.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", CARD)],
              bordercolor=[("focus", ACCENT)])
    style.configure("Treeview.Heading", foreground=SOFT, background=BG, padding=6,
                    bordercolor=LINE, lightcolor=BG, darkcolor=BG,
                    font=("Segoe UI", 10, "bold"))


# Original pixel art. All three are decorative, with separate text labels and native buttons.
ART = {
    "folder": (
        "..................",
        "..######..........",
        ".#yyyyyy#.........",
        ".#ywwwwyy########.",
        ".#yyyyyyyyyyyyyy#.",
        ".#y###########yy#.",
        ".#o#wwwwwwwww#oo#.",
        ".#o##############.",
        ".##yyyyyyyyyyyyyy#",
        ".##ywwwwwwwwwwwwy#",
        ".##yyyyyyy##yyyyy#",
        ".##yyyyyy####yyyy#",
        ".##yyyyyyy##yyyyy#",
        ".##oooooooooooooo#",
        "..###############.",
        "..................",
    ),
    "files": (
        ".....########.....",
        "....#wwwwwwwp#....",
        "....#wwwwwww#p#...",
        "..###wwwwwww##p#..",
        ".#pp#wwwwwww####..",
        ".#pp#wwwwwwwwww#..",
        ".#pp#ww######ww#..",
        ".#pp#wwwwwwwwww#..",
        ".#pp#ww####wwww#..",
        ".#pp#wwwwwwwwww#..",
        ".#pp#ww######ww#..",
        ".#pp#wwwwwwwwww#..",
        ".#pp############..",
        ".#pppppppppp#.....",
        "..##########......",
        "..................",
    ),
    "bot": (
        "........##........",
        ".......#yy#.......",
        "........##........",
        "...############...",
        "..#pppppppppppp#..",
        "..#pwwwwwwwwwwp#..",
        "###p##########p###",
        "#p#p##mm##mm##p#p#",
        "#p#p##mm##mm##p#p#",
        "###p##########p###",
        "..#pppppppppppp#..",
        "...####wwww####...",
        ".....#ppyypp#.....",
        ".....########.....",
        ".....##....##.....",
        "..................",
    )
}


def pixel_icon(parent, name, scale):
    palette = dict(y="#ffce61", o="#f89947", p="#9794ff", w=CARD, m=MINT)
    palette["#"] = INK
    rows = ART[name]
    image = tk.PhotoImage(master=parent, width=len(rows[0]), height=len(rows))
    for y, row in enumerate(rows):
        for x, pixel in enumerate(row):
            if pixel in palette:
                image.put(palette[pixel], (x, y))
    return image.zoom(scale)


def artwork(parent, name, scale=3):
    image = pixel_icon(parent, name, scale)
    label = tk.Label(parent, bg=parent["bg"], image=image, borderwidth=0)
    label.image = image
    return label


def wrap(event):
    label = event.widget
    width = max(40, event.width-6)
    if int(label["wraplength"]) != width:
        label.configure(wraplength=width)


class ScrollArea(tk.Frame):
    """Keep the viewport and keyboard focus together, also in short dialogs."""

    def __init__(self, parent, *, bg=BG, pad=24, max_width=1140):
        super().__init__(parent, bg=bg)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, width=1, height=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.bar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self.scrollbar)
        self.inner = tk.Frame(self.canvas, bg=bg, padx=pad, pady=14)
        self.window = self.canvas.create_window(0, 0, window=self.inner, anchor="n")
        self.max_width = max_width
        self.inner.bind("<Configure>", self.update_region)
        self.canvas.bind("<Configure>", self.resize)
        parent.bind("<MouseWheel>", self.wheel, add="+")
        parent.bind("<FocusIn>", self.reveal, add="+")
        for key, direction in (("Prior", -1), ("Next", 1)):
            parent.bind("<"+key+">", lambda e, d=direction: self.scroll(e, d, "pages"), add="+")

    def update_region(self, _):
        # A centered page can start far to the right on a wide monitor. Keep the
        # horizontal origin fixed when restoring the window to a smaller size.
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), self.inner.winfo_height()))

    def resize(self, event):
        self.canvas.coords(self.window, event.width//2, 0)
        self.canvas.itemconfigure(self.window, width=min(event.width, self.max_width))
        self.update_region(event)

    def scrollbar(self, first, last):
        self.bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.bar.grid_remove()
        else:
            self.bar.grid()

    def scroll(self, event, count, units):
        if not isinstance(event.widget, (ttk.Combobox, ttk.Spinbox, tk.Listbox, tk.Text, ttk.Treeview)):
            self.canvas.yview_scroll(count, units)

    def wheel(self, event):
        self.scroll(event, -int(event.delta/120), "units")

    def reveal(self, event):
        widget = event.widget
        # Tk also sends FocusIn to every ancestor of the newly focused widget.
        if isinstance(widget, tk.Frame) or not str(widget).startswith(str(self.inner) + "."):
            return
        y = widget.winfo_rooty() - self.canvas.winfo_rooty()
        bottom = y + widget.winfo_height()
        height = self.canvas.winfo_height()
        if y < 0 or bottom > height:
            shift = y-32 if y < 0 else bottom-height+12
            self.canvas.yview_moveto((self.canvas.canvasy(0)+shift)/self.inner.winfo_height())

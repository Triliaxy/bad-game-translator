"""Bad Game Translator · local desktop wizard."""
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import demo
import hardware
import panels
import presets

from archives import linked
from sarc import PACKED
from bgt import (LANGUAGES, FORMATS, GENERIC, PATCH, ROMFS, LOCAL,
                 Settings, discover_romfs, execute, new_seed, valid_seed)
from comedy import NAME_STEPS, long_name_routes
from rewrite import model_available
from romfs import ROMFS_FOLDER, language_hint
from ui_style import (ACCENT, AMBER, BG, CARD, ERROR, GREEN, INK, LINE, MINT, NAVY,
                      PALE, SAND, SEA, SOFT, ScrollArea, artwork, install_style, pixel_icon, wrap)
from ui_text import (MODES, NAMES, SOURCE_TYPES, TASKS, diagnostic, preference,
                     progress_detail, progress_text, remember)


NEW, REUSE = "new", "reuse"


class FormError(ValueError):
    """Validation message in both interface languages."""


def number(raw, minimum, maximum, fr, en):
    raw = raw.strip()
    if not raw.isdecimal() or len(raw) > 10 or not minimum <= int(raw) <= maximum:
        raise FormError(f"{fr} doit être compris entre {minimum} et {maximum}.",
                        f"{en} must be between {minimum} and {maximum}.")
    return int(raw)


def extension(path):
    if path.suffix.lower() == ".zst":
        path = path.with_suffix("")
    if path.suffix.lower() in PACKED:
        return "MSBT"
    name = path.suffix[1:].upper()
    return name if name in FORMATS else None


class App:
    def __init__(self, root, base=LOCAL):
        self.root, self.base = root, base
        self.lang = preference(base)
        self.step = 0
        self.advanced = False
        self.short_preview = False
        self.task = None
        self.closing = False
        self.stop = threading.Event()
        self.events = queue.Queue()
        self.error = self.progress_info = self.result = self.inspection = self.preview = None
        self.paused = None
        self.demo = None
        self.rights_confirmed = False
        self.hints = {}
        self.selection = set()
        self.fixed_format = False
        self.corpus = None
        self.has_editor = model_available()
        self.ram, self.cards = hardware.system_ram(), None
        self.retry_name = None
        self.new_rewrite = "on" if self.has_editor else "off"
        self.v = {k: tk.StringVar(root, value=v) for k, v in dict(
            game=ROMFS_FOLDER, fmt="TXT", field="text", column="text", src=Settings.src, dst=Settings.dst,
            steps=str(Settings.steps), mode="comedy" if self.has_editor else Settings.mode, device=Settings.device,
            batch=str(Settings.batch), output=PATCH, method=NEW,
            path="", reuse="", rewrite=self.new_rewrite, seed=str(new_seed()),
            candidates="5", memory="auto", context="1",
            **{f"weight{i}": str(n) for i, n in enumerate(Settings.weights)}).items()}
        root.title("Bad Game Translator")
        root.iconphoto(True, pixel_icon(root, "bot", 2))
        root.configure(bg=BG)
        install_style(root)
        self.scale = max(1, root.winfo_fpixels("1i")/96)
        width = min(round(1000*self.scale), root.winfo_screenwidth()-32)
        height = min(round(800*self.scale), root.winfo_screenheight()-90)
        root.geometry(f"{width}x{height}")
        root.minsize(min(round(740*self.scale), width), min(520, height))
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=1)
        self.header = tk.Frame(root, bg=NAVY, padx=26, pady=11)
        self.header.grid(row=0, sticky="ew")
        self.tabs = tk.Frame(root, bg=CARD, padx=28, pady=11)
        self.tabs.grid(row=1, sticky="ew")
        area = ScrollArea(root, pad=28, max_width=round(1140*self.scale))
        area.grid(row=2, sticky="nsew")
        self.canvas, self.inner = area.canvas, area.inner
        self.foot = tk.Frame(root, bg=CARD, padx=28, pady=13)
        self.foot.grid(row=3, sticky="ew")
        self.foot.columnconfigure(0, weight=1)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.render()
        self.timer = root.after(100, self.poll)
        root.bind("<Destroy>", self.cancel_timer, add="+")

    def probe(self):
        events = self.events
        threading.Thread(target=lambda: events.put(("hardware", hardware.devices())), daemon=True).start()

    def note(self, title, detail, *, warn=False, parent=None):
        block = self.row(parent, bg=SAND if warn else PALE, pad=10, gap=4)
        self.label(block, title, color=AMBER if warn else ACCENT, bold=True, gap=0)
        self.label(block, detail, gap=(2, 0))
        return block

    def card(self, parent=None, *, pad=16, bg=CARD, gap=6):
        block = self.row(parent, gap=gap, pad=pad, bg=bg)
        block.configure(highlightthickness=1, highlightbackground=LINE, highlightcolor=LINE)
        return block

    def heading(self, title, subtitle=None):
        self.label(self.inner, title, size=18, bold=True, gap=(0, 2))
        if subtitle:
            self.label(self.inner, subtitle, color=SOFT, size=11, gap=(0, 8))

    def cancel_timer(self, event):
        if event.widget is self.root:
            self.root.after_cancel(self.timer)

    def get(self, name):
        return self.v[name].get().strip()

    def t(self, fr, en):
        return en if self.lang == "en" else fr

    def language(self, code):
        return self.t(*NAMES[code])

    def switch(self, lang):
        if lang == self.lang:
            return
        self.lang = lang
        try:
            remember(self.base, lang)
        except OSError:
            self.error = ("Langue modifiée pour cette session seulement.",
                          "Language changed for this session only.")
        self.render(True, focus=("lang", lang))

    def label(self, parent, text, *, size=10, color=INK, bold=False, gap=3):
        widget = tk.Label(parent, text=text, fg=color, bg=parent["bg"], anchor="w", justify="left",
                          font=("Segoe UI", size, "bold" if bold else "normal"), wraplength=670,
                          padx=0, pady=0)
        widget.pack(fill="x", pady=gap)
        widget.bind("<Configure>", wrap)
        return widget

    def row(self, parent=None, gap=6, bg=None, pad=0):
        parent = parent or self.inner
        line = tk.Frame(parent, bg=bg or parent["bg"], padx=pad, pady=pad)
        line.pack(fill="x", pady=gap)
        return line

    def button(self, parent, text, command, style="TButton", always=False):
        btn = ttk.Button(parent, text=text, style=style, cursor="hand2", command=command)
        if self.task and not always:
            btn.configure(state="disabled")
        return btn

    def choices(self, key, options, parent=None):
        line = self.row(parent, gap=4)
        for i, (value, label) in enumerate(options):
            line.columnconfigure(i, weight=1, uniform="p")
            active = self.get(key) == value
            btn = self.button(line, ("✓  " if active else "") + label,
                              lambda val=value: self.select(key, val),
                              "Selected.TButton" if active else "Choice.TButton")
            btn.grid(row=0, column=i, sticky="nsew", padx=(0 if not i else 6, 0))
            self.controls[key, value] = btn
            for arrow, offset in (("Left", -1), ("Right", 1)):
                adjacent = options[(i+offset) % len(options)][0]
                btn.bind("<"+arrow+">", lambda _, val=adjacent: self.select(key, val))

    def set_method(self, method):
        # A saved export may already have been edited. Require an explicit opt-in.
        if self.get("method") == NEW:
            self.new_rewrite = self.get("rewrite")
        self.v["method"].set(method)
        self.v["rewrite"].set(self.new_rewrite if method == NEW else "off")

    def select(self, key, value):
        if self.task:
            return
        if value == self.get(key):
            if (key, value) in self.controls:
                self.controls[key, value].focus_set()
            return
        if key == "method":
            self.set_method(value)
        else:
            self.v[key].set(value)
        self.error = None
        if key == "game":
            self.clear_source()
        else:
            self.render(True, focus=(key, value))

    def clear_source(self):
        self.rights_confirmed = False
        self.v["path"].set("")
        self.v["reuse"].set("")
        self.set_method(NEW)
        self.hints.clear()
        self.selection.clear()
        self.fixed_format = False
        self.go(0)

    def field(self, line, index, key, title, options=None, limits=None):
        line.columnconfigure(index, weight=1, uniform="field")
        group = tk.Frame(line, bg=line["bg"])
        group.grid(row=0, column=index, sticky="nsew", padx=(0 if not index else 12, 0))
        self.label(group, title, bold=True)
        if options:
            keys = list(options)
            widget = ttk.Combobox(group, values=list(options.values()), state="readonly", width=8)
            widget.current(keys.index(self.get(key)))
            widget.bind("<<ComboboxSelected>>", lambda e: self.select(key, keys[widget.current()]))
        elif limits:
            widget = ttk.Spinbox(group, from_=limits[0], to=limits[1], textvariable=self.v[key], width=8)
        else:
            widget = ttk.Entry(group, textvariable=self.v[key], width=8)
        widget.pack(fill="x", pady=2)
        if self.task:
            widget.configure(state="disabled")
        self.fields[key] = widget
        return widget

    def render(self, keep_scroll=False, focus=None):
        offset = self.canvas.canvasy(0) if keep_scroll else 0
        for parent in (self.header, self.tabs, self.inner, self.foot):
            for widget in parent.winfo_children():
                widget.destroy()
        self.fields, self.controls = {}, {}
        self.draw_header()
        if self.demo:
            self.demo_page()
        else:
            self.wizard_page()
        self.footer()
        self.root.update_idletasks()
        self.canvas.yview_moveto(offset / max(1, self.inner.winfo_height()))
        if focus:
            target = self.controls.get(focus) or self.fields.get(focus[0])
            if target:
                target.focus_set()

    def draw_header(self):
        scale = self.scale
        mark = tk.Canvas(self.header, width=round(46*scale), height=round(36*scale),
                         bg=NAVY, highlightthickness=0)
        mark.pack(side="left")
        mark.create_polygon(*(v*scale for v in (0, 1, 46, 1, 46, 28, 22, 28, 11, 36, 11, 28, 0, 28)), fill=MINT)
        mark.create_text(23*scale, 14*scale, text="BGT", font=("Segoe UI", 11, "bold"), fill=INK)
        tk.Label(self.header, text="Bad Game Translator", bg=NAVY, fg=CARD,
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=12)
        tools = tk.Frame(self.header, bg=NAVY)
        tools.pack(side="right")
        self.button(tools, self.t("Installation", "Setup"), lambda: panels.install(self),
                    "Dark.TButton").pack(side="left")
        tk.Frame(tools, bg="#495371", width=1, height=20).pack(side="left", padx=14)
        for key, name in (("fr", "Français"), ("en", "English")):
            style = "Mint.TButton" if self.lang == key else "Dark.TButton"
            btn = self.button(tools, name, lambda lang=key: self.switch(lang), style, True)
            btn.pack(side="left", padx=1)
            self.controls["lang", key] = btn

    def wizard_page(self):
        t = self.t
        steps = ["Source", t("Traduction", "Translation"), t("Aperçu et export", "Preview & export")]
        for i, name in enumerate(steps):
            done, active = i < self.step, i == self.step
            if i:
                self.tabs.columnconfigure(2*i-1, weight=1, uniform="line")
                tk.Frame(self.tabs, height=2, bg=GREEN if i <= self.step else LINE).grid(
                    row=0, column=2*i-1, padx=16, sticky="ew")
            stage = tk.Frame(self.tabs, bg=CARD)
            stage.grid(row=0, column=2*i)
            if done and not self.task:
                self.button(stage, "✓   " + name, lambda page=i: self.go(page),
                            "Done.TButton").pack(side="left")
                continue
            d = round(26*self.scale)
            badge = tk.Canvas(stage, width=d, height=d, bg=CARD, highlightthickness=0)
            badge.pack(side="left")
            badge.create_oval(0, 0, d-1, d-1, fill=ACCENT if active else SEA if done else BG, outline="")
            badge.create_text(d/2, d/2, text="✓" if done else str(i+1), font=("Segoe UI", 10, "bold"),
                              fill=CARD if active else GREEN if done else SOFT)
            tk.Label(stage, text=name, fg=ACCENT if active else GREEN if done else SOFT,
                     bg=CARD, font=("Segoe UI", 11, "bold" if active else "normal")).pack(side="left", padx=(7, 0))
        if self.task:
            self.progress_page()
        else:
            (self.source_page, self.translation_page, self.review_page)[self.step]()

    def go(self, step):
        self.error = None
        self.step = step
        self.result = self.preview = self.paused = self.progress_info = None
        if step == 0:
            self.inspection = None
        self.render()

    def start_demo(self):
        if self.task:
            return
        if not self.has_editor:
            panels.install(self)
            return
        session = demo.Session(self.lang, self.demo.settings.seed if self.demo else None)
        if not self.confirm_compute(session.settings, live_demo=True):
            return
        self.demo = session
        self.run("demo")

    def leave_demo(self):
        self.demo = self.error = self.progress_info = None
        self.render()

    def show_pass(self, index):
        """A numbered pass belongs to a route. None shows the per-line jury results."""
        t, session = self.t, self.demo
        session.selected = index
        steps = session.settings.steps
        current = index // steps if index is not None else None
        for i, button in enumerate(self.route_buttons):
            button.configure(state="normal" if i*steps < len(session.passes) else "disabled",
                             style="Go.TButton" if i == current else "Choice.TButton")
        self.jury_button.configure(state="normal" if session.audit is not None else "disabled",
                                   style="Go.TButton" if index is None else "Demo.TButton")
        if index is None:
            self.pass_row.grid_remove()
            for button in self.pass_buttons:
                button.configure(state="disabled")
            self.pass_title.configure(text=t("Choix de Qwen3", "Qwen3 selection") + "   ·   " +
                                      self.language(session.lang))
            for i, original in enumerate(session.texts):
                decision = session.audit[original]
                self.pass_labels[i].configure(text=decision["selected"])
                routes = ", ".join(map(str, session.origins(i)))
                if decision["fallback"]:
                    detail = t("Original conservé", "Original kept")
                else:
                    detail = t("Parcours ", "Route ") + routes
                self.pass_notes[i].configure(text=detail, fg=AMBER if decision["fallback"] else GREEN)
                self.pass_notes[i].pack(fill="x")
            return

        self.pass_row.grid()
        for i, (button, lang) in enumerate(zip(self.pass_buttons, session.routes[current], strict=True)):
            bg, fg = (ACCENT, CARD) if i == index % steps else (PALE, ACCENT)
            button.configure(text=f"{i+1}  {self.language(lang)}", bg=bg, fg=fg,
                             state="normal" if current*steps+i < len(session.passes) else "disabled")
        target = session.routes[current][index % steps]
        title = t("Retour", "Round trip") if index % steps == steps-1 else t("Traduction", "Translation")
        self.pass_title.configure(text=title + "   ·   " + self.language(target))
        if not session.passes:
            return
        values, languages = session.passes[index]
        for label, note, value, lang in zip(self.pass_labels, self.pass_notes, values, languages, strict=True):
            note.pack_forget()
            if lang != target:
                kept = t("Texte conservé", "Previous text kept")
                value += f"\n({kept} · {self.language(lang)})"
            label.configure(text=value)

    def demo_page(self):
        t, session = self.t, self.demo
        tk.Label(self.tabs, text="M2M100   +   Qwen3", fg=SOFT, bg=CARD).pack(side="right")
        self.label(self.tabs, t(*TASKS["demo"]), size=13, bold=True)
        self.heading(t("Comédie en direct", "Live Comedy demo"),
                     t("Chaque phrase suit cinq parcours de cinq passages. Explore les langues, puis compare les choix du jury.",
                       "Each line follows five routes of five passes. Explore the languages, then compare the judge’s picks."))
        controls = self.row(gap=(2, 6))
        controls.columnconfigure(0, weight=1)
        routes = tk.Frame(controls, bg=BG)
        routes.grid(row=0, column=0, sticky="ew")
        steps = session.settings.steps
        self.route_buttons = []
        for i in range(len(session.routes)):
            routes.columnconfigure(i, weight=1, uniform="route")
            button = self.button(routes, t("Parcours ", "Route ") + str(i+1),
                                 lambda n=i: self.show_pass(min((n+1)*steps, len(session.passes))-1),
                                 always=True)
            button.grid(row=0, column=i, sticky="ew", padx=(0, 5))
            self.route_buttons.append(button)
        self.jury_button = self.button(routes, t("Choix du jury", "Judge’s picks"),
                                       lambda: self.show_pass(None), always=True)
        self.jury_button.grid(row=0, column=len(session.routes), sticky="ew")
        self.pass_row = tk.Frame(controls, bg=BG)
        self.pass_row.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.pass_buttons = []
        for i in range(steps):
            self.pass_row.columnconfigure(i, weight=1, uniform="pass")
            button = tk.Button(self.pass_row, command=lambda n=i: self.show_pass(session.selected//steps*steps+n),
                               bg=BG, activebackground=INK, activeforeground=CARD, disabledforeground=SOFT,
                               relief="flat", borderwidth=0, font=("Segoe UI", 10, "bold"), pady=9,
                               state="disabled", wraplength=125)
            button.grid(row=0, column=i, sticky="nsew", padx=(0 if not i else 5, 0))
            button.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(60, e.width-12))
                        if int(e.widget["wraplength"]) != max(60, e.width-12) else None)
            self.pass_buttons.append(button)

        table = self.card()
        left, right = self.columns(table)
        self.label(left, "Original   ·   " + self.language(session.lang), bold=True)
        self.pass_title = self.label(right, "", bold=True, color=GREEN)
        self.pass_labels, self.pass_notes = [], []
        for original in session.texts:
            self.divider(table)
            left, right = self.columns(table)
            self.label(left, original, size=11)
            self.pass_labels.append(self.label(right, "…" if self.task else "—",
                                               size=11, color=ACCENT, bold=True))
            note = self.label(right, "", size=9, color=GREEN, gap=0)
            note.pack_forget()
            self.pass_notes.append(note)
        self.show_pass(session.selected)

    def columns(self, parent, *, responsive=False):
        row = self.row(parent, gap=0)
        cells = []
        for col in (0, 1):
            row.columnconfigure(col, weight=1, uniform="text")
            cell = tk.Frame(row, bg=parent["bg"])
            cell.grid(row=0, column=col, sticky="new", padx=(0, 12) if col == 0 else (12, 0))
            cells.append(cell)
        if responsive:
            def reflow(event):
                stacked = event.width < 810*self.scale
                if cells[1].grid_info()["row"] != int(stacked):
                    cells[0].grid_configure(columnspan=2 if stacked else 1, padx=0 if stacked else (0, 12))
                    cells[1].grid_configure(row=int(stacked), column=0 if stacked else 1,
                                            columnspan=2 if stacked else 1, padx=0 if stacked else (12, 0))
            row.bind("<Configure>", reflow)
        return cells

    def divider(self, parent):
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x", pady=8)

    def home(self):
        t = self.t
        self.heading(t("Que veux-tu traduire ?", "What do you want to translate?"),
                     t("Choisis tes textes de jeu, fais-les passer par plusieurs langues et compare le résultat.",
                       "Choose your game text, run it through several languages and compare the result."))
        pair = self.row(gap=(6, 8))
        for i, (name, (title, description, hint)) in enumerate(SOURCE_TYPES.items()):
            pair.columnconfigure(i, weight=1, uniform="source")
            card = tk.Frame(pair, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=20, pady=18)
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 8) if not i else (8, 0))
            artwork(card, name, round(3*self.scale)).pack(anchor="w", pady=(0, 7))
            self.label(card, t(*title), size=14, bold=True)
            self.label(card, t(*description), color=SOFT, size=11)
            self.label(card, t(*hint), color=SOFT, gap=(2, 10))
            buttons = tk.Frame(card, bg=CARD)
            buttons.pack(side="bottom", fill="x")
            self.source_buttons(buttons, name == "folder")
        self.label(self.inner, t("Formats pris en charge", "Supported formats")
                   + "    ·    TXT    JSON    CSV    TSV    MSBT    SZS    SARC    Yaz0", color=SOFT, gap=(2, 10))
        sample = self.row(bg=SEA, pad=16, gap=(6, 0))
        artwork(sample, "bot", round(3*self.scale)).pack(side="left", padx=(2, 16))
        action = t("Lancer la démo", "Start live demo") if self.has_editor else t("Installer Qwen3…", "Set up Qwen3…")
        self.button(sample, action, self.start_demo, "Demo.TButton").pack(side="right", padx=(15, 2))
        self.label(sample, t("Essayer Comédie sans fichier", "Try Comedy without files"),
                   color=GREEN, bold=True, size=12, gap=1)
        self.label(sample, t("Suis quatre phrases sur cinq parcours et découvre les choix de Qwen3.",
                             "Follow four lines through five routes and see which versions Qwen3 picks."), gap=1)
        self.label(sample, t("Conseillé avec GPU · 16 Gio de RAM et 12 Gio de VRAM   ·   CPU seul · 32 Gio de RAM",
                             "Recommended with GPU · 16 GiB RAM and 12 GiB VRAM   ·   CPU only · 32 GiB RAM"),
                   color=GREEN, size=9, gap=1)

    def source_buttons(self, line, romfs):
        t = self.t
        if romfs:
            self.button(line, t("Choisir le dossier RomFS…", "Choose RomFS folder…"),
                        lambda: self.choose_folder(ROMFS_FOLDER), "Go.TButton").pack(side="left")
        else:
            self.button(line, t("Choisir un fichier…", "Choose file…"), self.choose_file, "Go.TButton").pack(side="left")
            self.button(line, t("Dossier…", "Choose folder…"),
                        lambda: self.choose_folder(GENERIC)).pack(side="left", padx=(8, 0))

    def source_page(self):
        t = self.t
        if not self.get("path"):
            self.home()
            return
        romfs = self.get("game") == ROMFS_FOLDER
        title = self.row(gap=(0, 3))
        self.button(title, t("Changer de source", "Change source"), self.clear_source).pack(side="right")
        self.label(title, t(*SOURCE_TYPES["folder" if romfs else "files"][0]), size=18, bold=True)
        card = self.card(pad=12)
        self.label(card, self.get("path"), bold=True)
        if romfs:
            if self.hints:
                self.resource_picker()
        else:
            line = self.row()
            fmt = self.get("fmt")
            if not self.fixed_format:
                self.field(line, 0, "fmt", t("Format à rechercher", "Text format to find"), {k:k for k in FORMATS})
            else:
                self.label(card, t("Format détecté · ", "Detected format · ") + fmt, bold=True, color=GREEN)
            if fmt in ("JSON", "TSV", "CSV"):
                title = t("Clé à traduire", "Key to translate") if fmt == "JSON" else t("Colonne de texte", "Text column")
                self.field(line, 0 if self.fixed_format else 1, "field", title)
            if fmt == "JSON":
                hint = t("Entre le nom du champ de texte, ou * pour un dictionnaire plat clé → texte.",
                         "Enter the text field name, or * for a flat key → text dictionary.")
            elif fmt in ("CSV", "TSV"):
                hint = t("Recopie l’en-tête de la colonne à traduire. Les autres colonnes restent intactes.",
                         "Enter the exact header of the text column. Other columns are preserved.")
            elif fmt == "MSBT" and Path(self.get("path")).suffix.lower() in PACKED:
                hint = t("BGT traduit les MSBT puis reconstruit l’archive. Choisis Dossier RomFS pour conserver tout le chemin du mod.",
                         "BGT translates the MSBT files and rebuilds the archive. Choose RomFS folder to preserve the full mod path.")
            elif fmt == "MSBT":
                hint = t("MSBT UTF-16LE. Vérifie la longueur des textes en jeu.",
                         "UTF-16LE MSBT. Check line lengths in the game.")
            else:
                hint = t("Une ligne par texte, encodée en UTF-8.", "One line per text, encoded as UTF-8.")
            self.label(self.inner, hint, color=SOFT)
        self.source_buttons(self.row(card, gap=(6, 0)), romfs)

    def resource_picker(self):
        t = self.t
        self.label(self.inner, t("Sélectionne les textes d’une seule langue. Clique sur chaque fichier pour l’ajouter ou le retirer.",
                                 "Select text for one language. Click a file to add or remove it."), bold=True)
        if any(Path(p).suffix.lower() in PACKED for p in self.hints):
            self.label(self.inner, t("Une archive regroupe plusieurs messages. Choisis la région du jeu dans Sélection rapide. BGT reconstruira les archives sélectionnées.",
                                     "An archive groups messages together. Pick the game region in Quick selection. BGT will rebuild the selected archives."), color=SOFT)
        line = self.row(gap=3)
        self.chosen = tk.Label(line, bg=line["bg"], fg=ACCENT, font=("Segoe UI", 10, "bold"))
        self.chosen.pack(side="right", padx=8)
        self.button(line, t("Désélectionner", "Clear selection"), lambda: self.pick([])).pack(side="right")
        # A quick pick replaces the selection. Individual clicks can then refine it.
        options = [t("Sélection rapide…", "Quick selection…"), t("Tous les fichiers", "All files")]
        groups = [(), tuple(self.hints)]
        for code in sorted(set(self.hints.values())-{None}, key=self.language):
            names = tuple(name for name, lang in self.hints.items() if lang == code)
            regions = {}
            for name in names:
                region = next((p for p in reversed(Path(name).parts[:-1])
                               if len(p) == 4 and p[:2].lower() in ("eu", "us", "cn", "tw", "jp", "kr")
                               and p[2:].lower() == code), "")
                regions.setdefault(region, []).append(name)
            if "" not in regions:
                for region, paths in sorted(regions.items()):
                    options.append(self.language(code) + " · " + region)
                    groups.append(paths)
            else:
                options.append(t("Langue probable · ", "Likely language · ") + self.language(code))
                groups.append(names)
        folders = {}
        for name in self.hints:
            for parent in Path(name).parents:
                if parent.parts:
                    folders.setdefault(parent.as_posix(), []).append(name)
        for folder in sorted(folders, key=str.casefold):
            options.append(folder + "/")
            groups.append(folders[folder])
        quick = ttk.Combobox(line, values=options, state="disabled" if self.task else "readonly", width=18)
        quick.current(0)
        quick.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def choose(_):
            if quick.current() > 0:
                self.pick(groups[quick.current()])
                quick.current(0)

        quick.bind("<<ComboboxSelected>>", choose)
        self.fields["quick"] = quick
        box = self.row(gap=3)
        box.columnconfigure(0, weight=1)
        self.paths = tuple(self.hints)
        self.listing = tk.Listbox(box, selectmode="multiple", exportselection=False,
                                  height=6, width=20, bg=CARD, fg=INK, selectbackground=ACCENT,
                                  selectforeground=CARD, activestyle="dotbox", relief="flat",
                                  highlightcolor=ACCENT, highlightbackground="#c8d1e4")
        self.listing.grid(row=0, column=0, sticky="ew")
        self.listing.insert("end", *self.paths)
        for i, name in enumerate(self.paths):
            if name in self.selection:
                self.listing.selection_set(i)
        if self.selection:
            self.listing.see(self.listing.curselection()[0])
        for axis, orient, row, col, sticky in [("y", "vertical", 0, 1, "ns"), ("x", "horizontal", 1, 0, "ew")]:
            scroll = ttk.Scrollbar(box, orient=orient, command=getattr(self.listing, axis+"view"))
            scroll.grid(row=row, column=col, sticky=sticky)
            self.listing.configure(**{axis+"scrollcommand": scroll.set})
        if self.task:
            self.listing.configure(state="disabled")
        self.listing.bind("<<ListboxSelect>>", lambda _: self.update_selection())
        self.inputs = self.row(gap=0)
        self.selection_fields()

    def pick(self, names):
        if self.task:
            return
        self.listing.selection_clear(0, "end")
        wanted = set(names)
        for i, name in enumerate(self.paths):
            if name in wanted:
                self.listing.selection_set(i)
        if wanted:
            self.listing.see(self.listing.curselection()[0])
        self.update_selection()

    def update_selection(self):
        if self.task:
            return
        self.selection = {self.paths[i] for i in self.listing.curselection()}
        languages = {self.hints[name] for name in self.selection} - {None}
        if len(languages) == 1:
            self.v["src"].set(next(iter(languages)))
        self.error = None
        self.status.configure(text=self.t("Vérifie la sélection avant de continuer.", "Check the selected files before continuing."), fg=SOFT)
        self.primary.configure(state="normal" if self.selection else "disabled")
        self.selection_fields()

    def selection_fields(self):
        t = self.t
        self.chosen.configure(text=f"{len(self.selection)} / {len(self.hints)}")
        for widget in self.inputs.winfo_children():
            widget.destroy()
        for key in ("field", "column"):
            self.fields.pop(key, None)
        formats = {extension(Path(p)) for p in self.selection}
        if "JSON" in formats or formats & {"CSV", "TSV"}:
            line = self.row(self.inputs, gap=0)
            if "JSON" in formats:
                self.field(line, 0, "field", t("Clé JSON (* pour un dictionnaire plat)", "JSON key (* for a flat dictionary)"))
            if formats & {"CSV", "TSV"}:
                self.field(line, 1, "column", t("Colonne de texte CSV / TSV", "CSV / TSV text column"))
        if len({self.hints[name] for name in self.selection} - {None}) > 1:
            self.label(self.inputs, t("Plusieurs langues possibles. Un même réglage de langue source s’appliquera à tous les fichiers.",
                                      "Several possible languages. One source language setting will apply to all files."), color="#aa2c36")

    def choose_folder(self, game=None):
        game = game or self.get("game")
        args = dict(parent=self.root, mustexist=True)
        if game == ROMFS_FOLDER:
            args["title"] = self.t("Dossier RomFS du jeu", "Game RomFS folder")
        path = filedialog.askdirectory(**args)
        if path:
            self.choose_path(Path(path), game)

    def choose_file(self):
        types = [(self.t("Fichiers compatibles", "Supported files"), "*.zip *.zst *.szs *.sarc *.yaz0 *.msbt *.txt *.json *.csv *.tsv")]
        path = filedialog.askopenfilename(parent=self.root, filetypes=types)
        if path:
            self.choose_path(Path(path), GENERIC)

    def choose_path(self, path, game=None):
        if game:
            self.v["game"].set(game)
        self.rights_confirmed = False
        self.error = None
        self.hints.clear()
        self.selection.clear()
        self.v["path"].set(str(path))
        self.set_method(NEW)
        self.v["reuse"].set("")
        if self.get("game") == ROMFS_FOLDER:
            self.run("discover")
            return
        fmt = None if path.is_dir() else extension(path)
        self.fixed_format = bool(fmt)
        if path.is_dir() and not linked(path):
            found = set()
            try:
                for i, p in enumerate(path.iterdir()):
                    if i >= 500 or len(found) > 1:
                        break
                    detected = extension(p)
                    if detected and p.is_file() and not linked(p):
                        found.add(detected)
            except OSError:
                pass
            if len(found) == 1:
                fmt = found.pop()
        self.v["fmt"].set(fmt or "TXT")
        self.render()

    def translation_page(self):
        t = self.t
        new = self.get("method") == NEW
        comedy = new and self.get("mode") == "comedy"
        title = self.row(gap=(0, 4))
        if new:
            self.button(title, t("Importer un code", "Import code"), self.import_code).pack(side="right")
        self.label(title, t("Réglages de traduction", "Translation settings"), size=18, bold=True, gap=0)
        self.label(title, self.counts(self.inspection), color=SOFT, gap=1)
        if self.hints:
            skipped = len(self.selection) - self.inspection["files"]
            if skipped:
                self.label(self.inner, t(f"Fichiers sans texte à traduire ignorés · {skipped}",
                                         f"Files skipped because no text matched · {skipped}"), color=AMBER)
        self.choices("method", [(NEW, t("Nouvelle traduction", "New translation")),
                                (REUSE, t("Utiliser une traduction existante", "Use saved translations"))])
        form = self.card(pad=14)
        if not new:
            self.label(form, t("Réutiliser les traductions", "Reuse translations"), size=12, bold=True)
            self.label(form, t("Choisis un fichier traductions.json. BGT vérifiera qu’il correspond exactement aux textes sélectionnés.",
                               "Choose a traductions.json file. BGT will check for an exact match with your source texts."), color=SOFT)
            if self.get("reuse"):
                self.label(form, self.get("reuse"), color=ACCENT)
            self.button(form, t("Choisir un export JSON…", "Choose a JSON export…"),
                        self.choose_export, "Go.TButton").pack(anchor="w", pady=6)
        else:
            line = self.row(form, gap=0)
            labels = {code: f"{self.language(code)} ({code})"
                      for code in sorted(LANGUAGES, key=lambda x: (x not in ("fr", "en"), self.language(x)))}
            self.field(line, 0, "src", t("Langue source", "Source language"), labels)
            self.field(line, 1, "dst", t("Langue finale", "Final language"), labels)
            steps = self.field(line, 2, "steps", t("Passages (1 à 100)", "Passes (1 to 100)"), limits=(1, 100))
            steps.configure(command=self.step_hint)
            steps.bind("<KeyRelease>", self.step_hint)
            self.tip = self.label(form, "", color=SOFT)
            self.step_hint()
            if self.inspection.get("short_count") and not comedy:
                n = self.inspection["short_count"]
                self.label(form, t(f"Textes courts inclus · {n}. Dès 2 passages, BGT cherche des variantes pour les libellés presque inchangés.",
                                   f"Short texts included · {n}. With 2 or more passes, BGT looks for alternatives to near-identical labels."),
                           color=SOFT, gap=0)
            self.label(form, t("Style de traduction", "Translation style"), bold=True, size=12, gap=(10, 0))
            self.choices("mode", [(key, t(*name) + "   ·   " + t(*hint))
                                  for key, (name, hint, _, _) in MODES.items()], form)
            self.mode_panel(form)
        rewrite = output = form
        if new and not comedy and self.get("game") == GENERIC:
            rewrite, output = self.columns(form, responsive=True)
        if not comedy:
            self.rewrite_panel(rewrite)
        elif not self.has_editor:
            self.install_hint(form)
        if self.get("game") == GENERIC:
            self.label(output, t("Format de sortie", "Output format"), bold=True, size=12, gap=(8, 0))
            self.choices("output", [(PATCH, t("Fichiers traduits", "Translated files")),
                                     (ROMFS, t("Mod RomFS", "RomFS mod"))], output)
            self.label(output, t("Les chemins seront conservés sous export/patch/.", "Paths are preserved under export/patch/.")
                       if self.get("output") == PATCH else
                       t("Le mod reproduit les chemins de la source sous romfs/. Vérifie l’arborescence du jeu.",
                         "The mod mirrors the input paths under romfs/. Check the game's folder structure."), color=SOFT)
        if new:
            toggle = self.button(form, ("−  " if self.advanced else "+  ") + t("Options avancées", "Advanced settings"),
                                 self.toggle, "Plain.TButton")
            toggle.pack(anchor="w", pady=(6, 0))
            self.controls["advanced", ""] = toggle
            if self.advanced:
                self.advanced_panel(form)

    def advanced_panel(self, form):
        t = self.t
        extra = self.row(form)
        self.field(extra, 0, "device", t("Calcul", "Device"),
                   {"auto": t("Automatique", "Automatic"), "cpu": "CPU",
                    **{str(i): f"GPU {i}" for i in range(4)}})
        self.field(extra, 1, "batch", t("Textes par lot", "Texts per batch"), limits=(1, 256))
        if self.get("mode") in ("chaos", "comedy"):
            self.field(extra, 2, "seed", t("Graine de Chaos", "Chaos seed"))
            self.roll = self.button(extra, t("Nouvelle graine", "New seed"), self.reroll)
            self.roll.grid(row=0, column=3, sticky="sew", padx=(8, 0), pady=2)
            self.step_hint()
            self.label(form, t("Dès 2 passages, garde la graine pour reprendre ou change-la pour une autre variante.",
                               "With 2 or more passes, keep the seed to resume or change it for a new variant."), color=SOFT)
        if self.get("mode") == "comedy":
            self.preferences_panel(form)

    def mode_panel(self, form):
        t = self.t
        mode = self.get("mode")
        _, _, title, detail = MODES[mode]
        self.note(t(*title), t(*detail), parent=form)
        if mode != "comedy":
            return
        self.label(form, t("Parcours par texte", "Routes per text"), bold=True, gap=(6, 0))
        self.choices("candidates", [("1", t("Rapide · 1", "Quick · 1")), ("3", t("Équilibré · 3", "Balanced · 3")),
                                    ("5", t("Comédie · 5", "Comedy · 5")), ("8", t("Max · 8", "Max · 8"))], form)
        self.label(form, {
            "1": t("Un parcours Chaos et un contrôle de lisibilité, sans duel.",
                   "One Chaos route and a readability check, no head-to-head vote."),
            "3": t("Une traduction plus stable et deux parcours Chaos. Les deux finalistes sont comparés.",
                   "One steadier translation and two Chaos routes. Two finalists compete."),
            "5": t("Un parcours stable et quatre parcours Chaos. Qwen3 compare les deux finalistes dans les deux ordres.",
                   "One steady route and four Chaos routes. Qwen3 compares the two finalists in both orders."),
            "8": t("Sept parcours Chaos et un stable. Jusqu’à trois finalistes. C’est le calcul le plus long.",
                   "Seven Chaos routes and a steady one. Up to three finalists. This takes the longest.")
        }[self.get("candidates")], color=SOFT)
        line = self.row(form)
        self.field(line, 0, "memory", t("Noms récurrents", "Recurring names"), {
            "auto": t("Détection et dictionnaire", "Detect and use dictionary"),
            "manual": t("Dictionnaire seul", "Dictionary only"),
            "off": t("Traduction libre", "Translate freely")})
        self.field(line, 1, "context", t("Contexte du jury", "Judging context"), {
            "1": t("Deux répliques précédentes", "Two previous lines"),
            "0": t("Réplique seule", "Single line")})
        line = self.row(form, gap=0)
        if self.get("memory") != "off":
            self.button(line, t("Modifier les noms", "Edit names"), lambda: panels.dictionary(self)).pack(side="right")
        self.label(line, {
            "auto": t("BGT filtre les mots courants et garde le même surnom avec ou sans titre.",
                      "BGT filters common words and uses the same alias with or without a title."),
            "manual": t("Seuls les noms enregistrés gardent le même alias.",
                        "Only saved names keep a consistent alias."),
            "off": t("Les noms peuvent changer à chaque réplique.", "Names can change on each line.")
        }[self.get("memory")], color=SOFT)

    def preferences_panel(self, form):
        t = self.t
        self.label(form, t("Priorités du jury   ·   de 0 à 5", "Judging preferences   ·   0 to 5"), bold=True)
        line = self.row(form)
        for i, label in enumerate([t("Humour", "Humor"), t("Fluidité", "Fluency"),
                                   t("Ressemblance", "Resemblance"), t("Originalité", "Novelty"),
                                   t("Diversité", "Variety")]):
            self.field(line, i, f"weight{i}", label, limits=(0, 5))
        self.label(form, t("La ressemblance compare les mots. La diversité pénalise les phrases déjà choisies.",
                           "Resemblance compares wording. Variety penalizes repeated lines."), color=SOFT)

    def install_hint(self, form):
        box = self.note(self.t("Qwen3 manque sur ce poste", "Qwen3 is missing"),
                        self.t("Ouvre Installation et sélectionne Qwen3 (8 Go), puis relance BGT.",
                               "Open Setup, include Qwen3 (8 GB), then restart BGT."), warn=True, parent=form)
        self.button(box, self.t("Installation", "Setup"), lambda: panels.install(self)).pack(anchor="w")

    def rewrite_panel(self, form):
        t = self.t
        self.label(form, t("Après la traduction", "After translation"), bold=True, size=12, gap=(8, 0))
        self.choices("rewrite", [("off", t("Garder le résultat", "Keep result")),
                                 ("on", t("Reformulation locale", "Local rewrite"))], form)
        if not self.has_editor and self.get("rewrite") == "on":
            self.install_hint(form)
        if self.get("rewrite") == "off":
            hint = t("Texte conservé sans correction Qwen3. Cette option économise de la mémoire.",
                     "Keep the text without Qwen3 editing. This saves memory.") if self.has_editor else t(
                "Texte conservé tel quel. Pour le reformuler, ajoute Qwen3 dans Installation.",
                "Text is kept as is. To rewrite it, add Qwen3 in Setup.")
            self.label(form, hint, color=SOFT)
        if self.get("rewrite") == "on":
            self.label(form, t(
                "Qwen3 clarifie les phrases en gardant les idées de la traduction. Le sens peut encore varier.",
                "Qwen3 improves fluency while keeping the ideas in the translation. Meaning may still change."
            ), color=SOFT)
            if self.get("method") == REUSE:
                line = self.row(form)
                self.field(line, 0, "dst", t("Langue finale", "Final language"),
                           {code: f"{self.language(code)} ({code})" for code in LANGUAGES})
                self.field(line, 1, "batch", t("Textes par lot", "Texts per batch"), limits=(1, 256))
                self.field(line, 2, "device", t("Calcul", "Device"),
                           {"auto": t("Automatique", "Automatic"), "cpu": "CPU",
                            **{str(i): f"GPU {i}" for i in range(4)}})

    def copy_code(self):
        code = presets.encode(self.settings())
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
        except tk.TclError:
            self.status.configure(text=code)
            return
        self.status.configure(text=self.t("Réglages copiés sans texte ni chemin.", "Settings copied without text or paths.")
                              + "  " + code, fg=GREEN)

    def import_code(self):
        value = simpledialog.askstring(
            self.t("Importer des réglages", "Import settings"),
            self.t("Colle le code BGT1. Vérifie les langues et les passages après import.",
                   "Paste the BGT1 code. Check the languages and passes after import."), parent=self.root)
        if value is None:
            return
        try:
            options = presets.decode(value.strip())
        except ValueError:
            self.error = ("Code BGT1 invalide. Les réglages sont inchangés.",
                          "Invalid BGT1 code. Settings are unchanged.")
        else:
            self.error = None
            for name, option in options.items():
                self.v[name].set(option)
            self.advanced = True
        self.render()

    def confirm_rights(self):
        if self.rights_confirmed:
            return True
        accepted = messagebox.askokcancel(
            self.t("Avant d’utiliser ces fichiers", "Before using these files"),
            self.t("Ces fichiers peuvent contenir des textes originaux et des adaptations protégées. "
                   "Continue uniquement si tu as le droit de les consulter, copier, traduire et modifier. "
                   "Garde les résultats en privé sans autorisation de diffusion.",
                   "These files may contain original text and protected adaptations. "
                   "Continue only if you have the right to access, copy, translate and modify them. "
                   "Keep results private unless you have permission to distribute them."),
            parent=self.root, icon="warning", default="cancel")
        self.rights_confirmed = accepted
        return accepted

    def confirm_compute(self, s, *, live_demo=False):
        notice, warn = hardware.assessment(s, self.cards, self.ram, self.lang, live_demo=live_demo)
        if live_demo and not warn:
            return True
        return messagebox.askokcancel(self.t("Avant le calcul", "Before starting"),
                                      notice, parent=self.root, icon="warning", default="cancel")

    def confirm_export(self):
        notice = hardware.advice(self.settings(), self.cards, self.ram, self.lang)
        return messagebox.askokcancel(
            self.t("Avant de créer les fichiers", "Before creating files"),
            (notice + "\n\n" if notice else "") +
            self.t("Ces fichiers peuvent contenir des textes originaux et des adaptations protégées. "
                   "Continue uniquement si tu as le droit de copier, traduire et modifier ces ressources. "
                   "Garde les résultats en privé sans autorisation de diffusion.\n\n"
                   "Pour partager tes réglages, utilise uniquement le code BGT1. Continuer ?",
                   "These files may contain original text and protected adaptations. "
                   "Continue only if you have the right to copy, translate and modify these resources. "
                   "Keep results private unless you have permission to distribute them.\n\n"
                   "To share settings, use the BGT1 code only. Continue?"),
            icon="warning", default="cancel", parent=self.root)

    def toggle(self):
        self.advanced = not self.advanced
        self.render(True, focus=("advanced", ""))
        if self.advanced:
            self.canvas.yview_moveto(1)

    def step_hint(self, *_):
        raw = self.get("steps")
        direct = raw.isdecimal() and len(raw) <= 3 and int(raw) == 1
        if direct and self.get("mode") == "comedy":
            tip = self.t("Comédie demande au moins deux passages.", "Comedy needs at least two passes.")
        elif direct:
            tip = self.t("Un passage traduit directement. Choisis au moins 2 passages pour obtenir des variantes.",
                         "One pass translates directly. Choose at least 2 passes for variations.")
        else:
            tip = self.t("La langue finale compte comme un passage. Commence avec 5 pour un essai rapide.",
                         "The final language counts as one pass. Try 5 for a quick experiment.")
            if (self.get("mode") == "comedy" and self.get("memory") == "auto"
                    and raw.isdecimal() and len(raw) <= 3):
                count = long_name_routes(int(self.get("candidates")), int(raw))
                if count:
                    tip += self.t(f" Pour les nouveaux noms, {count} parcours sur {self.get('candidates')} "
                                  f"{'passe' if count == 1 else 'passent'} à {NAME_STEPS} traductions.",
                                  f" For new names, {count} of {self.get('candidates')} routes "
                                  f"{'uses' if count == 1 else 'use'} {NAME_STEPS} passes.")
        self.tip.configure(text=tip, fg=ERROR if direct and self.get("mode") == "comedy" else SOFT)
        if "seed" in self.fields:
            for widget in (self.fields["seed"], self.roll):
                widget.configure(state="disabled" if self.task or direct else "normal")

    def reroll(self):
        value = self.get("seed")
        old = int(value) if value.isdecimal() and len(value) <= 10 else None
        self.v["seed"].set(str(new_seed(old)))

    def choose_export(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("JSON", "*.json")])
        if path:
            self.v["reuse"].set(path)
            self.error = None
            self.render()

    def counts(self, info):
        n, files = info["count"], info["files"]
        count = f"{n:,}".replace(",", " " if self.lang == "fr" else ",")
        texts = self.t("texte distinct", "distinct text") if n == 1 else self.t("textes distincts", "distinct texts")
        unit = self.t("fichier", "file") if files == 1 else self.t("fichiers", "files")
        summary = f"{count} {texts}   ·   {files} {unit}"
        if "packed_msbt" in info:
            summary += f"   ·   {info['packed_msbt']} " + self.t("MSBT en archive", "archived MSBT files")
        return summary

    def translation_summary(self, s):
        t = self.t
        if s.reuse:
            detail = t("Traductions conservées", "Saved translations") + "   ·   " + s.reuse.name
        else:
            unit = t("passage", "pass") if s.steps == 1 else t("passages", "passes")
            mode = t(*MODES[s.mode][0])
            detail = f"{self.language(s.src)}  →  {self.language(s.dst)}   ·   {s.steps} {unit}   ·   {mode}"
            if s.seed is not None:
                detail += t(f"   ·   Graine {s.seed}", f"   ·   Seed {s.seed}")
        if s.mode == "comedy" and not s.reuse:
            detail += f"   ·   {s.candidates} × M2M100 + Qwen3"
        elif s.rewrite:
            detail += "   ·   Qwen3 → " + self.language(s.dst)
        return detail

    def review_page(self):
        t, s = self.t, self.settings()
        mod, done = s.output == ROMFS, self.result is not None
        if done:
            self.heading(t("Export vérifié", "Export verified"))
        elif self.paused:
            self.heading(t("Calcul en pause", "Processing paused"))
            if self.progress_info:
                n, detail = self.progress_info
                self.label(self.inner, self.percent_text(n) + "   ·   " + progress_text(self.lang, detail), color=SOFT)
        elif self.preview:
            self.heading(t("Aperçu de la traduction", "Translation preview"))
        else:
            self.heading(t("Vérifie avant de lancer", "Review before starting"))
        summary = self.card(bg=SEA if done else CARD, pad=14)
        top = self.row(summary, gap=0)
        if not s.reuse:
            self.button(top, t("Copier le code des réglages", "Copy settings code"),
                        self.copy_code, "Demo.TButton" if done else "TButton").pack(side="right", padx=(12, 0))
        self.label(top, s.path.name + "   ·   " + self.counts(self.inspection), bold=True, size=11)
        self.label(top, self.translation_summary(s), color=SOFT)
        if "paths" in self.inspection:
            paths = self.inspection["paths"]
            sample = "   ·   ".join(paths[:3]) + (f"   + {len(paths)-3}" if len(paths) > 3 else "")
            self.label(summary, sample, color=SOFT, size=9)
        path = "Bad Game Translator/romfs/" if mod else "patch/"
        if done:
            self.label(summary, str(self.result/"export"/path), color=GREEN, bold=True)
            self.label(summary, t("Le mod est prêt. L’installation dans le jeu reste manuelle.",
                                  "The mod is ready. Installation in the game is manual.") if mod else
                       t("Les fichiers traduits sont dans le sous-dossier export/patch.",
                         "Translated files are in the export/patch subfolder."), color=GREEN)
        else:
            self.label(summary, t("Sortie séparée   ·   ", "Separate output   ·   ") + "export/" + path, color=ACCENT)
        if self.inspection.get("packed_msbt"):
            self.label(summary, t("Les archives peuvent inclure des ressources d’origine inchangées. Garde les archives privées sans autorisation de diffusion.",
                                  "Archives may include unchanged original assets. Keep archives private unless you have permission to share them."), color=AMBER)

        bar = self.row(gap=(8, 2))
        if not done and not s.reuse:
            buttons = tk.Frame(bar, bg=BG)
            buttons.pack(side="right")
            self.button(buttons, t("Tester les exemples", "Try examples"),
                        lambda: self.try_examples(False)).pack(side="left")
            if self.inspection.get("short_count"):
                self.button(buttons, t("Tester les textes courts", "Try short texts"),
                            lambda: self.try_examples(True)).pack(side="left", padx=(6, 0))
        title = t("Avant / après", "Before / after") if self.preview else t("Extraits de la source", "Source excerpts")
        self.label(bar, title, size=13, bold=True)
        if self.preview and not done and not s.reuse:
            self.label(self.inner, t("Un aperçu peut varier avec la taille des lots du calcul complet.",
                                     "Full-run batching may change the preview results."), color=SOFT)
        view = self.preview or self.inspection
        if view.get("short_preview"):
            self.label(self.inner, t("Aperçu des textes courts", "Short text preview"), color=SOFT)
        elif not view.get("complete_samples", True):
            self.label(self.inner, t("Aucune phrase complète repérée. L’aperçu utilise les extraits disponibles.",
                                     "No complete sentences found. The preview uses the available excerpts."),
                       color=SOFT, size=9)
        self.samples(view, done)
        stats = view.get("stats", {})
        short = stats.get("short", {}) if done else {}
        if short.get("total") or any(key in stats for key in ("rewrite", "boucles", "options")):
            self.label(self.inner, t("Bilan", "Summary"), size=12, bold=True, gap=(10, 2))
        if stats.get("mode") == "comedy":
            n, m, f = stats["options"], stats["names"], stats["fallback"]
            self.note(t("Sélection Comédie", "Comedy selection"),
                      t(f"Propositions examinées  {n}    ·    Noms enregistrés  {m}    ·    Replis  {f}",
                        f"Candidates reviewed  {n}    ·    Saved names  {m}    ·    Fallbacks  {f}"))
        if short.get("total"):
            self.label(self.inner, t(
                f'Textes courts modifiés dans le dictionnaire · {short["changed"]}/{short["total"]}',
                f'Short texts changed in the dictionary · {short["changed"]}/{short["total"]}'), color=SOFT)
        if "rewrite" in stats:
            info = stats["rewrite"]
            self.label(self.inner, t(
                f'Qwen3 a modifié {info["changed"]} textes sur {info["total"]}. '
                f'{info["fallback"]} résultats écartés ou ignorés.',
                f'Qwen3 changed {info["changed"]} of {info["total"]} texts. '
                f'{info["fallback"]} results skipped or rejected.'), color=SOFT, size=9)
        if "boucles" in stats:
            self.label(self.inner, t(
                f'Boucles détectées {stats["boucles"]}   ·   Nouvelles tentatives {stats["tentatives"]}   ·   '
                f'Valeurs précédentes conservées {stats["replis"]}',
                f'Loops detected {stats["boucles"]}   ·   Retries {stats["tentatives"]}   ·   '
                f'Previous values kept {stats["replis"]}'), color=SOFT, size=9)
            if stats.get("hors_cible"):
                self.label(self.inner, t(
                    f'{stats["hors_cible"]} texte(s) à vérifier dans une langue précédente.',
                    f'{stats["hors_cible"]} text(s) kept in a previous language. Please review.'),
                    bold=True, color=AMBER)
        if not done:
            notice, warn = hardware.assessment(s, self.cards, self.ram, self.lang)
            if notice:
                self.note(t("Avant le calcul", "Before starting"), notice, warn=warn)

    def samples(self, view, done):
        t = self.t
        table = self.card()
        if self.preview:
            left, right = self.columns(table)
            self.label(left, "Original", bold=True, color=SOFT)
            self.label(right, t("Traduction retenue", "Selected translation"), bold=True, color=GREEN)
        for i, (original, translated) in enumerate(view["samples"]):
            if i or self.preview:
                self.divider(table)
            left, right = self.columns(table) if self.preview else (table, None)
            self.label(left, original[:550] + ("…" if len(original) > 550 else ""), size=11)
            if not translated:
                continue
            self.label(right, translated[:550] + ("…" if len(translated) > 550 else ""),
                       color=ACCENT, size=11, bold=True)
            details = view.get("sample_choices", {}).get(original, {})
            if details.get("fallback"):
                self.label(right, t("Repli · texte source avec ses alias ou commande protégée.",
                                    "Fallback · original with aliases or a protected command."), color=AMBER)
            if not done:
                alternatives = [v for v in details.get("options", {}) if v != translated]
                if alternatives:
                    self.label(right, t("Autres propositions", "Other options"), bold=True, color=SOFT, gap=(6, 2))
                    for value in alternatives:
                        self.label(right, "·   " + value[:260], color=SOFT, gap=1)

    def settings(self, inspect=False):
        get = self.get
        romfs = get("game") == ROMFS_FOLDER
        if not get("path") or (romfs and not self.selection):
            raise FormError("Sélectionne d’abord une source compatible.", "Select a supported source first.")
        reuse = get("method") == REUSE and not inspect
        if reuse and not get("reuse"):
            raise FormError("Choisis un export JSON ou sélectionne Nouvelle traduction.",
                            "Choose a JSON export or select New translation.")
        text_field = get("field")
        formats = {extension(Path(p)) for p in self.selection}
        if ((not romfs and get("fmt") in ("CSV", "JSON", "TSV") and not text_field)
                or ("JSON" in formats and not text_field) or (formats & {"CSV", "TSV"} and not get("column"))):
            raise FormError("Indique le champ ou la colonne à traduire.", "Enter the text field or column name.")
        rewrite = get("rewrite") == "on" and not inspect
        comedy = not reuse and not inspect and get("mode") == "comedy"
        weights = Settings.weights
        if comedy:
            rewrite = True
            weights = tuple(number(get(f"weight{i}"), 0, 5, "La priorité", "Preference") for i in range(5))
        steps, batch, seed = 1, Settings.batch, None
        if reuse and rewrite:
            batch = number(get("batch"), 1, 256, "Le nombre de textes par lot", "Batch size")
        if not reuse and not inspect:
            steps = number(get("steps"), 1, 100, "Le nombre de passages", "Pass count")
            batch = number(get("batch"), 1, 256, "Le nombre de textes par lot", "Batch size")
            if comedy and steps < 2:
                raise FormError("Comédie demande au moins deux passages.", "Comedy needs at least two passes.")
            if get("mode") in ("chaos", "comedy") and steps > 1:
                raw = get("seed")
                if not raw.isdecimal() or len(raw)>10 or not valid_seed(int(raw)):
                    raise FormError("Choisis une nouvelle graine dans les options avancées.",
                                    "Choose a new seed in Advanced settings.")
                seed = int(raw)
        return Settings(Path(get("path")), game=get("game"),
                        fmt="Auto" if romfs else get("fmt"),
                        field=text_field, src=get("src"), dst=get("dst"), steps=steps,
                        mode=get("mode"), device=get("device"), batch=batch, seed=seed, rewrite=rewrite,
                        candidates=int(get("candidates")), memory=get("memory"), context=get("context") == "1",
                        weights=weights,
                        output=ROMFS if romfs else get("output"), reuse=Path(get("reuse")) if reuse else None,
                        selection=tuple(sorted(self.selection)), column=get("column"))

    def progress_page(self):
        t = self.t
        self.heading(t(*TASKS[self.task]))
        self.label(self.inner, self.get("path"), color=SOFT)
        card = self.card(pad=22, gap=(16, 8))
        line = self.row(card, gap=0)
        self.percent = tk.Label(line, bg=CARD, fg=ACCENT, font=("Segoe UI", 19, "bold"))
        self.percent.pack(side="right", padx=(16, 0))
        self.phase = self.label(line, "", size=14, bold=True)
        self.progress = ttk.Progressbar(card, maximum=100, mode="indeterminate")
        self.progress.pack(fill="x", pady=12)
        self.detail = self.label(card, "", color=SOFT, size=11)
        if self.task in ("preview", "export", "name"):
            s = self.settings()
            self.divider(card)
            self.label(card, self.translation_summary(s), color=SOFT)
            if self.task != "name":
                self.label(card, self.counts(self.inspection), bold=True)

    def footer(self):
        t = self.t
        self.status = tk.Label(self.foot, bg=CARD, fg=SOFT, anchor="w", justify="left", wraplength=430)
        self.status.grid(column=0, row=0, sticky="ew", padx=(0, 10))
        self.status.bind("<Configure>", wrap)
        if self.task:
            if self.demo:
                self.progress = ttk.Progressbar(self.foot, maximum=100, mode="indeterminate")
                self.progress.grid(column=0, row=1, sticky="ew", pady=(5, 0), padx=(0, 16))
            self.progress.start(18)
            if self.demo or self.task == "name" or (self.task in ("preview", "export") and
                             (self.get("method") == NEW or self.get("rewrite") == "on")):
                label = t("Arrêter", "Stop") if self.demo or self.task == "name" else "Pause"
                self.pause = self.button(self.foot, label, self.request_pause, always=True)
                self.pause.grid(column=2, row=0, rowspan=2)
                if self.stop.is_set():
                    self.pause.configure(state="disabled")
            self.update_progress()
            return
        if self.error:
            self.status.configure(text=t(*self.error), fg=ERROR)
        elif self.demo:
            complete = self.demo.audit is not None
            msg = t("Le jury a terminé sa sélection.", "The judge has finished selecting.") if complete else t(
                "Démo arrêtée.", "Demo stopped.")
            self.status.configure(text=msg, fg=GREEN)
        elif self.paused:
            self.status.configure(text=t("En pause. Les lots terminés sont sauvegardés.",
                                         "Paused. Completed batches have been saved."))
        elif self.step == 0 and not self.get("path"):
            self.status.configure(text=t("Traitement local   ·   Utilise uniquement des fichiers que tu as le droit de modifier. Les originaux restent intacts.",
                                         "Local processing   ·   Only use files you have permission to modify. The originals stay intact."))
        else:
            hints = [t("Vérification locale, sans traduction. Utilise uniquement des fichiers que tu as le droit de modifier.",
                       "Local check only. Use only files you have permission to modify."),
                     t("Tu pourras vérifier les textes avant de lancer.", "Review the texts before starting."),
                     t("Résultats enregistrés dans local/results/.", "Results saved in local/results/.")
                     if self.result else t("Les originaux resteront intacts.", "Your originals stay intact.")]
            self.status.configure(text=hints[self.step])
        if self.demo:
            self.button(self.foot, t("Retour", "Back"), self.leave_demo).grid(row=0, column=1, padx=8)
            self.primary = self.button(self.foot, t("Relancer la démo", "Run again"),
                                       self.start_demo, "Go.TButton")
            self.primary.grid(row=0, column=2)
            return
        if self.step:
            self.button(self.foot, t("Retour", "Back"), lambda: self.go(self.step-1)).grid(row=0, column=1, padx=8)
        if self.step == 0:
            label, action = t("Vérifier et continuer", "Check and continue"), lambda: self.run("inspect")
        elif self.step == 1:
            label, action = t("Voir le récapitulatif", "Review settings"), self.review
        elif self.result:
            label, action = t("Ouvrir les résultats", "Open results"), self.open_result
        elif self.paused:
            label, action = t("Reprendre", "Resume"), lambda: self.run(self.paused)
        else:
            mod = self.get("game") == ROMFS_FOLDER or self.get("output") == ROMFS
            if self.get("method") == REUSE:
                label = t("Créer le mod", "Create mod") if mod else t("Créer les fichiers", "Create files")
            else:
                label = t("Traduire et créer le mod", "Translate & create mod") if mod else t("Traduire et exporter", "Translate & export")
            action = lambda: self.run("export")
        self.primary = self.button(self.foot, label + "   →", action, "Go.TButton")
        if self.step or self.get("path"):
            self.primary.grid(row=0, column=2)
        if self.step == 0 and (not self.get("path") or
                               (self.get("game") == ROMFS_FOLDER and not self.selection)):
            self.primary.configure(state="disabled")

    def review(self):
        try:
            s = self.settings()
        except FormError as exc:
            self.error = exc.args
            self.render(True)
            return
        if s.reuse:
            self.run("preview")
        else:
            self.go(2)

    def request_pause(self):
        self.stop.set()
        if hasattr(self, "pause") and self.pause.winfo_exists():
            self.pause.configure(state="disabled")
        self.update_progress()

    def close(self):
        if not self.task:
            self.root.destroy()
        elif self.demo or self.task == "name":
            self.closing = True
            self.request_pause()
        elif self.task in ("export", "preview") and (self.get("method") == NEW or self.get("rewrite") == "on"):
            self.request_pause()
        else:
            self.closing = True
            self.update_progress()

    def try_examples(self, short):
        self.short_preview = short
        self.run("preview")

    def run(self, action):
        if self.task:
            return
        try:
            if action == "demo":
                selection = self.demo
            elif action == "discover":
                selection = Path(self.get("path"))
            else:
                selection = self.settings(action == "inspect")
        except FormError as exc:
            self.error = exc.args
            self.render(True)
            return
        if action in ("preview", "export", "name") and selection.rewrite and not self.has_editor:
            self.error = ("Qwen3 manque. Ouvre Installation et sélectionne Qwen3, puis relance BGT.",
                          "Qwen3 is missing. Open Setup, include Qwen3 and restart BGT.")
            self.render(True)
            return
        if action in ("discover", "inspect", "preview", "name") and not self.confirm_rights():
            return
        if action == "export":
            if not self.confirm_export():
                return
            self.rights_confirmed = True
        if action == "preview" and (not selection.reuse or selection.rewrite) and not self.confirm_compute(selection):
            return
        short = action == "preview" and not selection.reuse and self.short_preview
        self.task = action
        self.error = self.progress_info = None
        self.stop.clear()
        self.render()

        def notify(n, msg):
            self.events.put(("progress", (n, msg)))

        def on_pass(values, languages):
            self.events.put(("pass", (values, languages)))

        retry_name = self.retry_name
        samples = self.inspection.get("names", {}).get(retry_name, []) if action == "name" else []

        def work():
            try:
                if action == "discover":
                    result = discover_romfs(selection, self.base)
                elif action == "demo":
                    result = selection.run(notify, self.stop.is_set, on_pass)
                elif action == "name":
                    from comedy import regenerate
                    result = regenerate(selection, retry_name, samples, self.base, notify, self.stop.is_set)
                else:
                    result = execute(selection, action, notify, self.stop.is_set, base=self.base,
                                     short_preview=short)
                self.events.put(("done", result))
            except InterruptedError:
                self.events.put(("paused", None))
            except FormError as exc:
                self.events.put(("error", exc.args))
            except Exception as exc:
                self.events.put(("error", diagnostic(exc)))
        threading.Thread(target=work, daemon=True).start()

    def percent_text(self, n):
        return f"{n:.1f}".replace(".", self.t(",", ".")) + self.t(" %", "%")

    def update_progress(self):
        t = self.t
        n, detail = self.progress_info or (0, "")
        if self.demo:
            if detail.startswith("Comédie · Qwen3"):
                phase, stage = progress_detail(self.lang, "demo", detail)
                msg = phase + ("   ·   " + stage if stage else "")
            elif self.demo.passes:
                route, step = divmod(len(self.demo.passes)-1, self.demo.settings.steps)
                msg = t("Parcours ", "Route ") + f"{route+1}/{len(self.demo.routes)}"
                msg += t("   ·   Passage ", "   ·   Pass ") + f"{step+1}/{self.demo.settings.steps}"
            else:
                msg = progress_text(self.lang, detail) if detail else t("Démarrage de M2M100…", "Starting M2M100…")
        else:
            phase, detail = progress_detail(self.lang, self.task, detail)
            self.phase.configure(text=phase)
            self.detail.configure(text=detail)
            self.percent.configure(text=self.percent_text(n) if n else "")
            if self.task in ("preview", "export") and (self.get("method") == NEW or self.get("rewrite") == "on"):
                msg = t("La pause prend effet à la fin du lot en cours.",
                        "Pausing takes effect after the current batch.")
            else:
                msg = t("Traitement local. Les originaux restent intacts.",
                        "Processing locally. Your originals stay intact.")
        if n:
            self.progress.stop()
            self.progress.configure(mode="determinate", value=n)
        if self.stop.is_set() and (self.demo or self.task == "name"):
            msg = t("Arrêt en cours…", "Stopping…")
        elif self.closing:
            msg = t("Fermeture après vérification…", "Closing after verification…")
        elif self.stop.is_set():
            msg = t("Pause demandée après le lot en cours…", "Pausing after the current batch…")
        self.status.configure(text=msg)

    def poll(self):
        while not self.events.empty():
            kind, value = self.events.get_nowait()
            if kind == "hardware":
                self.cards = value
                if self.step == 2 and not self.task and not self.demo:
                    self.render(True)
                continue
            if kind == "progress":
                self.progress_info = value
                self.update_progress()
                continue
            if kind == "pass":
                # Follow the latest pass unless the reader is reviewing an earlier one.
                follow = self.demo.selected >= len(self.demo.passes)-1
                self.demo.passes.append(value)
                self.show_pass(len(self.demo.passes)-1 if follow else self.demo.selected)
                self.update_progress()
                break
            action, self.task = self.task, None
            if self.closing:
                self.root.destroy()
                return
            if kind == "error":
                self.error = value
            elif action == "name" and kind == "paused":
                self.stop.clear()
            elif action == "name":
                self.render(True)
                if not value:
                    self.status.configure(text=self.t("Aucune autre proposition valide.", "No other valid suggestion."))
                panels.dictionary(self)
                continue
            elif action == "demo":
                if kind == "done" and not self.stop.is_set():
                    self.demo.audit = value
                    if self.demo.selected == len(self.demo.passes)-1:
                        self.demo.selected = None
                self.stop.clear()
            elif kind == "paused":
                self.paused = action
            elif action == "discover":
                self.hints = {name: language_hint(name, LANGUAGES) for name in value}
                if len(value) == 1:
                    name = value[0]
                    self.selection.add(name)
                    if self.hints[name]:
                        self.v["src"].set(self.hints[name])
            elif action == "inspect":
                if self.corpus != value["corpus"]:
                    if value["saved_seed"] is not None:
                        self.v["seed"].set(str(value["saved_seed"]))
                    elif self.corpus is not None:
                        self.reroll()
                    self.corpus = value["corpus"]
                self.inspection = value
                self.step = 1
            else:
                self.paused = None
                self.step = 2
                self.preview = value
                self.result = value["output"]
            self.render()
        self.timer = self.root.after(100, self.poll)

    def open_result(self):
        if not self.result:
            return
        try:
            if hasattr(os, "startfile"):
                os.startfile(self.result)
                return
        except OSError:
            pass
        self.error = (f"Dossier de sortie — {self.result}", f"Output folder — {self.result}")
        self.render()


if __name__ == "__main__":
    window = tk.Tk()
    if "--check" in sys.argv:
        window.withdraw()
    app = App(window)
    if "--check" in sys.argv:
        for app.lang in ("fr", "en"):
            app.render()
        window.destroy()
    else:
        app.probe()
        window.mainloop()

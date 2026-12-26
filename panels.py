"""Small modal tools for the desktop wizard. All project data stays local."""
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

import bgt
import glossary
import hardware
from ui_style import AMBER, BG, CARD, ERROR, GREEN, NAVY, SAND, SEA, SOFT, ScrollArea


def window(app, title):
    box = tk.Toplevel(app.root, bg=BG)
    box.transient(app.root)
    box.title(title)
    width = min(round(740*app.scale), box.winfo_screenwidth()-32)
    height = min(round(680*app.scale), box.winfo_screenheight()-90)
    box.minsize(min(width, round(540*app.scale)), min(height, 350))
    x = app.root.winfo_rootx() + (app.root.winfo_width()-width)//2
    y = app.root.winfo_rooty() + (app.root.winfo_height()-height)//2
    box.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
    box.columnconfigure(0, weight=1)
    box.rowconfigure(1, weight=1)
    header = tk.Frame(box, bg=NAVY, padx=20, pady=10)
    header.grid(row=0, sticky="ew")
    app.label(header, title, size=15, color=CARD, bold=True)
    area = ScrollArea(box, pad=20)
    area.grid(row=1, sticky="nsew")
    buttons = tk.Frame(box, bg=CARD, padx=20, pady=12)
    buttons.grid(row=2, sticky="ew")
    box.bind("<Escape>", lambda _: box.destroy())
    box.grab_set()
    return box, area.inner, buttons


def install(app):
    t = app.t
    panel, body, line = window(app, t("Installation et matériel", "Setup and hardware"))
    info = hardware.status()
    app.label(body, t("Composants locaux", "Local components"), size=13, bold=True)
    app.label(body, t("BGT détecte les fichiers et vérifie leurs empreintes avant utilisation.",
                      "BGT detects files and checks their hashes before use."), color=SOFT)
    parts = app.card(body, pad=12)
    for name, detail, ok in [
            ("M2M100", t("Traduction · 1,94 Go", "Translation · 1.94 GB"), info["M2M100"]),
            ("Qwen3", t("Reformulation et jury Comédie · 8 Go", "Rewriting and Comedy judge · 8 GB"), info["Qwen3"]),
            ("Python", ", ".join(info["missing"]) or t("Dépendances", "Dependencies"), not info["missing"]),
            ("uv", t("Assistant d’installation", "Setup tool"), info["uv"])]:
        row = app.row(parts, gap=2)
        tk.Label(row, text=name, width=11, anchor="w", font=("Segoe UI", 10, "bold"), bg=CARD,
                 fg=NAVY).pack(side="left")
        tk.Label(row, text=t("Détecté", "Detected") if ok else t("Manquant", "Missing"),
                 bg=SEA if ok else SAND, fg=GREEN if ok else AMBER, width=11, pady=3,
                 font=("Segoe UI", 10, "bold")).pack(side="right", padx=(8, 0))
        app.label(row, detail, color=SOFT)
    app.label(body, t("Disque libre", "Free disk space") + f"   ·   {info['disk']:.1f} " + t("Gio", "GiB"),
              bold=True, size=12, color=AMBER if info["disk"] < 25 else NAVY, gap=(10, 2))
    app.label(body, t("Prévois 25 Gio pour une installation complète et de l’espace en plus pour les pilotes, projets et sauvegardes.",
                      "Allow 25 GiB for full setup and extra space for drivers, projects and checkpoints."))
    app.label(body, t("Moteur de calcul", "Compute engine"), bold=True, size=12, gap=(10, 2))
    app.label(body, t("Auto conserve PyTorch ou installe sa version CPU. Choisis CUDA pour NVIDIA ou ROCm "
                      "pour AMD si ton matériel et tes pilotes sont compatibles.",
                      "Auto keeps PyTorch or installs the CPU build. Choose CUDA for NVIDIA or ROCm for AMD "
                      "if your hardware and drivers are compatible."))
    notice, warn = hardware.assessment(bgt.Settings(Path("."), rewrite=True), app.cards, app.ram, app.lang)
    app.note(t("Avec Qwen3", "With Qwen3"), notice, warn=warn, parent=body)
    app.label(body, t("Install.cmd propose aussi Qwen3. Seule l’installation nécessite Internet.",
                      "Install.cmd also offers Qwen3. Only setup requires Internet."), bold=True)

    def start():
        if not messagebox.askokcancel("Install.cmd", t(
                "Fermer BGT et ouvrir l’assistant d’installation en ligne ? Il peut télécharger Python, "
                "les dépendances et les modèles choisis. Les réglages non enregistrés seront perdus.",
                "Close BGT and open online setup? It can download Python, dependencies and the models "
                "you choose. Unsaved settings will be lost."), parent=panel, default="cancel"):
            return
        try:
            os.startfile(str(Path(__file__).with_name("Install.cmd")))
        except (OSError, AttributeError):
            messagebox.showerror("Install.cmd", t("Ouvre Install.cmd depuis le dossier de BGT.",
                                                   "Open Install.cmd from the BGT folder."), parent=panel)
            return
        app.root.destroy()

    close = app.button(line, t("Fermer", "Close"), panel.destroy)
    close.pack(side="left")
    close.focus_set()
    app.button(line, t("Ouvrir Install.cmd…", "Open Install.cmd…"), start, "Go.TButton").pack(side="right")


def dictionary(app):
    t = app.t
    try:
        s = app.settings()
        path = glossary.location(app.base, s)
        data = glossary.load(path)
    except (ValueError, OSError):
        messagebox.showerror("BGT", t("Vérifie les réglages et le dictionnaire local.",
                                       "Check your settings and local dictionary."), parent=app.root)
        return
    detected = app.inspection.get("names", {})
    panel, body, buttons = window(app, t("Dictionnaire du projet", "Project dictionary"))
    app.label(body, t("Noms récurrents", "Recurring names"), size=13, bold=True)
    app.label(body, t("Un nom par personnage, lieu ou objet. Pour le conserver tel quel, saisis-le dans les deux colonnes.",
                      "One name per character, place or item. Enter it in both columns to keep it unchanged."))
    app.label(body, t("Saisis le nom sans titre. Les entrées grisées ne servent qu’en mode Dictionnaire seul.",
                      "Enter the name without its title. Gray entries apply in Dictionary only mode."), color=SOFT)
    frame = app.row(body)
    tree = ttk.Treeview(frame, columns=("name", "alias", "state"), show="headings", selectmode="browse", height=7)
    def adjust_rows(event):
        if event.widget is panel:
            rows = max(3, min(7, round((event.height/app.scale-400)/32)))
            if rows != int(tree["height"]):
                tree.configure(height=rows)

    panel.bind("<Configure>", adjust_rows)
    tree.tag_configure("inactive", foreground=SOFT, background=BG)
    for col, label in [("name", t("Nom source", "Source")), ("alias", t("Nom retenu", "Alias")),
                       ("state", t("Utilisation", "Usage"))]:
        tree.heading(col, text=label, anchor="w")
        tree.column(col, width=185, minwidth=100)
    bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    name, alias = tk.StringVar(panel), tk.StringVar(panel)
    left, right = app.columns(body)
    for group, var, title in ((left, name, t("Nom source", "Source name")), (right, alias, t("Nom retenu", "Alias"))):
        app.label(group, title, bold=True)
        ttk.Entry(group, textvariable=var, width=14).pack(fill="x")
    status = app.label(buttons, t("Sélectionne une ligne ou ajoute un nom ci-dessus.",
                                  "Select a row or add a name above."), color=SOFT, gap=(0, 8))

    def refresh():
        tree.delete(*tree.get_children())
        ignored = set(app.inspection.get("rejected_names", ()))
        active = glossary.automatic(data, detected, ignored) if s.memory == "auto" else data
        stored = {glossary.key(n) for n in data}
        suggestions = {n for n in detected if glossary.key(n) not in stored}
        for n in sorted(data.keys() | suggestions, key=str.casefold):
            tags = ("inactive",) if n in data and n not in active else ()
            usage = t("Manuel uniquement", "Manual only") if tags else (
                t("Enregistré", "Saved") if n in data else t("Détecté", "Detected"))
            tree.insert("", "end", values=(n, data.get(n, "—"), usage), tags=tags)
        name.set("")
        alias.set("")

    def pick(_):
        if tree.selection():
            n = str(tree.item(tree.selection()[0], "values")[0])
            name.set(n)
            alias.set(data.get(n, ""))
            if "inactive" in tree.item(tree.selection()[0], "tags"):
                status.configure(text=t("Entrée conservée mais ignorée en détection automatique.",
                                        "Entry saved but ignored in automatic detection."), fg=AMBER)
            else:
                status.configure(text=(detected.get(n) or [""])[0][:120], fg=SOFT)

    def edit(remove=False):
        n = name.get().strip()
        modified = dict(data)
        if remove:
            modified.pop(n, None)
        else:
            modified[n] = alias.get().strip()
        try:
            with bgt.lock_job(path.parent):
                if glossary.load(path) != data:
                    raise OSError
                glossary.save(path, modified)
        except (ValueError, OSError):
            status.configure(text=t("Vérifie les doublons, les lettres et les accès. Rouvre en cas de modification.",
                                    "Check duplicates, letters and permissions. Reopen if another edit was made."), fg=ERROR)
            return
        data.clear()
        data.update(modified)
        refresh()
        status.configure(text=t("Enregistré sur ce poste.", "Saved locally."), fg=GREEN)

    def reroll():
        n = name.get().strip()
        if not glossary.valid(n):
            status.configure(text=t("Sélectionne un nom.", "Select a name."), fg=ERROR)
            return
        if not app.confirm_compute(s):
            return
        panel.destroy()
        app.retry_name = n
        app.run("name")

    tree.bind("<<TreeviewSelect>>", pick)
    refresh()
    app.button(buttons, t("Enregistrer", "Save"), edit, "Go.TButton").pack(side="left")
    app.button(buttons, t("Autre nom", "Reroll"), reroll).pack(side="left", padx=5)
    app.button(buttons, t("Effacer", "Remove"), lambda: edit(True), "Remove.TButton").pack(side="left")
    app.button(buttons, t("Fermer", "Close"), panel.destroy).pack(side="right")
    if tree.get_children():
        tree.focus(tree.get_children()[0])
    tree.focus_set()

import gc
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import comedy
import demo
import glossary
import hardware
import panels
import presets
from bgt import Settings
from app import App, FormError, GENERIC, LANGUAGES, NEW, REUSE, ROMFS, number
from romfs import ROMFS_FOLDER
from ui_text import NAMES, diagnostic, preference, progress_detail, progress_text, remember


def descendants(parent, kind):
    for child in parent.winfo_children():
        if isinstance(child, kind):
            yield child
        yield from descendants(child, kind)


class UIHelpers(unittest.TestCase):
    def test_worker_stages_and_advice(self):
        for lang, stage, retries in (("fr", "Seconde lecture", "Réessais"), ("en", "Second reading", "Retries")):
            title, detail = progress_detail(lang, "export", "Comédie · Qwen3 · 2/3 · 7/15")
            self.assertIn(stage, title)
            self.assertIn("7/15", detail)
            title, detail = progress_detail(lang, "preview",
                "Comédie · 3/5 · CPU   ·   2/4   fr → es   ·   7/16   ·   Boucles 1 · Réessais 2 · Replis 0")
            self.assertIn("3/5", title)
            self.assertIn("2/4", detail)
            self.assertIn(retries + " 2", detail)
            title, detail = progress_detail(lang, "preview", "Comédie · Noms 1/2 · CPU")
            self.assertIn("Noms récurrents" if lang == "fr" else "Recurring names", title)
            self.assertIn("1/2", title)
            opts = Settings(Path("dialogue.txt"), mode="comedy")
            self.assertTrue(hardware.assessment(opts, [["Test", 4]], 8, lang)[1])
            self.assertFalse(hardware.assessment(opts, [["Test", 16]], 32, lang)[1])

    def test_share_only_valid_settings(self):
        opts = Settings(Path("personal.txt"), field="private-name", column="other-data",
                        selection=("path/to/source.txt",), src="en", dst="fr", device="3",
                        steps=100, batch=256, seed=4294967295)
        code = presets.encode(opts)
        self.assertEqual(code, "BGT1-en-fr-100-chaos-256-4294967295")
        self.assertEqual(presets.decode(code)["seed"], "4294967295")
        self.assertEqual(presets.decode(code)["rewrite"], "off")
        edited = presets.encode(Settings(Path("a"), steps=1, rewrite=True))
        self.assertEqual(presets.decode(edited)["rewrite"], "on")
        self.assertEqual(presets.encode(Settings(Path("a"), steps=1)), "BGT1-fr-fr-1-chaos-24-off")
        self.assertEqual(presets.encode(Settings(Path("b"), mode="standard", seed=77)),
                         "BGT1-fr-fr-5-standard-24-off")
        self.assertRaises(ValueError, presets.encode, Settings(Path("c"), reuse=Path("d")))
        for bad in (code+"-extra", code+"\n", code.replace("100", "101"), code.replace("256", "0"),
                    code.replace("en-", "zz-"), code.replace("chaos", "standard"),
                    code[:-1]+"6", code.replace("BGT1", "BGT2"), code.replace("256", "999")):
            self.assertRaises(ValueError, presets.decode, bad)

    def test_preference_and_languages(self):
        self.assertEqual(set(NAMES), set(LANGUAGES))
        self.assertTrue(all(fr and en for fr, en in NAMES.values()))
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            self.assertEqual(preference(base), "fr")
            remember(base, "en")
            self.assertEqual(preference(base), "en")
            (base/"interface.txt").write_text("invalid")
            self.assertEqual(preference(base), "fr")
        self.assertEqual(progress_text("en", "Chargement sur CPU…"), "Loading model on CPU…")
        self.assertIn("column", diagnostic(ValueError("Colonne absente ou ambiguë — test"))[1])
        self.assertRaises(FormError, number, "101", 1, 100, "Passages", "Passes")
        self.assertRaises(FormError, number, "NaN", 1, 100, "Passages", "Passes")


class WizardTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        try:
            self.window = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display unavailable")
        self.window.withdraw()
        self.addCleanup(self.close_window)
        warning = patch("app.messagebox.askokcancel", return_value=True)
        self.confirm = warning.start()
        self.addCleanup(warning.stop)
        components = patch("hardware.status", return_value=dict(
            missing=["sentencepiece"], M2M100=True, Qwen3=False, uv=True, disk=55.0))
        components.start()
        self.addCleanup(components.stop)
        # Exercise the installed defaults without depending on local weights.
        with patch("app.model_available", return_value=True):
            self.ui = App(self.window, self.root/"local")

    def close_window(self):
        # The confirmation mock keeps the Tk parent in its recorded arguments.
        # Release it here, before the next Comedy worker collects cycles.
        self.confirm.reset_mock()
        self.window.destroy()
        self.ui = self.window = None
        gc.collect()

    def wait(self, timeout=5):
        start = time.monotonic()
        while self.ui.task and time.monotonic() - start < timeout:
            self.window.update()
            time.sleep(.01)
        self.assertIsNone(self.ui.task)

    def test_packed_regional_selection(self):
        from test_sarc import example
        for region in ("EUfr", "USfr"):
            folder = self.root/"romfs"/region
            folder.mkdir(parents=True)
            (folder/"text.szs").write_bytes(example())
        ui = self.ui
        ui.select("game", ROMFS_FOLDER)
        ui.choose_path(self.root/"romfs")
        self.wait()
        self.assertFalse(ui.error)
        quick = ui.fields["quick"]
        quick.current(quick["values"].index("Français · EUfr"))
        quick.event_generate("<<ComboboxSelected>>")
        self.window.update()
        self.assertEqual(ui.selection, {"EUfr/text.szs"})
        self.assertEqual(ui.get("src"), "fr")
        ui.primary.invoke()
        self.wait()
        self.assertEqual(ui.step, 1, ui.error)
        self.assertEqual(ui.inspection["packed_msbt"], 1)
        self.assertIn("MSBT", ui.counts(ui.inspection))
        ui.switch("en")
        self.assertIn("archived MSBT", ui.counts(ui.inspection))
        ui.go(0)
        ui.select("game", GENERIC)
        ui.choose_path(self.root/"romfs/EUfr/text.szs")
        self.assertEqual(ui.get("fmt"), "MSBT")

    def generic(self):
        ui = self.ui
        p = self.root/"sample.json"
        p.write_text('[{"id":1,"text":"Welcome {player}"}]')
        ui.select("game", GENERIC)
        ui.choose_path(p)
        self.assertEqual(ui.get("fmt"), "JSON")
        self.assertIn("field", ui.fields)
        ui.primary.invoke()
        self.wait()
        self.assertEqual(ui.step, 1, ui.error)
        return ui

    def test_direct_source_actions_and_cancel(self):
        ui = self.ui
        ui.switch("en")
        buttons = {b["text"]: b for b in descendants(ui.inner, ttk.Button)}
        with patch("app.filedialog.askopenfilename", return_value=""):
            buttons["Choose file…"].invoke()
        self.assertEqual(ui.get("game"), ROMFS_FOLDER)
        path = self.root/"sample.txt"
        path.write_text("A turtle is waiting outside.")
        with patch("app.filedialog.askopenfilename", return_value=str(path)):
            buttons["Choose file…"].invoke()
        self.assertEqual(ui.get("game"), GENERIC)
        self.assertEqual(ui.get("fmt"), "TXT")
        next(b for b in descendants(ui.inner, ttk.Button) if b["text"] == "Change source").invoke()
        self.assertFalse(ui.get("path"))
        with patch("app.filedialog.askdirectory", return_value=str(self.root)):
            next(b for b in descendants(ui.inner, ttk.Button) if b["text"] == "Choose folder…").invoke()
        self.assertEqual(ui.get("game"), GENERIC)
        self.assertFalse(ui.task)

    def test_rights_gate_precedes_inspection_and_preview(self):
        ui = self.ui
        path = self.root/"rights.txt"
        path.write_text("A fictional sentence.")
        ui.select("game", GENERIC)
        ui.choose_path(path)
        self.confirm.return_value = False
        with patch("app.execute") as run:
            ui.run("inspect")
            run.assert_not_called()
        self.assertIsNone(ui.task)
        self.assertFalse(ui.rights_confirmed)
        self.assertIn(ui.t("droit", "right"), self.confirm.call_args.args[1])
        self.assertEqual(self.confirm.call_args.kwargs["default"], "cancel")

        self.confirm.return_value = True
        self.assertTrue(ui.confirm_rights())
        self.confirm.reset_mock()
        self.assertTrue(ui.confirm_rights())
        self.confirm.assert_not_called()

        ui.rights_confirmed = False
        self.confirm.return_value = False
        with patch("app.execute") as run:
            ui.run("preview")
            run.assert_not_called()
        self.assertIsNone(ui.task)
        self.assertIn(ui.t("droit", "right"), self.confirm.call_args.args[1])

    def test_resize_and_focus_reveal(self):
        ui = self.generic()
        window = ui.root
        window.attributes("-alpha", 0)
        minimum, height = window.minsize()
        window.geometry(f"{minimum}x{height}")
        window.deiconify()
        window.update()
        ui.controls["mode", "comedy"].invoke()
        window.update()
        ui.toggle()
        window.update()
        initial = ui.settings()
        for widget in [ui.fields["src"], ui.fields["weight4"], ui.fields["dst"]]:
            widget.event_generate("<FocusIn>")
            window.update()
            y = widget.winfo_rooty()-ui.canvas.winfo_rooty()
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(y+widget.winfo_height(), ui.canvas.winfo_height())
        for button in ui.controls.values():
            self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth(), button["text"])
        window.geometry(f"{minimum*4}x{height+200}")
        window.update()
        window.geometry(f"{minimum}x{height}")
        window.update()
        self.assertTrue(ui.inner.winfo_viewable())
        self.assertEqual(ui.canvas.canvasx(0), 0)
        focus = ui.controls["lang", "en"]
        for _ in range(50):
            focus = focus.tk_focusNext()
            if focus == ui.fields["weight4"]:
                break
        self.assertEqual(focus, ui.fields["weight4"])
        self.assertEqual(ui.settings(), initial)

    def test_dictionary_shows_saved_and_ignored_entries(self):
        ui = self.generic()
        ui.select("mode", "comedy")
        ui.inspection["names"] = {"Alice": ["Hello, Alice."]}
        ui.inspection["rejected_names"] = ["martin"]
        path = glossary.location(ui.base, ui.settings())
        glossary.save(path, {"Martin": "Colin"})
        for lang, inactive in (("fr", "Manuel uniquement"), ("en", "Manual only")):
            ui.switch(lang)
            panels.dictionary(ui)
            panel = ui.root.grab_current()
            tree = next(descendants(panel, ttk.Treeview))
            stored = next(i for i in tree.get_children() if tree.item(i, "values")[0] == "Martin")
            self.assertIn("inactive", tree.item(stored, "tags"))
            self.assertEqual(tree.item(stored, "values")[2], inactive)
            tree.selection_set(stored)
            ui.root.update()
            self.assertEqual([entry.get() for entry in descendants(panel, ttk.Entry)], ["Martin", "Colin"])
            panel.destroy()
        self.assertEqual(glossary.load(path), {"Martin": "Colin"})

    def test_live_progress_and_language_switch(self):
        ui = self.generic()
        ui.review()

        def fake_run(settings, action, notify, stopped, **kwargs):
            notify(42.5, "Comédie · Qwen3 · 3/3 · 2/4")
            if ui.stop.wait(5):
                raise InterruptedError

        with patch("app.execute", side_effect=fake_run):
            ui.try_examples(False)
            deadline = time.monotonic() + 3
            while not ui.progress_info and time.monotonic() < deadline:
                self.window.update()
                time.sleep(.01)
            self.assertEqual(ui.percent["text"], "42,5 %")
            self.assertIn("Vote final", ui.phase["text"])
            ui.switch("en")
            self.assertEqual(ui.percent["text"], "42.5%")
            self.assertIn("Final vote", ui.phase["text"])
            self.assertEqual(float(ui.progress["value"]), 42.5)
            ui.pause.invoke()
            self.wait()
        self.assertEqual(ui.paused, "preview")
        self.assertIn("Resume", ui.primary["text"])

    def test_new_translation_defaults_and_seeds(self):
        ui = self.generic()
        opts = ui.settings()
        self.assertEqual((opts.src, opts.dst, opts.mode, opts.steps, opts.batch, opts.device, opts.rewrite),
                         ("fr", "fr", "comedy", 5, 24, "auto", True))
        self.assertEqual(opts.candidates, 5)
        self.assertIn("memory", ui.fields)
        self.assertIn("context", ui.fields)
        self.assertNotIn(opts.seed, (None, 42))
        saved = self.root/"local"/"jobs"/("a"*64)
        saved.mkdir(parents=True)
        job = dict(corpus=ui.inspection["corpus"], mode="chaos", seed=0, languages=["en", "fr"], preview=False)
        (saved/"manifest.json").write_text(json.dumps(job))
        for i, changes in enumerate((dict(seed=12, preview=True), dict(seed=13, mode="standard"),
                                     dict(seed=14, languages=["fr"]), dict(seed=-1))):
            folder = saved.parent/str(i).zfill(64)
            folder.mkdir()
            (folder/"manifest.json").write_text(json.dumps(dict(job, **changes)))
        ui.v["seed"].set("123")
        ui.go(0)
        ui.primary.invoke()
        self.wait()
        self.assertEqual(ui.settings().seed, 123)
        ui.go(0)
        other = self.root/"other.txt"
        other.write_text("Birds can swim in the sky.")
        ui.choose_path(other)
        ui.primary.invoke()
        self.wait()
        self.assertNotIn(ui.settings().seed, (None, 42, 123))
        self.assertIsNone(ui.inspection["saved_seed"])
        ui.go(0)
        self.assertEqual(self.generic().settings().seed, 0)

    def test_comedy_explanations_profiles_and_hardware(self):
        ui = self.generic()
        for lang in ("fr", "en"):
            ui.switch(lang)
            for mode in ("standard", "chaos", "comedy"):
                with patch.object(ui, "note", wraps=ui.note) as draw:
                    ui.select("mode", mode)
                    ui.render()
                    self.assertIn("M2M100", str(draw.call_args_list))
            ui.select("memory", "auto")
            hint = ui.t("nouveaux noms", "new names")
            for count in ("1", "3", "5", "8"):
                ui.select("candidates", count)
                self.assertEqual(ui.settings().candidates, int(count))
                self.assertEqual(hint in ui.tip["text"], count != "1")
                if count != "1":
                    self.assertIn(ui.t("8 traductions", "8 passes"), ui.tip["text"])
            ui.v["steps"].set(str(comedy.NAME_STEPS))
            ui.step_hint()
            self.assertNotIn(hint, ui.tip["text"])
            with patch.object(ui, "confirm_export", return_value=False):
                ui.v["steps"].set("1")
                ui.review()
                self.assertIsNotNone(ui.error)
            ui.v["steps"].set("5")
            ui.select("context", "0")
            ui.select("memory", "manual")
            self.assertNotIn(hint, ui.tip["text"])
            ui.v["weight2"].set("3")
            settings = ui.settings()
            self.assertTrue(settings.rewrite)
            self.assertFalse(settings.context)
            self.assertEqual(settings.weights[2], 3)
            with patch("app.simpledialog.askstring", return_value=presets.encode(settings)):
                ui.select("mode", "standard")
                ui.import_code()
                self.assertEqual(ui.settings(), settings)
            for dialog in (panels.install, panels.dictionary):
                dialog(ui)
                ui.root.update_idletasks()
                self.assertIsInstance(ui.root.grab_current(), tk.Toplevel)
                ui.root.grab_current().destroy()
            ui.review()
            self.assertEqual(ui.step, 2)
            self.confirm.return_value = False
            for action in ("preview", "export"):
                with patch("app.execute") as run:
                    ui.run(action)
                    self.assertIn("VRAM", self.confirm.call_args.args[1])
                    run.assert_not_called()
            ui.go(1)

    def test_default_without_qwen_is_usable(self):
        window = tk.Toplevel(self.window)
        window.withdraw()
        self.addCleanup(window.destroy)
        with patch("app.model_available", return_value=False):
            ui = App(window, self.root/"without-qwen")
        self.assertEqual(ui.get("mode"), "chaos")
        self.assertEqual(ui.get("rewrite"), "off")

    def test_comedy_missing_editor_and_back_to_source(self):
        ui = self.generic()
        ui.has_editor = False
        ui.select("mode", "comedy")
        ui.go(0)
        ui.run("inspect")
        self.wait()
        self.assertEqual(ui.step, 1)
        ui.review()
        with patch("app.execute") as run:
            ui.run("preview")
            run.assert_not_called()
        self.assertIn("Qwen3", ui.status["text"])

    def test_rewrite_settings_and_language(self):
        ui = self.generic()
        ui.select("mode", "chaos")
        ui.v["reuse"].set(str(self.root/"saved.json"))
        ui.select("method", REUSE)
        self.assertFalse(ui.settings().rewrite)
        ui.select("method", NEW)
        self.assertTrue(ui.settings().rewrite)
        ui.select("rewrite", "off")
        ui.select("method", REUSE)
        ui.select("rewrite", "on")
        for lang, label in (("en", "Local rewrite"), ("fr", "Reformulation locale")):
            with patch.object(ui, "choices", wraps=ui.choices) as draw:
                ui.switch(lang)
                ui.render()
            self.assertIn(label, str(draw.call_args_list))
            self.assertTrue({"dst", "batch", "device"}.issubset(ui.fields))
            ui.v["dst"].set(lang)
            self.assertTrue(ui.settings().rewrite)
            self.assertEqual(ui.settings().dst, lang)
            self.assertFalse(ui.settings(inspect=True).rewrite)
        ui.select("method", NEW)
        self.assertFalse(ui.settings().rewrite)

    def test_short_preview_button(self):
        ui = self.generic()
        ui.select("mode", "chaos")
        ui.select("rewrite", "off")
        ui.primary.invoke()
        for lang, title in (("en", "Try short texts"), ("fr", "Tester les textes courts")):
            ui.switch(lang)
            with patch.object(ui, "button", wraps=ui.button) as buttons:
                ui.render()
            choose = next(call.args[2] for call in buttons.call_args_list if call.args[1] == title)
            with patch("bgt.model_run", return_value=({"Welcome": "Bonjour"}, {})):
                choose()
                self.wait()
            self.assertTrue(ui.preview["short_preview"])
            self.assertEqual(ui.preview["samples"], [("Welcome", "Bonjour")])

    def test_short_preview_notice_and_quality_totals(self):
        ui = self.generic()
        ui.step = 2
        ui.preview = dict(ui.inspection, stats=dict(boucles=5, tentatives=7, replis=1, hors_cible=1))
        for lang, label, retry, warning in [
                ("fr", "Aucune phrase complète", "Nouvelles tentatives 7", "à vérifier"),
                ("en", "No complete sentences", "Retries 7", "Please review")]:
            ui.lang = lang
            with patch.object(ui, "label", wraps=ui.label) as draw:
                ui.render()
            content = " ".join(str(c.args[1]) for c in draw.call_args_list if len(c.args) > 1)
            for s in (label, retry, warning):
                self.assertIn(s, content)

    def test_change_language_and_advanced(self):
        ui = self.generic()
        self.assertNotIn("seed", ui.fields)
        ui.toggle()
        ui.v["seed"].set("2024")
        ui.v["dst"].set("it")
        ui.v["steps"].set("6")
        old = ui.settings()
        ui.switch("en")
        self.assertEqual(ui.settings(), old)
        self.assertEqual(preference(ui.base), "en")
        self.assertEqual(ui.fields["dst"].get(), "Italian (it)")
        self.assertEqual(ui.primary["text"].strip(), "Review settings   →")
        ui.roll.invoke()
        self.assertNotEqual(ui.settings().seed, old.seed)
        ui.v["steps"].set("1")
        ui.step_hint()
        self.assertTrue(ui.roll.instate(["disabled"]))
        ui.v["steps"].set("bad")
        ui.primary.invoke()
        self.assertEqual(ui.step, 1)
        self.assertIn("Pass count", ui.status["text"])
        ui.v["steps"].set("3")
        ui.select("mode", "standard")
        self.assertNotIn("seed", ui.fields)
        ui.primary.invoke()
        self.assertEqual(ui.step, 2)
        ui.switch("fr")
        self.assertEqual(ui.settings().dst, "it")

    def test_picker_is_manual(self):
        with patch.dict(os.environ, APPDATA=str(self.root)), patch(
                "app.filedialog.askdirectory", return_value="") as picker:
            self.ui.choose_folder()
            self.assertNotIn("initialdir", picker.call_args.kwargs)
        self.assertFalse(self.ui.get("path"))
        self.ui.switch("en")
        self.ui.choose_path(self.root)
        self.wait()
        self.assertTrue(self.ui.primary.instate(["disabled"]))
        self.assertIn("workspace", self.ui.status["text"])
        empty = self.root/"empty"
        empty.mkdir()
        self.ui.choose_path(empty)
        self.wait()
        self.assertTrue(self.ui.primary.instate(["disabled"]))
        self.assertIn("RomFS", self.ui.status["text"])

    def test_romfs_selection_and_export(self):
        ui = self.ui
        rom = self.root/"demo/romfs"
        for code in ("fr", "en"):
            folder = rom/"strings"/code
            folder.mkdir(parents=True)
            (folder/"dialog.json").write_text('{"line":"Welcome {player}"}')
            (folder/"menu.csv").write_text("id,name\n1,Exit\n")
        (rom/"config.json").write_text("invalid")
        self.assertEqual(ui.get("game"), ROMFS_FOLDER)
        ui.choose_path(rom.parent)
        self.wait()
        self.assertEqual(len(ui.hints), 5)
        self.assertTrue(ui.primary.instate(["disabled"]))
        quick = ui.fields["quick"]
        quick.current(quick["values"].index("Langue probable · Anglais"))
        quick.event_generate("<<ComboboxSelected>>")
        self.window.update()
        self.assertEqual(ui.selection, {"strings/en/dialog.json", "strings/en/menu.csv"})
        self.assertEqual(ui.get("src"), "en")
        ui.v["field"].set("line")
        ui.v["column"].set("name")
        settings = ui.settings()
        ui.switch("en")
        self.assertEqual(settings, ui.settings())
        self.assertEqual(len(ui.listing.curselection()), 2)
        ui.pick(["config.json"])
        ui.primary.invoke()
        self.wait()
        self.assertIn("deselect this file", ui.status["text"])
        quick = ui.fields["quick"]
        quick.current(quick["values"].index("strings/en/"))
        quick.event_generate("<<ComboboxSelected>>")
        self.window.update()
        ui.primary.invoke()
        self.wait()
        self.assertEqual(ui.step, 1, ui.error)
        self.assertEqual(ui.inspection["files"], 2)
        self.assertEqual(ui.settings().output, ROMFS)
        self.assertIn("src", ui.fields)
        ui.select("method", REUSE)
        saved = self.root/"demo.json"
        saved.write_text('{"Welcome":"Bonjour","Exit":"Sortir"}')
        ui.v["reuse"].set(str(saved))
        ui.primary.invoke()
        self.wait()
        self.assertEqual(ui.step, 2, ui.error)
        self.assertIn("Create mod", ui.primary["text"])
        ui.primary.invoke()
        self.wait()
        self.assertIsNotNone(ui.result, ui.error)
        out = ui.result/"export/Bad Game Translator/romfs/strings"
        self.assertTrue((out/"en/menu.csv").exists())
        self.assertFalse((out/"fr").exists())
        ui.go(0)
        self.assertEqual(ui.selection, set(settings.selection))
        ui.select("game", GENERIC)
        self.assertFalse(ui.selection or ui.hints)

    def test_review_and_export_without_model(self):
        ui = self.generic()
        saved = self.root/"saved.json"
        saved.write_text('{"Welcome":"Bonjour"}')
        ui.select("method", REUSE)
        self.assertNotIn("steps", ui.fields)
        ui.primary.invoke()
        self.assertIsNotNone(ui.error)
        ui.v["reuse"].set(str(saved))
        with patch("bgt.model_run", side_effect=AssertionError("unexpected inference")):
            ui.primary.invoke()
            self.wait()
            self.assertEqual(ui.step, 2, ui.error)
            self.assertEqual(ui.preview["samples"], [("Welcome", "Bonjour")])
            ui.switch("en")
            ui.primary.invoke()
            self.wait()
        self.assertTrue(ui.result, ui.error)
        text = (ui.result/"export/patch/sample.json").read_text("utf8")
        self.assertIn("Bonjour {player}", text)

    @patch("rewrite.check_model_files")
    def test_pause_resume(self, check_files):
        ui = self.generic()
        ui.select("mode", "chaos")
        initial = ui.settings()
        ui.primary.invoke()
        with patch("bgt.model_run", side_effect=InterruptedError):
            ui.primary.invoke()
            self.wait()
        ui.switch("en")
        self.assertEqual(ui.paused, "export")
        with patch("bgt.model_run", return_value=({"Welcome": "Bonjour"}, {})) as translate, \
                patch("rewrite.rewrite", return_value=({"Welcome": "Salut"}, dict(changed=1, total=1, fallback=0))) as edit:
            ui.primary.invoke()
            self.wait()
        self.assertIsNone(ui.paused)
        self.assertTrue(ui.result, ui.error)
        self.assertEqual(translate.call_args.args[0], initial)
        self.assertEqual(edit.call_args.args[:4], ({"Welcome": "Bonjour"}, "fr", "auto", 24))
        self.assertEqual(ui.preview["samples"], [("Welcome", "Salut")])

    def test_share_and_import_preserve_local_data(self):
        ui = self.generic()
        ui.v["seed"].set("2025")
        old = ui.settings()
        ui.primary.invoke()
        with patch.object(ui.root, "clipboard_clear"), patch.object(ui.root, "clipboard_append") as copy:
            ui.copy_code()
        copy.assert_called_once_with("BGT1-fr-fr-5-chaos-24-2025-qwen3-c5-auto-1-55144")
        ui.go(1)
        with patch("app.simpledialog.askstring", return_value="invalid"):
            ui.import_code()
        self.assertIsNotNone(ui.error)
        self.assertEqual(old, ui.settings())
        with patch("app.simpledialog.askstring", return_value="BGT1-en-de-4-chaos-8-37"):
            ui.import_code()
        self.assertEqual(presets.encode(ui.settings()), "BGT1-en-de-4-chaos-8-37")
        self.assertFalse(ui.settings().rewrite)
        self.assertEqual(ui.settings().path, old.path)
        self.assertEqual(ui.settings().device, old.device)
        self.assertIsNone(ui.task)

    def test_export_cancel_before_inference(self):
        ui = self.generic()
        ui.primary.invoke()
        self.confirm.return_value = False
        with patch("bgt.model_run") as model:
            ui.primary.invoke()
            self.wait()
            model.assert_not_called()
        self.assertFalse((ui.base/"results").exists())
        self.assertEqual(self.confirm.call_args.kwargs["default"], "cancel")
        self.assertIn("originaux", self.confirm.call_args.args[1])

    def test_live_demo_and_pass_history(self):
        ui = self.ui
        ui.ram, ui.cards = 32, [["Test", 16]]
        initial = {k: ui.get(k) for k in ui.v}

        def run(settings, texts, jobs, notify, stopped, preview, contexts, *, languages, on_pass, **kwargs):
            route = ui.demo.routes.index(languages) + 1
            for i, lang in enumerate(languages, 1):
                values = tuple(f"Route {route} pass {i} / {s}" for s in texts)
                on_pass(values, (lang,) * len(texts))
            return dict(zip(texts, values)), {"replis": 0}

        def judge(instruction, requests, **kwargs):
            self.assertIn(instruction, (comedy.GRADE_FR, comedy.GRADE))
            # Only one acceptable route per line, and none for the fourth.
            yes, no = ("P", "X") if instruction == comedy.GRADE_FR else ("2", "0")
            return [yes if request["line"] in winners else no for request in requests]

        with patch("demo.check_model_files"), patch("bgt.model_run", side_effect=run) as model, \
                patch("comedy.Jury.ask", side_effect=judge), patch("app.execute") as execute:
            for lang in ("fr", "en"):
                model.reset_mock()
                texts = demo.EXAMPLES[lang]
                winners = [f"Route {i} pass 5 / {s}" for i, s in enumerate(texts[:3], 1)]
                ui.switch(lang)
                ui.start_demo()
                # The UI deliberately displays one completed pass per timer tick.
                self.wait(timeout=12)
                self.assertIsNone(ui.error)
                settings = ui.demo.settings
                self.assertEqual((settings.src, settings.dst, settings.steps, settings.mode, settings.candidates),
                                 (lang, lang, 5, "comedy", 5))
                self.assertIsNone(settings.reuse)
                self.assertTrue(settings.rewrite)
                self.assertEqual((settings.memory, settings.context), ("off", False))
                self.assertEqual(tuple(model.call_args.args[1]), texts)
                self.assertEqual(len(set(texts)), 4)
                self.assertEqual([call.args[0].mode for call in model.call_args_list], ["standard"] + ["chaos"]*4)
                self.assertFalse(model.call_args.args[2].exists())
                self.assertEqual(len(ui.demo.passes), 25)
                self.assertIsNone(ui.demo.selected)
                self.assertEqual([ui.demo.origins(i) for i in range(4)], [[1], [2], [3], []])
                self.assertEqual([label["text"] for label in ui.pass_labels], winners + [texts[3]])
                self.assertEqual(ui.pass_notes[2]["text"], ui.t("Parcours 3", "Route 3"))
                self.assertEqual(ui.pass_notes[3]["text"], ui.t("Original conservé", "Original kept"))
                ui.route_buttons[1].invoke()
                self.assertEqual(ui.demo.selected, 9)
                ui.pass_buttons[1].invoke()
                self.assertEqual([label["text"] for label in ui.pass_labels], ["Route 2 pass 2 / " + s for s in texts])
                ui.jury_button.invoke()
                self.assertEqual([label["text"] for label in ui.pass_labels], winners + [texts[3]])
                ui.leave_demo()
                self.assertIsNone(ui.demo)
                self.assertEqual(initial, {k: ui.get(k) for k in ui.v})
            execute.assert_not_called()
        self.confirm.assert_not_called()
        for path in ("examples", "jobs", "results", "chaos-seed.json"):
            self.assertFalse((ui.base/path).exists())

    def test_demo_streams_before_completion_and_can_stop(self):
        ui = self.ui
        ui.ram, ui.cards = 32, [["Test", 16]]

        def run(settings, texts, jobs, notify, stopped, *args, on_pass, **kwargs):
            on_pass(texts, (settings.src,) * len(texts))
            if ui.stop.wait(5):
                raise InterruptedError

        with patch("demo.check_model_files"), patch("bgt.model_run", side_effect=run) as model:
            ui.start_demo()
            deadline = time.monotonic() + 3
            while not ui.demo.passes and time.monotonic() < deadline:
                self.window.update()
                time.sleep(.01)
            self.assertEqual(ui.task, "demo")
            self.assertEqual(len(ui.demo.passes), 1)
            ui.switch("en")
            self.assertEqual(ui.demo.lang, "fr")
            self.assertIn("1/5", ui.status["text"])
            self.assertIn("Previous text kept", ui.pass_labels[0]["text"])
            ui.pause.invoke()
            self.wait()
            self.assertIn("stopped", ui.status["text"])
            self.assertTrue(ui.jury_button.instate(["disabled"]))
            self.assertFalse(model.call_args.args[2].exists())
            self.assertIsNone(ui.paused)
            self.assertIsNone(ui.result)

    def test_demo_stop_during_judging_keeps_all_routes(self):
        ui = self.ui
        ui.ram, ui.cards = 32, [["Test", 16]]

        def judging(notify, stopped, on_pass):
            for path in ui.demo.routes:
                for lang in path:
                    on_pass(ui.demo.texts, (lang,) * len(ui.demo.texts))
            notify(81, "Comédie · Qwen3 · 1/3 · 20/20")
            if ui.stop.wait(12):
                raise InterruptedError

        with patch("demo.Session.run", side_effect=judging):
            ui.start_demo()
            deadline = time.monotonic() + 10
            while not ui.progress_info and time.monotonic() < deadline:
                self.window.update()
                time.sleep(.01)
            self.assertIn("Notation", ui.status["text"])
            self.assertEqual(len(ui.demo.passes), 25)
            ui.route_buttons[0].invoke()
            ui.pause.invoke()
            self.wait()
        self.assertIn("arrêtée", ui.status["text"])
        self.assertTrue(ui.jury_button.instate(["disabled"]))
        self.assertIsNone(ui.demo.audit)
        self.assertEqual(ui.demo.selected, 4)
        ui.route_buttons[4].invoke()
        self.assertEqual(ui.demo.selected, 24)

    def test_demo_setup_error_and_retry(self):
        ui = self.ui
        ui.ram, ui.cards = 32, [["Test", 16]]
        with patch("demo.check_model_files"), patch("bgt.model_run", side_effect=[ModuleNotFoundError(), ValueError(
                "Fichiers M2M100 absents ou inattendus. Vérifiez local/model.")]) as model:
            ui.start_demo()
            self.wait()
            seed = ui.demo.settings.seed
            self.assertIn("setup.ps1", ui.status["text"])
            ui.switch("en")
            ui.primary.invoke()
            self.wait()
            self.assertNotEqual(seed, ui.demo.settings.seed)
            self.assertIn("M2M100", ui.status["text"])
            self.assertIn("setup.ps1", ui.status["text"])
            self.assertEqual(model.call_count, 2)
            self.assertFalse(ui.demo.passes)
            ui.leave_demo()
            self.assertIsNone(ui.error)
        self.assertTrue(self.generic().settings().rewrite)

    def test_demo_missing_judge_opens_setup(self):
        ui = self.ui
        ui.has_editor = False
        ui.render()
        with patch("panels.install") as install, patch("demo.Session") as session:
            button = next(b for b in descendants(ui.inner, ttk.Button) if "Qwen3" in b["text"])
            button.invoke()
            install.assert_called_once_with(ui)
            session.assert_not_called()
        self.assertIsNone(ui.task)

    def test_demo_low_memory_can_cancel_before_starting(self):
        ui = self.ui
        ui.ram, ui.cards = 8, []
        self.confirm.return_value = False
        with patch("demo.Session.run") as run:
            ui.start_demo()
            run.assert_not_called()
        self.assertIn("25 traductions", self.confirm.call_args.args[1])
        self.assertIn("Lancer la démo ?", self.confirm.call_args.args[1])
        self.assertIsNone(ui.demo)
        self.assertIsNone(ui.task)

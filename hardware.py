"""Lightweight offline preflight. Torch probing runs in a separate process."""
import ctypes
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

GIB = 1 << 30


def system_ram():
    if os.name == "nt":
        values = (ctypes.c_ulonglong * 8)()
        values[0] = ctypes.sizeof(values)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(values)):
            return values[1] / GIB
    elif hasattr(os, "sysconf"):
        try:
            return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / GIB
        except (ValueError, OSError):
            pass
    return None


def devices():
    """None means undetermined, [] means a CPU-only runtime."""
    try:
        completed = subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-X", "utf8", str(Path(__file__).resolve()), "--probe"],
            capture_output=True, timeout=30, check=True, encoding="utf8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return json.loads(completed.stdout.splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def status():
    from bgt import LOCAL, MODEL_FILES
    from rewrite import model_available
    deps = ("torch", "transformers", "numpy", "sentencepiece", "sacremoses", "zstandard", "safetensors")
    return {"missing": [n for n in deps if not find_spec(n)],
            "M2M100": all((LOCAL/"model"/n).is_file() for n in (*MODEL_FILES, "revision.txt")),
            "Qwen3": model_available(), "uv": bool(shutil.which("uv")),
            "disk": shutil.disk_usage(LOCAL.parent).free / GIB}


def advice(s, cards, ram, lang):
    return assessment(s, cards, ram, lang)[0]


def assessment(s, cards, ram, lang, *, live_demo=False):
    """Estimates for one active model, small batches. Never silently change devices."""
    def t(fr, en):
        return en if lang == "en" else fr

    qwen = s.rewrite or s.mode == "comedy" and not s.reuse
    if s.reuse and not qwen:
        return "", False
    gpu_ram, vram, cpu_ram = (16, 12, 32) if qwen else (8, 4, 8)
    card = None
    if s.device == "auto" and cards:
        card = max(cards, key=lambda x: x[1])
    elif s.device.isdecimal() and cards and int(s.device) < len(cards):
        card = cards[int(s.device)]
    cpu = s.device == "cpu" or s.device == "auto" and cards == []
    info = [t(f"Minimum conseillé, estimation pour de petits lots · GPU compatible avec {vram} Gio de VRAM "
              f"et {gpu_ram} Gio de RAM, ou CPU avec {cpu_ram} Gio de RAM.",
              f"Estimated minimum for small batches · compatible GPU with {vram} GiB VRAM and "
              f"{gpu_ram} GiB RAM, or CPU with {cpu_ram} GiB RAM.")]
    actual = []
    unit = t("Gio", "GiB")
    if ram:
        actual.append(f"RAM {ram:.1f} {unit}")
    if card:
        actual.append(f"{card[0]} · VRAM {card[1]:.1f} {unit}")
    elif cpu:
        actual.append(t("CPU uniquement · calcul lent", "CPU only · slow inference"))
    else:
        actual.append(t("GPU à vérifier", "Check GPU availability"))
    info.append(t("Ce poste · ", "This computer · ") + " · ".join(actual))
    low_memory = bool(card and card[1] < vram-.5 or ram and ram < (cpu_ram if cpu else gpu_ram)-1)
    missing_card = s.device.isdecimal() and cards is not None and not card
    if low_memory and live_demo:
        info.append(t("Mémoire sous le seuil conseillé. La démo nécessite Qwen3 et risque de s’interrompre.",
                      "Below the memory recommendation. The demo requires Qwen3 and may run out of memory."))
    elif low_memory:
        info.append(t("Mémoire sous le seuil conseillé. Essaie un lot de 1 à 4 ou désactive Qwen3.",
                      "Below the memory recommendation. Try batches of 1–4 or disable Qwen3."))
    if missing_card:
        info.append(t("GPU sélectionné indisponible. Choisis Auto ou CPU.",
                      "Selected GPU unavailable. Choose Auto or CPU."))
    if s.mode == "comedy" and not s.reuse:
        n = s.steps*s.candidates
        detail = t(f"{n} traductions prévues par texte, puis jury Qwen3.",
                   f"{n} translations per text, then Qwen3 judging.")
        info.append(detail + (t(" Lancer la démo ?", " Start the demo?") if live_demo else
                              t(" Teste les exemples d’abord.", " Try examples first.")))
    return "\n".join(info), low_memory or missing_card


if __name__ == "__main__" and "--probe" in sys.argv:
    import torch
    print(json.dumps([(torch.cuda.get_device_name(i), torch.cuda.get_device_properties(i).total_memory/GIB)
                      for i in range(torch.cuda.device_count())]))

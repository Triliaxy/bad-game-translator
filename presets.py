"""Share only a short, versioned list of translation options."""
import re

from bgt import LANGUAGES, valid_seed

CODE = re.compile(r"BGT1-([a-z]{2,3})-([a-z]{2,3})-([1-9][0-9]{0,2})-(chaos|standard)-"
                  r"([1-9][0-9]{0,2})-(off|0|[1-9][0-9]{0,9})(-qwen3)?"
                  r"(?:-c([1358])-(auto|manual|off)-([01])-([0-5]{5}))?")


def decode(value):
    match = CODE.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Invalid preset")
    src, dst, steps, mode, batch, seed, rewrite, count, memory, context, weights = match.groups()
    variable = mode == "chaos" and int(steps) > 1
    if (src not in LANGUAGES or dst not in LANGUAGES or int(steps) > 100 or int(batch) > 256
            or variable != (seed != "off") or variable and not valid_seed(int(seed))):
        raise ValueError("Invalid options")
    values = dict(src=src, dst=dst, steps=steps, mode=mode, batch=batch, rewrite="on" if rewrite else "off")
    if count:
        if not variable or not rewrite:
            raise ValueError("Invalid comedy preset")
        values.update(mode="comedy", candidates=count, memory=memory, context=context,
                      **{f"weight{i}": w for i, w in enumerate(weights)})
    if variable:
        values["seed"] = seed
    return values


def encode(settings):
    if settings.reuse:
        raise ValueError("Saved translations do not contain a preset")
    comedy = settings.mode == "comedy"
    mode = "chaos" if comedy else settings.mode
    seed = settings.seed if mode == "chaos" and settings.steps > 1 else "off"
    code = f"BGT1-{settings.src}-{settings.dst}-{settings.steps}-{mode}-{settings.batch}-{seed}"
    if settings.rewrite or comedy:
        code += "-qwen3"
    if comedy:
        code += f"-c{settings.candidates}-{settings.memory}-{int(settings.context)}-" + "".join(map(str, settings.weights))
    decode(code)
    return code

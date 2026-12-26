"""Offline M2M100 translation."""
import os
from pathlib import Path

LOCAL = Path(__file__).resolve().parent/"local"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
import torch
from transformers import M2M100ForConditionalGeneration, M2M100Tokenizer, LogitsProcessor


class Chaos(LogitsProcessor):
    """Échantillonner parmi les 30 premiers évite de trier tout le vocabulaire pour top-p."""

    def __init__(self, temperature=1.1, top_k=30, top_p=0.90):
        self.temperature, self.top_k, self.top_p = temperature, top_k, top_p

    def __call__(self, input_ids, scores):
        if input_ids.shape[1] == 1:  # conserver la langue imposée par generate()
            return scores
        values, ids = torch.topk(scores, self.top_k, dim=1)
        values = values / self.temperature
        probs = values.softmax(dim=1)
        values.masked_fill_(probs.cumsum(1) - probs >= self.top_p, -torch.inf)
        # Tirage catégoriel par Gumbel-max, sur GPU.
        choice = (values - torch.empty_like(values).exponential_().log()).argmax(1, keepdim=True)
        return scores.fill_(-torch.inf).scatter_(1, ids.gather(1, choice), 0.0)


def select_device(preference="auto"):
    def cpu():
        # Small autoregressive batches spend more time synchronizing large thread pools.
        torch.set_num_threads(min(4, torch.get_num_threads()))
        return torch.device("cpu"), "CPU"

    if preference == "cpu":
        return cpu()
    cards = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    print("PyTorch", torch.__version__, "HIP", torch.version.hip, cards, flush=True)
    if not cards:
        if preference == "auto":
            return cpu()
        raise RuntimeError("GPU CUDA ou ROCm indisponible. Choisis CPU.")
    i = (max(range(len(cards)), key=lambda n: torch.cuda.get_device_properties(n).total_memory)
         if preference == "auto" else int(preference))
    torch.cuda.set_device(i)
    return torch.device("cuda", i), cards[i]


def make_translator(device, tokenizer, mode, *, final="fr", beams=1):
    print("Chargement de M2M100", flush=True)
    model = M2M100ForConditionalGeneration.from_pretrained(
        LOCAL / "model", local_files_only=True,
        dtype=torch.float16 if device.type == "cuda" else torch.float32,
        attn_implementation="eager", weights_only=True).eval().to(device)

    def encode(lines, src, context):
        tokenizer.src_lang = src
        encoded = tokenizer(lines, padding=True, return_tensors="pt")
        if encoded.input_ids.shape[1] > model.config.max_position_embeddings:
            raise ValueError("Texte trop long pour M2M100. Scinde les lignes de la source.")
        if not context or not any(context):
            return encoded.to(device)

        # Neighbours only influence the encoder. Keep the original EOS and
        # expose just the original positions to the decoder, never the hints.
        rows = []
        indices = []
        for i, hint in enumerate(context):
            if not hint:
                continue
            ids = encoded.input_ids[i, :encoded.attention_mask[i].sum()].tolist()
            ids += tokenizer(hint).input_ids[1:]  # skip the second language prefix
            if len(ids) <= model.config.max_position_embeddings:
                rows.append(ids)
                indices.append(i)
        if not rows:
            return encoded.to(device)
        encoder = model.get_encoder()
        encoded = encoded.to(device)
        base = encoder(**encoded, return_dict=True)
        extended = tokenizer.pad({"input_ids": rows}, return_tensors="pt").to(device)
        states = encoder(**extended, return_dict=True).last_hidden_state
        width = min(states.shape[1], encoded.input_ids.shape[1])
        hidden = base.last_hidden_state
        hidden[indices, :width] = torch.lerp(hidden[indices, :width], states[:, :width], 0.25)
        return dict(encoder_outputs=base, attention_mask=encoded.attention_mask)

    def translate(lines, src, dst, limit, retry=False, *, attempt=None, context=None, alternatives=False):
        encoded = encode(lines, src, context)
        if alternatives:
            count = 4
            out = model.generate(**encoded, forced_bos_token_id=tokenizer.get_lang_id(dst),
                                 max_new_tokens=limit, num_beams=count, num_return_sequences=count,
                                 no_repeat_ngram_size=3, do_sample=False, early_stopping=True,
                                 use_cache=True)[:, 2:].cpu()
            complete = (out == tokenizer.eos_token_id).any(1).tolist()
            decoded = tokenizer.batch_decode(out, skip_special_tokens=True)
            return [[decoded[j] for j in range(i, i+count) if complete[j]]
                    for i in range(0, len(decoded), count)]
        extra = {}
        if attempt is not None:
            # Standard and the final pass stay deterministic. Tighten constraints
            # only for rejected rows. The token budget never depends on the input.
            extra.update(repetition_penalty=(1.15, 1.24, 1.34, 1.45)[attempt],
                         no_repeat_ngram_size=(4, 3, 3, 2)[attempt])
            if mode == "chaos" and dst != final and attempt < 3:
                extra["logits_processor"] = [Chaos()]
        elif mode == "chaos" and (dst != final or retry):
            extra = dict(logits_processor=[Chaos()], repetition_penalty=1.15)
        out = model.generate(**encoded, forced_bos_token_id=tokenizer.get_lang_id(dst),
                             max_new_tokens=limit, num_beams=beams, do_sample=False,
                             early_stopping=False, use_cache=True, **extra).cpu()
        # Le préfixe du décodeur est [EOS, langue].
        generated = out[:, 2:]
        cut = ~(generated == tokenizer.eos_token_id).any(1)
        capped = cut.sum().item() if attempt is None else set(cut.nonzero().flatten().tolist())
        tokens = (generated != tokenizer.pad_token_id).sum().item()
        return tokenizer.batch_decode(out, skip_special_tokens=True), tokens, capped

    return translate

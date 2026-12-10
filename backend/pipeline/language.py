"""Which language a song is in, heard by Whisper.

whisper-small beat large-v3-turbo on our own Indian songs: turbo calls Punjabi Hindi.
"""
import re
from collections import defaultdict

import numpy as np
import torch
from transformers import WhisperFeatureExtractor, WhisperForConditionalGeneration

from app.language import NAMES

MODEL = "openai/whisper-small"
# The order Whisper gives its answers in.
CODES = ("""af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu haw ha he hi hr ht hu hy
id is it ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn no oc pa pl ps pt ro ru sa
sd si sk sl sn so sq sr su sv sw ta te tg th tk tl tr tt uk ur uz vi yi yo zh""").split()
SUNG = 0.25  # below this, the voice detector hears no singing

# Whisper hears these in sung Hindi and Urdu. Any language missing from NAMES is a misfire:
# it calls wordless electronic music Latin, Nynorsk or Khmer.
SAME = {"ur": "hi", "sa": "hi"}
# Apple genres that name a language, or as good as. "Punjabi Pop" goes by its first word.
APPLE = {n: c for c, n in NAMES.items()} | {"Bollywood": "hi", "Ghazals": "hi", "Sufi": "hi"}
# Whisper does not know Odia, so there Apple's genre decides.
ODIA = {"Odia", "Regional Indian", "Indian", "Worldwide", "Soundtrack", "Devotional & Spiritual"}
SCRIPT = re.compile("(?P<pa>[\u0a00-\u0a7f])|(?P<bn>[\u0980-\u09ff])|(?P<gu>[\u0a80-\u0aff])|(?P<or>[\u0b00-\u0b7f])|"
                    "(?P<ta>[\u0b80-\u0bff])|(?P<te>[\u0c00-\u0c7f])|(?P<kn>[\u0c80-\u0cff])|(?P<ml>[\u0d00-\u0d7f])")
IN_TITLE = re.compile(r"[\(\[](?:from )?(hindi|punjabi|tamil|telugu|malayalam|kannada|bengali|marathi|odia)(?: version)?[\)\]]", re.I)


def label(rows: list[dict], probs: np.ndarray, codes: list[str], voice: np.ndarray) -> list[str]:
    """A tag per song, as described in app/language.py.

    Whisper is unsure of some songs, so its opinion is weighed against what it made of the
    other songs with the same genre labels: an unclear Bollywood song is probably Hindi.
    """
    names = list(NAMES)
    heard = np.full((len(rows), len(names)), 1e-4)
    for i, c in enumerate(codes):
        if (c := SAME.get(c, c)) in NAMES:
            heard[:, names.index(c)] += probs[:, i]

    groups, wide = defaultdict(list), defaultdict(list)
    for i, r in enumerate(rows):
        groups[r["genre"], r["apple_genre"]].append(i)
        wide[r["genre"]].append(i)
    for i, r in enumerate(rows):
        if code := APPLE.get(r["apple_genre"].split(" ")[0]):
            heard[i, names.index(code)] *= 5
    en = names.index("en")
    for i in wide.values():
        if heard[i].sum(0).argmax() != en:
            heard[i, en] *= 0.2  # English is what Whisper says when it cannot tell
    post = heard / heard.sum(1, keepdims=True)
    for _ in range(3):
        by_genre = {g: post[i].mean(0) for g, i in wide.items()}
        nxt, by_group = np.empty_like(post), {}
        for (g, a), i in groups.items():
            prior = (post[i].sum(0) + 10 * by_genre[g]) / (len(i) + 10) + 0.002
            by_group[g, a] = prior
            p = heard[i] * prior**0.75
            nxt[i] = p / p.sum(1, keepdims=True)
        post = nxt

    wordless = {g: (voice[i] < SUNG).mean() > 0.4 for g, i in wide.items()}
    out = []
    for i, r in enumerate(rows):
        quiet = voice[i] < SUNG
        code = names[(by_group[r["genre"], r["apple_genre"]] if quiet else post[i]).argmax()]
        if r["apple_genre"] == "Odia" or r["genre"] == "odia" and r["apple_genre"] in ODIA:
            code = "or"
        if script := SCRIPT.search(r["title"]):
            code = script.lastgroup
        if said := IN_TITLE.search(r["title"] + " " + r["album"]):
            code = next(c for c, n in NAMES.items() if n.lower() == said[1].lower())
        if quiet:
            code = "" if wordless[r["genre"]] else code + "~"
        out.append(code)
    return out


class Language:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.extractor = WhisperFeatureExtractor.from_pretrained(MODEL)
        self.model = WhisperForConditionalGeneration.from_pretrained(MODEL, dtype=torch.float16).to(self.device).eval()
        ids = self.model.generation_config.lang_to_id
        assert [k.strip("<|>") for k in ids] == CODES
        self.ids = list(ids.values())

    @torch.inference_mode()
    def listen(self, waves: list[np.ndarray], batch: int = 4) -> np.ndarray:
        """Probability of each language in CODES, one row per 16 kHz wave."""
        out = []
        for i in range(0, len(waves), batch):
            x = self.extractor(waves[i : i + batch], sampling_rate=16_000, return_tensors="pt", device=self.device)
            x = x.input_features.to(self.device, torch.float16)
            start = torch.full((len(x), 1), self.model.config.decoder_start_token_id, device=self.device)
            out.append(self.model(input_features=x, decoder_input_ids=start).logits[:, -1, self.ids].float().softmax(-1).cpu().numpy())
        return np.concatenate(out).astype(np.float32)

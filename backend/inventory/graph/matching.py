"""Map free-text product / ingredient names ("помидоры черри", "Milk 2.5%")
to canonical graph Ingredient nodes.

Order: exact synonym/alias -> sub-phrase -> Russian/English stem -> fuzzy
(difflib) -> optional LLM. Fuzzy and LLM results are written back to the
Ingredient as an alias, so the next lookup is an exact hit.
"""

import difflib
import logging
import re
import threading

from . import queries as Q
from .store import run

logger = logging.getLogger(__name__)

_NOISE = re.compile(r"[\d.,%]+|\b(kg|g|gr|ml|l|pcs|pc|шт|кг|гр|г|мл|л)\b", re.IGNORECASE)
_STOPWORDS = {
    "fresh", "frozen", "organic", "chopped", "sliced", "diced", "minced", "large", "small", "ripe", "raw",
    "boiled", "cooked", "of", "a", "the", "and", "to", "taste", "for", "свежий", "свежие", "свежая",
    "замороженный", "замороженные", "домашний", "домашняя", "мелкий", "крупный", "для", "по", "вкусу", "и",
}
_RU_ENDINGS = ("ами", "ями", "ого", "его", "ой", "ей", "ые", "ие", "ая", "яя", "ов", "ев", "ы", "и", "а", "я", "у", "ю", "е", "о")


def normalize(text):
    text = (text or "").lower().replace("ё", "е")
    text = _NOISE.sub(" ", text)
    text = re.sub(r"[^\w\s-]", " ", text)
    words = [w for w in text.split() if w not in _STOPWORDS]
    return " ".join(words)


def _stem(word):
    if len(word) <= 4:
        return word
    if re.search("[а-я]", word):
        for ending in _RU_ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 4:
                return word[: -len(ending)]
        return word
    for ending in ("es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[: -len(ending)]
    return word


class _Index:
    def __init__(self):
        self.lock = threading.Lock()
        self.loaded = False
        self.exact = {}  # normalized phrase -> ingredient name
        self.stems = {}  # stemmed phrase -> ingredient name
        self.names = []

    def load(self, force=False):
        with self.lock:
            if self.loaded and not force:
                return
            self.exact.clear()
            self.stems.clear()
            rows = run(Q.ALL_INGREDIENTS)
            self.names = [row["name"] for row in rows]
            for row in rows:
                for phrase in [row["name"], *(row["synonyms"] or []), *(row["aliases"] or [])]:
                    self._add(phrase, row["name"])
            self.loaded = True

    def _add(self, phrase, name):
        key = normalize(phrase)
        if not key:
            return
        self.exact.setdefault(key, name)
        self.stems.setdefault(" ".join(_stem(w) for w in key.split()), name)

    def lookup(self, phrase):
        key = normalize(phrase)
        if not key:
            return None
        if key in self.exact:
            return self.exact[key]
        stem_key = " ".join(_stem(w) for w in key.split())
        if stem_key in self.stems:
            return self.stems[stem_key]
        # Longest sub-phrase first: "помидоры черри" -> "помидоры", "chicken breast fillet" -> "chicken breast".
        words = key.split()
        for size in range(len(words) - 1, 0, -1):
            for start in range(0, len(words) - size + 1):
                part = words[start : start + size]
                sub = " ".join(part)
                if sub in self.exact:
                    return self.exact[sub]
                sub_stem = " ".join(_stem(w) for w in part)
                if sub_stem in self.stems:
                    return self.stems[sub_stem]
        return None

    def fuzzy(self, phrase):
        key = normalize(phrase)
        if len(key) < 4:
            return None
        match = difflib.get_close_matches(key, list(self.exact.keys()), n=1, cutoff=0.84)
        return self.exact[match[0]] if match else None


_index = _Index()


def reload_index():
    _index.load(force=True)


def vocabulary():
    _index.load()
    return list(_index.names)


def match_ingredient(name, use_llm=False, remember=True):
    """Return the canonical Ingredient name for ``name`` or None."""
    if not name:
        return None
    _index.load()
    found = _index.lookup(name)
    if found:
        return found
    found = _index.fuzzy(name)
    if not found and use_llm:
        found = _llm_match(name)
    if found and remember:
        alias = normalize(name)
        try:
            run(Q.ADD_ALIAS, {"name": found, "alias": alias})
            _index._add(alias, found)
        except Exception:  # remembering is best effort
            logger.warning("Could not store alias %r -> %r", alias, found)
    return found


def _llm_match(name):
    from django.conf import settings

    if not settings.OPENAI_API_KEY:
        return None
    try:
        from ..ai import ask_openai_json

        schema = {
            "type": "object",
            "additionalProperties": False,
            "properties": {"ingredient": {"type": "string"}},
            "required": ["ingredient"],
        }
        prompt = (
            "Map this grocery item to ONE ingredient from the list, or return an empty string if none fits.\n"
            f"Item: {name}\nList: {', '.join(_index.names)}"
        )
        data, _usage = ask_openai_json(prompt, schema, "ingredient_match")
        candidate = data.get("ingredient", "")
        return candidate if candidate in _index.names else None
    except Exception:
        logger.warning("LLM ingredient match failed for %r", name, exc_info=True)
        return None

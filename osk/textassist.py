"""Typing help: spell checking, suggestions, autocorrect decisions and learned words.

Spelling comes from Hunspell (the engine LibreOffice and Firefox use) through ctypes, with the
system dictionary for the current language. Completions come from the system word list, ranked by
how often you use a word, then by a built-in list of common English words, then by length.
"""
import bisect
import ctypes
import json
import locale
import os

from . import appinfo, dictionaries

LEARNED_FILE = os.path.join(appinfo.CONFIG_DIR, "words.json")

# Most common English words, most frequent first; used to rank completions.
COMMON = """the be to of and a in that have i it for not on with he as you do at this but his by from
they we say her she or an will my one all would there their what so up out if about who get which go me
when make can like time no just him know take people into year your good some could them see other than
then now look only come its over think also back after use two how our work first well way even new want
because any these give day most us is are was were been has had did said going got made thing things
really very much more still should here why where right through great little long before own same
another while last might never always something nothing everything someone anyone thank thanks please
yes okay ok sorry hello hi hey love life world home today tomorrow tonight morning night week weekend
friend friends family school help need feel tell call try ask let put keep start show hear play run move
live believe bring happen write sit stand lose pay meet include continue set learn change lead understand
watch follow stop create speak read allow add spend grow open walk win offer remember consider appear buy
wait serve die send expect build stay fall cut reach kill remain suggest raise pass sell require report
decide pull message email phone number name place point problem question answer fact hand part case
group company system program government area money story job word business issue side kind head house
service mind information power end member city community car game food water room minute hour moment
idea body kid kids face others level office door health person art war history party result morning
reason research girl guy boy early food before already actually probably maybe sure enough though
different important small large big old young high few able bad better best less least next public
possible free full special clear hard easy happy late real sure whole wrong ready busy nice cool fine
""".split()
COMMON_RANK = {w: i for i, w in enumerate(dict.fromkeys(COMMON))}

# Apostrophe-less spellings fixed the way Windows does it.
CONTRACTIONS = {
    "i": "I", "im": "I'm", "ive": "I've", "id": None, "ill": None, "dont": "don't", "cant": "can't",
    "wont": "won't", "isnt": "isn't", "arent": "aren't", "wasnt": "wasn't", "werent": "weren't",
    "didnt": "didn't", "doesnt": "doesn't", "hasnt": "hasn't", "havent": "haven't", "hadnt": "hadn't",
    "couldnt": "couldn't", "shouldnt": "shouldn't", "wouldnt": "wouldn't", "youre": "you're",
    "theyre": "they're", "thats": "that's", "whats": "what's", "theres": "there's", "youve": "you've",
    "weve": "we've", "theyve": "they've", "youll": "you'll", "itll": "it'll", "lets": None,
}


def edit_distance(a, b):
    """Damerau-Levenshtein distance (adjacent swaps count as one edit)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


def skeleton(word):
    """Consonants with doubled letters collapsed: "occured" and "occurred" both give "crd"."""
    out = []
    for ch in word.lower():
        if ch not in "aeiouy" and (not out or out[-1] != ch):
            out.append(ch)
    return "".join(out)


def typo_like(word, cand):
    """True when cand differs from word the way typos do: vowels, doubled letters, or one swap."""
    a, b = skeleton(word), skeleton(cand)
    if a == b:
        return True
    return len(a) == len(b) and sorted(a) == sorted(b) and edit_distance(a, b) == 1


def match_case(template, word):
    if template.isupper() and len(template) > 1:
        return word.upper()
    if template[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


class Speller:
    """Hunspell through ctypes; spell() is True and suggest() empty when no dictionary is available."""

    def __init__(self, lang=None):
        self.h = None
        lang = (lang or locale.getlocale()[0] or "en_US").split(".")[0]
        self.wanted = lang           # what was asked for; self.lang is what was actually loaded
        self.lang = None
        self.source = None           # "system" or "downloaded"
        try:
            lib = ctypes.CDLL("libhunspell-1.7.so.0")
        except OSError:
            return
        found = dictionaries.find(lang)
        name = lang
        if not found:                # not available yet (maybe still downloading): English meanwhile
            found, name = dictionaries.find("en_US"), "en_US"
        if not found:
            return
        aff, dic, self.source = found
        lib.Hunspell_create.restype = ctypes.c_void_p
        lib.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.Hunspell_suggest.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)),
                                         ctypes.c_char_p]
        lib.Hunspell_free_list.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)),
                                           ctypes.c_int]
        lib.Hunspell_add.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.lib = lib
        self.h = lib.Hunspell_create(aff.encode(), dic.encode())
        self.lang = name
        self.dic = dic
        self.enc = "utf-8"           # dictionaries declare their encoding with a SET line
        try:
            with open(aff, "rb") as f:
                for line in f:
                    if line.startswith(b"SET "):
                        self.enc = line.split()[1].decode()
                        break
        except (OSError, IndexError):
            pass

    def _e(self, word):
        return word.encode(self.enc, errors="replace")

    def spell(self, word):
        if not self.h:
            return True
        return bool(self.lib.Hunspell_spell(self.h, self._e(word)))

    def suggest(self, word):
        if not self.h:
            return []
        out = ctypes.POINTER(ctypes.c_char_p)()
        n = self.lib.Hunspell_suggest(self.h, ctypes.byref(out), self._e(word))
        words = [out[i].decode(self.enc, errors="replace") for i in range(n)]
        if n:
            self.lib.Hunspell_free_list(self.h, ctypes.byref(out), n)
        return words

    def add(self, word):
        if self.h:
            self.lib.Hunspell_add(self.h, self._e(word))


class Assistant:
    def __init__(self, lang=None):
        self.speller = Speller(lang)
        self.words = self._load_wordlist(self.speller)
        try:
            with open(LEARNED_FILE) as f:
                data = json.load(f)
            self.learned = dict(data.get("counts", {}))
            self.personal = set(data.get("personal", []))
        except (OSError, ValueError):
            self.learned, self.personal = {}, set()
        for w in self.personal:
            self.speller.add(w)
        self._unsaved = 0

    @staticmethod
    def _load_wordlist(speller):
        """Words for completions. English uses the system word list (it has every inflection);
        other languages use the Hunspell dictionary's own word stems."""
        lang = (getattr(speller, "lang", None) or (locale.getlocale()[0] or "en_US")).replace("-", "_")
        if lang.startswith("en"):
            candidates = ["/usr/share/dict/british-english" if lang.startswith("en_GB")
                          else "/usr/share/dict/american-english", "/usr/share/dict/words"]
            for path in candidates:
                try:
                    with open(path, encoding="utf-8", errors="ignore") as f:
                        # ordinary words only: names ("Tehran") would make typos look unfinished
                        return sorted({w.strip() for w in f if w.strip() and "'" not in w and w.strip().islower()})
                except OSError:
                    continue
        dic = getattr(speller, "dic", None)
        if dic:
            try:
                with open(dic, encoding=speller.enc, errors="ignore") as f:
                    next(f, None)            # first line is the word count
                    return sorted({w for w in (line.split("/")[0].strip() for line in f)
                                   if w and w.islower() and w.isalpha()})
            except (OSError, LookupError):
                pass
        return sorted(COMMON_RANK)

    # ---- queries ----
    def is_known(self, word):
        w = word.lower()
        return w in self.personal or self.speller.spell(word) or self.speller.spell(w)

    def completions(self, prefix, limit=2):
        p = prefix.lower()
        lo = bisect.bisect_left(self.words, p)
        hi = bisect.bisect_left(self.words, p + "￿")
        pool = set(self.words[lo:min(hi, lo + 4000)])
        pool.update(w for w in self.learned if w.startswith(p))
        pool.discard(p)
        ranked = sorted(pool, key=lambda w: (-self.learned.get(w, 0), COMMON_RANK.get(w, 10_000), len(w), w))
        return [match_case(prefix, w) for w in ranked[:limit]]

    def corrections(self, word, limit=2):
        out = []
        for s in self.speller.suggest(word):
            if " " not in s and "-" not in s and s.lower() != word.lower():
                out.append(match_case(word, s))
            if len(out) >= limit:
                break
        return out

    def contraction(self, word):
        fixed = CONTRACTIONS.get(word.lower())
        if not fixed:
            return None
        return fixed if fixed[0] == "I" else match_case(word, fixed)

    def suggestions(self, word):
        """What the suggestion bar shows for the word being typed: the word itself, then two options.
        Unfinished words get completions; corrections only once no word starts with what's typed."""
        if not word:
            return []
        comps = self.completions(word)
        if len(word) >= 3 and not self.is_known(word) and not comps:
            extra = self.corrections(word)
        else:
            extra = comps
        fixed = self.contraction(word)
        if fixed:
            extra = [fixed] + extra
        return [word] + [w for w in extra if w != word][:2]

    def autocorrection(self, word):
        """A confident replacement for a misspelled word, or None. Deliberately cautious: only fixes
        whole words nothing else starts with, within one or two typo-like edits."""
        fixed = self.contraction(word)
        if fixed:
            return fixed
        if len(word) < 3 or not word.isalpha() or self.is_known(word) or self.completions(word, limit=1):
            return None
        limit = 1 if len(word) < 6 else 2
        for cand in self.corrections(word, limit=3):
            shorter_ok = len(cand) >= len(word) or (                  # "untill"→"until" but not
                len(cand) == len(word) - 1 and any(                     # "adress"→"dress"
                    word[i].lower() == word[i + 1].lower() and (word[:i] + word[i + 1:]).lower() == cand.lower()
                    for i in range(len(word) - 1)))
            if (shorter_ok and typo_like(word, cand)                   # not "firefox"→"firebox"
                    and edit_distance(cand.lower(), word.lower()) <= limit
                    and (len(word) > 3 or cand.lower() in COMMON_RANK)):   # "teh"→"the", not "kde"→"ked"
                return cand
        return None

    # ---- learning ----
    def learn(self, word):
        w = word.lower()
        if not w.isalpha() and "'" not in w:
            return
        self.learned[w] = self.learned.get(w, 0) + 1
        self._unsaved += 1
        if self._unsaved >= 15:
            self.save()

    def remember(self, word):
        """Keep a word the user insisted on (undid an autocorrect, or tapped it in the bar)."""
        w = word.lower()
        if w not in self.personal:
            self.personal.add(w)
            self.speller.add(w)
        self.learn(word)
        self.save()

    def forget_all(self):
        self.learned, self.personal = {}, set()
        self.speller = Speller()
        self.save()

    def save(self):
        self._unsaved = 0
        try:
            os.makedirs(os.path.dirname(LEARNED_FILE), exist_ok=True)
            with open(LEARNED_FILE, "w") as f:
                json.dump({"counts": self.learned, "personal": sorted(self.personal)}, f)
        except OSError:
            pass

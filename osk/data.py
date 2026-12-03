"""Emoji, kaomoji and symbol sets for the expressive panel."""
import os
import struct
import unicodedata
import zlib

def _emoji_dict():
    import locale
    lang = locale.getlocale()[0] or "en"
    for name in (lang, lang.split("_")[0], "en"):
        path = f"/usr/share/plasma/emoji/{name}.dict"
        if os.path.exists(path):
            return path
    return "/usr/share/plasma/emoji/en.dict"


EMOJI_DICT = _emoji_dict()

# Plasma emoji dictionary category ids -> (tab icon, name)
EMOJI_GROUPS = [
    (1, "😀", "Smileys & emotion"),
    (2, "👋", "People"),
    (4, "🐵", "Animals & nature"),
    (5, "🍔", "Food & drink"),
    (6, "🌍", "Travel & places"),
    (7, "⚽", "Activities"),
    (8, "💡", "Objects"),
    (9, "❤️", "Symbols"),
    (10, "🏁", "Flags"),
]

SKIN_TONES = {chr(c) for c in range(0x1F3FB, 0x1F400)}


def load_emoji():
    """Parse Plasma's emoji dictionary (qCompress'd, little-endian length-prefixed strings)."""
    groups = {gid: [] for gid, _, _ in EMOJI_GROUPS}
    index = []
    try:
        with open(EMOJI_DICT, "rb") as f:
            raw = zlib.decompress(f.read()[4:])
    except OSError:
        raw = None
    if raw:
        pos = 0

        def u32():
            nonlocal pos
            v = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            return v

        def text():
            nonlocal pos
            n = u32()
            v = raw[pos:pos + n].decode("utf-8", "replace")
            pos += n
            return v

        for _ in range(u32()):
            char, desc, cat = text(), text(), u32()
            words = [text() for _ in range(u32())]
            if cat not in groups or SKIN_TONES.intersection(char):
                continue
            groups[cat].append(char)
            index.append((char, (desc + " " + " ".join(words)).lower()))
    else:  # minimal fallback when the Plasma dictionary is missing
        for cp in range(0x1F600, 0x1F650):
            ch = chr(cp)
            groups[1].append(ch)
            index.append((ch, unicodedata.name(ch, "").lower()))
    cats = [{"icon": icon, "name": name, "items": groups[gid]}
            for gid, icon, name in EMOJI_GROUPS if groups[gid]]
    return cats, index


def _range(a, b):
    out = []
    for cp in range(a, b + 1):
        ch = chr(cp)
        if unicodedata.category(ch)[0] in "LNPS" and unicodedata.name(ch, ""):
            out.append(ch)
    return out


def load_symbols():
    return [
        {"name": "General punctuation",
         "items": list("¡¿§¶·«»") + _range(0x2010, 0x2027) + _range(0x2030, 0x205E)},
        {"name": "Currency symbols", "items": list("$¢£¤¥") + _range(0x20A0, 0x20C0)},
        {"name": "Latin symbols", "items": _range(0x00C0, 0x024F)},
        {"name": "Geometric symbols", "items": _range(0x25A0, 0x25FF)},
        {"name": "Math symbols",
         "items": list("±×÷¬°µ¹²³¼½¾") + _range(0x2070, 0x209C) + _range(0x2200, 0x22FF)},
        {"name": "Supplemental symbols",
         "items": list("©®™℗№℃℉") + _range(0x2190, 0x21FF) + _range(0x2460, 0x24FF)},
        {"name": "Language symbols", "items": _range(0x0391, 0x03C9) + _range(0x0410, 0x044F)},
    ]


KAOMOJI = [
    {"name": "Classic ASCII emoticons", "items": [
        ":)", ":D", ";)", ":P", ":(", ":'(", ":O", ":|", ":/", ":3", "XD", "B)", "<3", "</3",
        "^_^", "^.^", "^_~", "-_-", "o_O", "O_O", ">_<", "T_T", "u_u", "^o^", ">:(", ":*"]},
    {"name": "Happy", "items": [
        "(＾▽＾)", "(◕‿◕)", "(✿◠‿◠)", "ヽ(・∀・)ﾉ", "(ﾉ◕ヮ◕)ﾉ*:・ﾟ✧", "(*^‿^*)", "(￣▽￣)",
        "(o^▽^o)", "٩(◕‿◕)۶", "(⌒‿⌒)", "＼(^o^)／", "(≧▽≦)", "(°▽°)", "( ´ ▽ ` )"]},
    {"name": "Greeting", "items": [
        "(^_^)/", "(・ω・)ノ", "ヾ(＾∇＾)", "(￣▽￣)ノ", "(*・ω・)ﾉ", "( ´ ∀ `)ノ～ ♡", "(^ω^)ノ"]},
    {"name": "Acting cute", "items": [
        "(◕ᴗ◕✿)", "(｡◕‿◕｡)", "(=^・ω・^=)", "(*≧ω≦)", "(っ˘ω˘ς )", "(｡･ω･｡)", "ฅ^•ﻌ•^ฅ",
        "(✿◡‿◡)", "(♥ω♥)", "(´｡• ᵕ •｡`) ♡", "(｡♥‿♥｡)", "ʕ•ᴥ•ʔ", "(づ｡◕‿‿◕｡)づ"]},
    {"name": "Sad", "items": [
        "(╥﹏╥)", "(._.)", "(ಥ﹏ಥ)", "(;_;)", "(｡•́︿•̀｡)", "(ノ_<。)", "(´；ω；`)"]},
    {"name": "Angry", "items": [
        "(╬ Ò﹏Ó)", "(҂`з´)", "ヽ(`⌒´メ)ノ", "(╯°□°)╯︵ ┻━┻", "(¬_¬)", "(`ε´)", "┬─┬ノ( º _ ºノ)"]},
    {"name": "Surprised/Speechless", "items": [
        "(⊙_⊙)", "(°o°)", "Σ(°△°|||)", "(ﾟДﾟ;)", "w(°ｏ°)w", "(・□・;)", "¯\\_(ツ)_/¯",
        "ಠ_ಠ", "(•_•)", "( •_•)>⌐■-■", "(⌐■_■)", "( ͡° ͜ʖ ͡°)"]},
]

DEFAULT_RECENTS = {
    "emoji": ["😊", "😂", "🥰", "❤️", "👍", "😍", "🙏", "😭", "🎉", "🔥", "😅", "🤔"],
    "kaomoji": ["(◕‿◕)", "(╥﹏╥)", "¯\\_(ツ)_/¯", "(ﾉ◕ヮ◕)ﾉ*:・ﾟ✧", "(⌐■_■)", "ʕ•ᴥ•ʔ"],
    "symbols": ["−", "£", "←", "•", "—", "¥", "→", "°", "€", "©", "é", "²"],
}

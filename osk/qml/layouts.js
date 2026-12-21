.pragma library
// Key fields:
//   c: character typed      s: character typed with Shift     alt: long-press character (shown as hint)
//   k: key passed straight through (press/release)           fk/fl: key and label while Fn is on
//   mod: 1 Shift, 2 Ctrl, 4 Alt, 8 Meta                      cmd: keyboard command
//   w: width in key units   label / icon: what the key shows
//   gap: empty space in key units

// Characters offered when a letter is held down, like the Windows touch keyboard.
var ACCENTS = {
    a: "àáâãäåāæ", c: "çćč", d: "ð", e: "èéêëēę", g: "ğ", i: "ìíîïī", l: "ł", n: "ñń",
    o: "òóôõöøōœ", s: "śšß", t: "þ", u: "ùúûüū", y: "ýÿ", z: "žźż"
};

function accentsFor(ch) {
    var list = ACCENTS[ch.toLowerCase()];
    return list ? list.split("") : [];
}

function letters(row, hints) {
    return row.split("").map(function (ch, i) {
        return hints ? { c: ch, alt: hints[i] } : { c: ch };
    });
}

var touch = {
    units: 13,
    rows: [
        [{ k: "ESC", label: "Esc" }].concat(letters("qwertyuiop", "1234567890"),
            [{ k: "BACKSPACE", glyph: "backspace", w: 2, align: "right" }]),
        [{ k: "TAB", label: "Tab", w: 1.5 }].concat(letters("asdfghjkl"),
            [{ c: "'", s: "\"" }, { k: "ENTER", glyph: "enter", w: 1.5, align: "right" }]),
        [{ mod: 1, glyph: "shift", w: 2, align: "left" }].concat(letters("zxcvbnm"),
            [{ c: ",", s: ";" }, { c: ".", s: ":" }, { c: "?", s: "!" }, { mod: 1, glyph: "shift" }]),
        [{ cmd: "symbols", label: "&123" }, { mod: 2, label: "Ctrl" }, { mod: 8, meta: true },
         { mod: 4, label: "Alt" }, { k: "SPACE", w: 6, light: true }, { cmd: "emoji", label: "☺\uFE0E" },
         { k: "LEFT", label: "‹" }, { k: "RIGHT", label: "›" }]
    ]
};

var symbols = {
    units: 14,
    rows: [
        [{ k: "TAB", label: "Tab" }].concat(letters("!@#$%&*/"), letters("123"),
            [{ k: "BACKSPACE", glyph: "backspace", w: 2, align: "right" }]),
        [{ mod: 2, label: "Ctrl" }].concat(letters("()[]{}^?"), letters("456"),
            [{ k: "ENTER", glyph: "enter", w: 2, align: "right" }]),
        [{ mod: 4, label: "Alt" }].concat(letters("<>_=+\\|~"), letters("789"), letters("'\"")),
        [{ cmd: "abc", label: "abc" }].concat(letters("-;:`"),
            [{ k: "SPACE", w: 4, light: true }], letters("0.,"),
            [{ k: "LEFT", label: "‹" }, { k: "RIGHT", label: "›" }])
    ]
};

function num(c, s, f) { return { c: c, s: s, fk: f, fl: f }; }

var full = {
    units: 15.5,
    rows: [
        [{ k: "ESC", label: "Esc" }, num("`", "~"), num("1", "!", "F1"), num("2", "@", "F2"), num("3", "#", "F3"),
         num("4", "$", "F4"), num("5", "%", "F5"), num("6", "^", "F6"), num("7", "&", "F7"), num("8", "*", "F8"),
         num("9", "(", "F9"), num("0", ")", "F10"), num("-", "_", "F11"), num("=", "+", "F12"),
         { k: "BACKSPACE", glyph: "backspace", w: 1.5 }],
        [{ k: "TAB", label: "Tab", w: 1.5 }].concat(letters("qwertyuiop"),
            [{ c: "[", s: "{" }, { c: "]", s: "}" }, { c: "\\", s: "|" }, { k: "DELETE", label: "Del", fk: "INSERT", fl: "Ins" }]),
        [{ cmd: "caps", label: "Caps", w: 2 }].concat(letters("asdfghjkl"),
            [{ c: ";", s: ":" }, { c: "'", s: "\"" }, { k: "ENTER", label: "Enter", w: 2.5, align: "right" }]),
        [{ mod: 1, label: "Shift", w: 2.5 }].concat(letters("zxcvbnm"),
            [{ c: ",", s: "<" }, { c: ".", s: ">" }, { c: "/", s: "?" },
             { k: "UP", glyph: "up", fk: "PAGEUP", fl: "PgUp" }, { mod: 1, label: "Shift", w: 2, align: "right" }]),
        [{ mod: 2, label: "Ctrl" }, { cmd: "fn", label: "Fn" }, { mod: 8, meta: true },
         { mod: 4, label: "Alt" }, { cmd: "emoji", label: "☺\uFE0E" }, { k: "SPACE", w: 4.5, light: true },
         { mod: 4, label: "Alt" }, { mod: 2, label: "Ctrl" },
         { k: "LEFT", label: "‹", fk: "HOME", fl: "Home" }, { k: "DOWN", glyph: "down", fk: "PAGEDOWN", fl: "PgDn" },
         { k: "RIGHT", label: "›", fk: "END", fl: "End" }, { cmd: "settings", label: "ENG" }]
    ]
};

// Small: compact floating keyboard.
var small = {
    units: 10,
    rows: [
        letters("qwertyuiop", "1234567890"),
        [{ gap: 0.5 }].concat(letters("asdfghjkl"), [{ gap: 0.5 }]),
        [{ mod: 1, glyph: "shift", w: 1.5 }].concat(letters("zxcvbnm"),
            [{ k: "BACKSPACE", glyph: "backspace", w: 1.5 }]),
        [{ cmd: "symbols", label: "&123", w: 1.5 }, { cmd: "emoji", label: "☺︎" }, { c: ",", s: ";" },
         { k: "SPACE", w: 4, light: true }, { c: ".", s: "?" }, { k: "ENTER", glyph: "enter", w: 1.5, align: "right" }]
    ]
};

var smallSymbols = {
    units: 10,
    rows: [
        letters("1234567890"),
        letters("@#$%&*-+()"),
        letters("!\"':;/?~").concat([{ k: "BACKSPACE", glyph: "backspace", w: 2, align: "right" }]),
        [{ cmd: "abc", label: "abc", w: 1.5 }, { cmd: "emoji", label: "☺︎" }, { c: "," },
         { k: "SPACE", w: 4, light: true }, { c: "." }, { k: "ENTER", glyph: "enter", w: 1.5, align: "right" }]
    ]
};

// Split: two halves pushed to the screen edges; {spacer} stretches to fill the middle.
var split = {
    units: 12,
    split: true,
    rows: [
        [{ k: "ESC", label: "Esc" }].concat(letters("qwert", "12345"), [{ spacer: true }],
            letters("yuiop", "67890"), [{ k: "BACKSPACE", glyph: "backspace" }]),
        [{ k: "TAB", label: "Tab" }].concat(letters("asdfg"), [{ spacer: true }],
            letters("hjkl"), [{ c: "'", s: "\"" }, { k: "ENTER", glyph: "enter" }]),
        [{ mod: 1, glyph: "shift" }].concat(letters("zxcvb"), [{ spacer: true }],
            letters("nm"), [{ c: ",", s: ";" }, { c: ".", s: ":" }, { c: "?", s: "!" }, { mod: 1, glyph: "shift" }]),
        [{ cmd: "symbols", label: "&123" }, { mod: 2, label: "Ctrl" }, { mod: 8, meta: true },
         { k: "SPACE", w: 3, light: true }, { spacer: true }, { k: "SPACE", w: 3, light: true },
         { cmd: "emoji", label: "☺︎" }, { k: "LEFT", label: "‹" }, { k: "RIGHT", label: "›" }]
    ]
};

// Gamepad: the default layout with controller button badges.
var PAD_BADGES = { BACKSPACE: "X", ENTER: "☰", SPACE: "Y", LEFT: "LB", RIGHT: "RB",
                   symbols: "LT", abc: "LT", emoji: "⧉" };

function withBadges(layout) {
    var shifts = 0;
    return {
        units: layout.units,
        gamepad: true,
        rows: layout.rows.map(function (row) {
            return row.map(function (key) {
                var copy = Object.assign({}, key);
                var badge = PAD_BADGES[key.k] || PAD_BADGES[key.cmd];
                if (key.mod === 1)
                    badge = (shifts++ === 0) ? "LS" : "RS";
                if (badge)
                    copy.pad = badge;
                return copy;
            });
        })
    };
}
var gamepad = withBadges(touch);
var gamepadSymbols = withBadges(symbols);

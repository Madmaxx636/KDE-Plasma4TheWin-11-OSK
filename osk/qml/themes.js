.pragma library
// Each theme: bg (one colour, or a list for a gradient), key / fnKey (key fills), text, hint, accent.
// Derived colours (pressed, borders, panel) are filled in by make().

function make(t) {
    var dark = t.dark !== false;
    return {
        id: t.id, name: t.name, dark: dark,
        bg: t.bg, key: t.key, fnKey: t.fnKey, text: t.text,
        hint: t.hint || (dark ? "#c8ffffff" : "#99000000"),
        accent: t.accent, accentText: t.accentText || (dark ? "#000000" : "#ffffff"),
        pressed: t.pressed || (dark ? "#40ffffff" : "#26000000"),
        keyBorder: t.keyBorder || (dark ? "#12ffffff" : "#14000000"),
        panel: t.panel || t.fnKey,
        swatch: t.swatch || t.accent
    };
}

var list = [
    make({ id: "light", name: "Light", dark: false, bg: "#f3f3f3", key: "#ffffff", fnKey: "#f9f9f9",
           text: "#1b1b1b", accent: "#005fb8", swatch: "#2f7de1" }),
    make({ id: "dark", name: "Dark", bg: "#202020", key: "#474747", fnKey: "#363636",
           text: "#ffffff", accent: "#4cc2ff" }),
    make({ id: "blue", name: "Blue", bg: "#0a4fd6", key: "#2f6be6", fnKey: "#1d5cdd",
           text: "#ffffff", accent: "#5ce0ff", swatch: "#20c4f0" }),
    make({ id: "contrast", name: "High contrast", bg: "#000000", key: "#000000", fnKey: "#000000",
           text: "#ffffff", hint: "#ffffff", accent: "#ffff00", keyBorder: "#ffffff", swatch: "#ffffff" }),
    make({ id: "orange", name: "Orange", bg: "#e8562a", key: "#f07a55", fnKey: "#ec6840",
           text: "#ffffff", accent: "#ffd2a8", swatch: "#f7c590" }),
    make({ id: "sky", name: "Sky", dark: false, bg: "#9fd6e8", key: "#c4e7f2", fnKey: "#b2dfee",
           text: "#0f3542", accent: "#0b6a8c", swatch: "#ffffff" }),
    make({ id: "slate", name: "Slate", dark: false, bg: "#a9b4bd", key: "#c6ced4", fnKey: "#b8c1c8",
           text: "#16212a", accent: "#2b4a63", swatch: "#ffffff" }),
    make({ id: "sunset", name: "Sunset", bg: ["#c8341f", "#7a2a8c", "#1f4fc4"], key: "#55ffffff",
           fnKey: "#33ffffff", text: "#ffffff", accent: "#ffc39a", swatch: "#f7b48a" }),
    make({ id: "aurora", name: "Aurora", bg: ["#3a1f7a", "#b04ac0", "#2a2f8c"], key: "#40ffffff",
           fnKey: "#26ffffff", text: "#ffffff", accent: "#ffffff", swatch: "#f2f2f2" }),
    make({ id: "ember", name: "Ember", bg: ["#9c3b12", "#e07a3a", "#7c2a3a"], key: "#45ffffff",
           fnKey: "#2bffffff", text: "#ffffff", accent: "#ffe28a", swatch: "#ffe28a" }),
    make({ id: "lagoon", name: "Lagoon", bg: ["#0c5a6e", "#0f8fa8", "#1a3f8c"], key: "#40ffffff",
           fnKey: "#26ffffff", text: "#ffffff", accent: "#4ff0ff", swatch: "#4ff0ff" }),
    make({ id: "bubblegum", name: "Bubblegum", bg: ["#e055b8", "#8a6ae8", "#2fa4f0"], key: "#45ffffff",
           fnKey: "#2bffffff", text: "#ffffff", accent: "#ffb3ec", swatch: "#f07ad8" })
];

function byId(id) {
    for (var i = 0; i < list.length; i++)
        if (list[i].id === id)
            return list[i];
    return list[1];
}

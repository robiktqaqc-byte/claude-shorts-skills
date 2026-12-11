#!/usr/bin/env python3
"""edit.json (from render.py) -> an After Effects script (.jsx) that rebuilds the same edit as an editable comp.

The comp has every shot as a layer at the same frames (cel clips or stills), cover-fitted, with its eased camera
move baked into anchor/position/scale keyframes (the same curve Remotion uses), dissolves as opacity keyframes,
whips as fast position moves with layer motion blur on, a WARM GRADE adjustment layer, a VIGNETTE solid, the
WATERMARK text layer, a comp marker per shot, and the audio: mix.wav on, the stems (sfx.wav, bed.wav) off. Effects a given After Effects
version or language does not know are skipped, never an error.

Run it in After Effects: File > Scripts > Run Script File. Each file is looked for at its absolute path, then
relative to the .jsx, so a folder with the .jsx next to frames/, cels/ and audio/ can move to any computer.

Example:
  python ae_export.py project/edit.json --project project --out project/out/video_ae.jsx
"""
import argparse
import json
import sys
from pathlib import Path

JSX = r"""// Built by copy-edit-style (ae_export.py). After Effects: File > Scripts > Run Script File.
(function () {
    var D = __DATA__;
    app.beginUndoGroup("copy-edit-style: " + D.name);
    var proj = app.project;
    var bin = proj.items.addFolder(D.name + " (media)");
    var comp = proj.items.addComp(D.name, D.w, D.h, 1, D.duration, D.fps);
    comp.parentFolder = bin;
    comp.motionBlur = true;
    var here = new File($.fileName).parent;
    function find(rel) {
        var name = rel.split("/").pop();
        var tries = [D.root + "/" + rel, here.fsName + "/" + rel, here.fsName + "/../" + rel,
                     here.fsName + "/" + name, here.fsName + "/frames/" + name, here.fsName + "/cels/" + name,
                     here.fsName + "/audio/" + name];
        for (var t = 0; t < tries.length; t++) { var c = new File(tries[t]); if (c.exists) { return c; } }
        return null;
    }
    var cache = {};
    function importRel(rel) {
        if (cache[rel]) { return cache[rel]; }
        var f = find(rel);
        if (!f) { return null; }
        var item = proj.importFile(new ImportOptions(f));
        item.parentFolder = bin;
        cache[rel] = item;
        return item;
    }
    function ease(prop) {
        var e = new KeyframeEase(0, 60);
        for (var k = 1; k <= prop.numKeys; k++) {
            var dims = (prop.value instanceof Array) ? prop.value.length : 1;
            var arr = []; for (var d = 0; d < dims; d++) { arr.push(e); }
            try { prop.setTemporalEaseAtKey(k, arr, arr); } catch (err) {}
        }
    }
    function fx(layer, matchName, values) {
        try {
            var f = layer.property("ADBE Effect Parade").addProperty(matchName);
            for (var n in values) { try { f.property(n).setValue(values[n]); } catch (err) {} }
            return f;
        } catch (err) { return null; }
    }
    var missing = [];
    for (var i = D.shots.length - 1; i >= 0; i--) {
        var s = D.shots[i];
        var item = importRel(s.src);
        if (!item) { missing.push(s.src); continue; }
        var L = comp.layers.add(item);
        L.name = s.id + "  " + s.beat;
        L.startTime = s.t0;
        L.inPoint = s.t0;
        L.outPoint = s.t0 + s.len;
        L.motionBlur = true;
        if (item.duration && s.kind === "video") { try { L.timeRemapEnabled = false; } catch (err) {} }
        var k = Math.max(D.w / item.width, D.h / item.height);
        var ax = item.width / 2 + (s.focus[0] * D.w - D.w / 2) / k;
        var ay = item.height / 2 + (s.focus[1] * D.h - D.h / 2) / k;
        L.property("ADBE Transform Group").property("ADBE Anchor Point").setValue([ax, ay]);
        var P = L.property("ADBE Transform Group").property("ADBE Position");
        var S = L.property("ADBE Transform Group").property("ADBE Scale");
        for (var q = 0; q < s.keys.length; q++) {
            var K = s.keys[q];
            P.setValueAtTime(s.t0 + K[0], [s.focus[0] * D.w + K[2] / 100 * D.w, s.focus[1] * D.h + K[3] / 100 * D.h]);
            S.setValueAtTime(s.t0 + K[0], [k * K[1] * 100, k * K[1] * 100]);
        }
        ease(P); ease(S);
        if (s.fade > 0) {
            var O = L.property("ADBE Transform Group").property("ADBE Opacity");
            O.setValueAtTime(s.t0, 0); O.setValueAtTime(s.t0 + s.fade, 100); ease(O);
        }
    }
    var adj = comp.layers.addSolid([1, 1, 1], "WARM GRADE", D.w, D.h, 1, D.duration);
    adj.adjustmentLayer = true;
    fx(adj, "ADBE Photo Filter", {"Density": D.grade.warmth * 250});
    fx(adj, "ADBE HUE SATURATION", {"Master Saturation": (D.grade.saturate - 1) * 100});
    fx(adj, "ADBE Brightness & Contrast 2", {"Contrast": (D.grade.contrast - 1) * 100});
    var vig = comp.layers.addSolid([0.08, 0.04, 0], "VIGNETTE", D.w, D.h, 1, D.duration);
    try {
        var m = vig.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
        var sh = new Shape();
        var rx = D.w * 0.62, ry = D.h * 0.58, cx = D.w / 2, cy = D.h * 0.45, c = 0.5523;
        sh.vertices = [[cx, cy - ry], [cx + rx, cy], [cx, cy + ry], [cx - rx, cy]];
        sh.inTangents = [[-rx * c, 0], [0, -ry * c], [rx * c, 0], [0, ry * c]];
        sh.outTangents = [[rx * c, 0], [0, ry * c], [-rx * c, 0], [0, -ry * c]];
        sh.closed = true;
        m.property("ADBE Mask Shape").setValue(sh);
        m.inverted = true;
        m.property("ADBE Mask Feather").setValue([D.w * 0.35, D.w * 0.35]);
        vig.property("ADBE Transform Group").property("ADBE Opacity").setValue(D.grade.vignette * 100);
    } catch (err) {}
    if (D.wm) {
        try {
            var T = comp.layers.addText(D.wm.text);
            T.name = "WATERMARK";
            var td = T.property("ADBE Text Properties").property("ADBE Text Document");
            var doc = td.value;
            doc.fontSize = D.wm.size; doc.fillColor = [1, 1, 1]; doc.applyFill = true;
            doc.justification = ParagraphJustification.LEFT_JUSTIFY;
            try { doc.fauxBold = true; } catch (err) {}
            td.setValue(doc);
            var r = T.sourceRectAtTime(0, false);
            T.property("ADBE Transform Group").property("ADBE Position").setValue([D.wm.x * D.w - r.left, D.wm.y * D.h - r.top]);
            T.property("ADBE Transform Group").property("ADBE Opacity").setValue(D.wm.opacity * 100);
            fx(T, "ADBE Drop Shadow", {"Opacity": 140, "Distance": 2, "Softness": 6});
        } catch (err) {}
    }
    for (var a = 0; a < D.audio.length; a++) {
        var it = importRel(D.audio[a][0]);
        if (!it) { continue; }
        var AL = comp.layers.add(it);
        AL.name = D.audio[a][0].split("/").pop();
        AL.audioEnabled = D.audio[a][1];
        AL.moveToEnd();
    }
    for (var j = 0; j < D.shots.length; j++) {
        try { comp.markerProperty.setValueAtTime(D.shots[j].t0, new MarkerValue(D.shots[j].id + " " + D.shots[j].beat + " / " + D.shots[j].tr)); } catch (err) {}
    }
    comp.openInViewer();
    app.endUndoGroup();
    if (missing.length) { alert("Not found (put them next to this script):\n" + missing.join("\n")); }
})();
"""


def ease(p):  # cubic-bezier(0.33, 0, 0.2, 1), the same curve as the Remotion edit
    p = min(1.0, max(0.0, p))
    lo, hi = 0.0, 1.0
    for _ in range(40):
        u = (lo + hi) / 2
        x = 3 * (1 - u) ** 2 * u * 0.33 + 3 * (1 - u) * u ** 2 * 0.2 + u ** 3
        lo, hi = (u, hi) if x < p else (lo, u)
    u = (lo + hi) / 2
    return 3 * (1 - u) * u ** 2 + u ** 3


def strip(p):  # ease-in-out cubic, the whip strip curve
    p = min(1.0, max(0.0, p))
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def cam(kind, p, focus):
    e = ease(p)
    fx, fy = (0.5 - focus[0]) * 100, (0.5 - focus[1]) * 100
    if kind == "push_in":
        return 1.02 + 0.07 * e, fx * 0.07 * e, fy * 0.07 * e
    if kind == "pull_out":
        return 1.12 - 0.1 * e, fx * 0.1 * (1 - e), fy * 0.1 * (1 - e)
    if kind == "pan_left":
        return 1.1, 3.5 - 7 * e, 0
    if kind == "pan_right":
        return 1.1, -3.5 + 7 * e, 0
    if kind == "tilt_up":
        return 1.1, 0, -3 + 6 * e
    if kind == "tilt_down":
        return 1.1, 0, 3 - 6 * e
    if kind == "shake":
        return 1.04 + 0.02 * e, 0, 0
    return 1.01 + 0.015 * e, fx * 0.015 * e, fy * 0.015 * e


VEC = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("edit", help="edit.json written by render.py")
    ap.add_argument("--project", default=None, help="project folder the media paths are relative to "
                                                    "(default: the folder of edit.json)")
    ap.add_argument("--out", default=None, help="output .jsx (default: out/<name>_ae.jsx in the project)")
    ap.add_argument("--sheet", default=None, help="shot sheet, for shot names on the markers (default: "
                                                  "shotsheet.json next to edit.json)")
    args = ap.parse_args()

    edit_path = Path(args.edit).resolve()
    if not edit_path.is_file():
        sys.exit(f"not found: {edit_path}")
    E = json.loads(edit_path.read_text(encoding="utf-8"))["edit"]
    project = Path(args.project).resolve() if args.project else edit_path.parent
    sheet_path = Path(args.sheet) if args.sheet else edit_path.with_name("shotsheet.json")
    meta = {}
    if sheet_path.is_file():
        for s in json.loads(sheet_path.read_text(encoding="utf-8")).get("shots", []):
            meta[s["id"]] = s
    fps = E["fps"]
    W = E.get("whipFrames", 8) / fps
    shots = []
    for s in E["shots"]:
        t0, length = s["from"] / fps, s["dur"] / fps
        keys = []
        rate = 60 if s.get("whipOut") or s.get("whipIn") else 10  # dense keys where a whip moves fast
        n = max(2, int(length * rate) + 1)
        for i in range(n):
            lt = length * i / (n - 1)
            sc, x, y = cam(s["camera"], lt / length, s["focus"])
            # whip: both layers move as one strip across the cut, overlapping 2W (same as the Remotion edit)
            if s.get("whipOut") and lt > length - 2 * W:
                tt = strip((lt - (length - 2 * W)) / (2 * W))
                dx, dy = VEC[s["whipOut"]]
                x, y = x - dx * 100 * tt, y - dy * 100 * tt
            if s.get("whipIn") and lt < 2 * W:
                tt = 1 - strip(lt / (2 * W))
                dx, dy = VEC[s["whipIn"]]
                x, y = x + dx * 100 * tt, y + dy * 100 * tt
            keys.append([round(lt, 4), round(sc, 4), round(x, 3), round(y, 3)])
        m = meta.get(s["id"], {})
        shots.append({"id": s["id"], "beat": m.get("beat", ""), "tr": m.get("transition", "cut"), "src": s["src"],
                      "kind": s["kind"], "t0": round(t0, 4), "len": round(length, 4), "fade": s["fadeIn"] / fps,
                      "focus": s["focus"], "keys": keys})
    audio = [[rel, on] for rel, on in (("audio/mix.wav", True), ("audio/sfx.wav", False), ("audio/bed.wav", False))
             if (project / rel).is_file()]
    data = {"name": E.get("title", "video")[:60], "w": E["width"], "h": E["height"], "fps": fps,
            "duration": E["durationInFrames"] / fps, "root": project.as_posix(), "grade": E["grade"],
            "shots": shots, "audio": audio, "wm": E.get("watermark")}
    out = Path(args.out) if args.out else project / "out" / f"{project.name}_ae.jsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(JSX.replace("__DATA__", json.dumps(data)), encoding="utf-8")
    print(f"wrote {out} ({len(shots)} layers, {len(audio)} audio)")


if __name__ == "__main__":
    main()

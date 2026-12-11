#!/usr/bin/env python3
"""Timeline JSON (from smooth_video.py) -> an After Effects script (.jsx) that builds the same video as an editable comp.

The comp has: every image as a layer with the same timing and cross-fades, each layer carrying its shot's camera move
baked into position/scale/rotation keyframes (10 a second) plus a handheld wiggle, a GRADE adjustment layer (warm photo filter, saturation, glow, grain), a VIGNETTE layer, comp markers that
name each transition, and the rendered MP4 from smooth_video.py as a switched-off REFERENCE layer (it has the real
optical-flow morphs; switch it on to use them, or keep the layers to edit). Effects that a given After Effects version
or language does not know are skipped, never an error.

Run it in After Effects: File > Scripts > Run Script File. Each file is looked for at its absolute path, then next to
the .jsx and in a frames/ folder next to it, so a folder with the .jsx, frames/ and the MP4 can be moved to any computer.

Example:
  python ae_export.py out/video_timeline.json --out out/video_ae.jsx
"""
import argparse
import json
from pathlib import Path

DEFAULT_PRESET = Path(__file__).resolve().parent.parent / "preset.json"

JSX = r"""// Built by anime-smooth-video (ae_export.py). After Effects: File > Scripts > Run Script File.
(function () {
    var D = __DATA__;
    app.beginUndoGroup("anime-smooth-video: " + D.name);
    var proj = app.project;
    var bin = proj.items.addFolder(D.name + " (images)");
    var comp = proj.items.addComp(D.name, D.w, D.h, 1, D.duration, D.fps);
    comp.parentFolder = bin;
    function setEase(prop) {
        var e = new KeyframeEase(0, 75);
        for (var k = 1; k <= prop.numKeys; k++) {
            var dims = (prop.value instanceof Array) ? prop.value.length : 1;
            var arr = [];
            for (var d = 0; d < dims; d++) { arr.push(e); }
            try { prop.setTemporalEaseAtKey(k, arr, arr); } catch (err) {}
        }
    }
    function fx(layer, matchName, values) {
        try {
            var f = layer.property("ADBE Effect Parade").addProperty(matchName);
            for (var name in values) {
                try { f.property(name).setValue(values[name]); } catch (err) {}
            }
            return f;
        } catch (err) { return null; }
    }
    var here = new File($.fileName).parent;
    function importFile(path) {
        // the absolute path first, then the same file name next to this script or in its frames/ folder
        var name = path.split("/").pop();
        var tries = [path, here.fsName + "/" + path, here.fsName + "/" + name, here.fsName + "/frames/" + name,
                     here.fsName + "/audio/" + name];
        var f = null;
        for (var t = 0; t < tries.length; t++) {
            var c = new File(tries[t]);
            if (c.exists) { f = c; break; }
        }
        if (!f) { return null; }
        var item = proj.importFile(new ImportOptions(f));
        item.parentFolder = bin;
        return item;
    }

    var missing = [];
    for (var i = 0; i < D.layers.length; i++) {
        var L = D.layers[i];
        var item = importFile(L.file);
        if (!item) { missing.push(L.file); continue; }
        var lay = comp.layers.add(item);
        lay.name = (i + 1 < 10 ? "0" : "") + (i + 1) + " " + item.name;
        lay.inPoint = L.in_point;
        lay.outPoint = L.out_point;
        // the shot's camera, baked: [time, zoom, view centre x, y (0-1), roll]; plus a handheld wiggle
        var tg = lay.property("ADBE Transform Group");
        var pos = tg.property("ADBE Position"), scl = tg.property("ADBE Scale"), rot = tg.property("ADBE Rotate Z");
        var s = 100 * Math.max(D.w / item.width, D.h / item.height);
        for (var k = 0; k < L.keys.length; k++) {
            var K = L.keys[k];
            pos.setValueAtTime(K[0], [D.w / 2 - (K[2] - 0.5) * D.w * K[1], D.h / 2 - (K[3] - 0.5) * D.h * K[1]]);
            scl.setValueAtTime(K[0], [s * K[1], s * K[1]]);
            rot.setValueAtTime(K[0], -K[4]);
        }
        if (D.shake > 0) { pos.expression = "wiggle(0.6, " + D.shake + ")"; }
        if (L.fade_in > 0) {
            var op = lay.property("ADBE Transform Group").property("ADBE Opacity");
            op.setValueAtTime(L.in_point, 0);
            op.setValueAtTime(L.in_point + L.fade_in, 100);
            setEase(op);
        }
        if (L.kind) {
            comp.markerProperty.setValueAtTime(L.in_point, new MarkerValue(L.kind + " -> " + item.name));
        }
    }

    // grade: one adjustment layer with the preset look
    var grade = comp.layers.addSolid([1, 1, 1], "GRADE " + D.preset, D.w, D.h, 1, D.duration);
    grade.adjustmentLayer = true;
    fx(grade, "ADBE Photo Filter", {"Density": D.g.warm_density});
    fx(grade, "ADBE Color Balance (HLS)", {"Saturation": D.g.saturation});
    fx(grade, "ADBE Glo2", {"Glow Threshold": 70, "Glow Radius": D.g.glow_radius, "Glow Intensity": D.g.glow});
    fx(grade, "ADBE Noise", {"Amount of Noise": D.g.noise});

    // vignette: black solid with an inverted, feathered ellipse mask
    var vig = comp.layers.addSolid([0, 0, 0], "VIGNETTE", D.w, D.h, 1, D.duration);
    var mask = vig.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
    var sh = new Shape();
    var rx = D.w * 0.62, ry = D.h * 0.62, cx = D.w / 2, cy = D.h / 2, k = 0.5523;
    sh.vertices = [[cx, cy - ry], [cx + rx, cy], [cx, cy + ry], [cx - rx, cy]];
    sh.inTangents = [[-rx * k, 0], [0, -ry * k], [rx * k, 0], [0, ry * k]];
    sh.outTangents = [[rx * k, 0], [0, ry * k], [-rx * k, 0], [0, -ry * k]];
    sh.closed = true;
    mask.property("ADBE Mask Shape").setValue(sh);
    mask.inverted = true;
    mask.property("ADBE Mask Feather").setValue([D.w * 0.35, D.w * 0.35]);
    vig.property("ADBE Transform Group").property("ADBE Opacity").setValue(D.g.vignette);

    if (D.handle) {   // account name: editable text layer, same place as in the render
        var hl = comp.layers.addText(D.handle);
        hl.name = "HANDLE " + D.handle;
        var td = hl.property("ADBE Text Properties").property("ADBE Text Document").value;
        td.fontSize = D.handle_size;
        td.applyFill = true;
        td.fillColor = [1, 1, 1];
        td.justification = ParagraphJustification.LEFT_JUSTIFY;
        hl.property("ADBE Text Properties").property("ADBE Text Document").setValue(td);
        hl.property("ADBE Transform Group").property("ADBE Position").setValue([D.handle_x + 12, D.handle_y + 12 + D.handle_size]);
        hl.property("ADBE Transform Group").property("ADBE Opacity").setValue(D.handle_opacity);
        fx(hl, "ADBE Drop Shadow", {"Opacity": 140, "Distance": 0, "Softness": 12});
    }
    if (D.rendered) {
        var r = importFile(D.rendered);
        if (r) {
            var rl = comp.layers.add(r);
            rl.name = "REFERENCE render (optical-flow morphs, already graded)";
            rl.enabled = false;
        }
    }
    if (D.music) {
        var m = importFile(D.music);
        if (m) { comp.layers.add(m).moveToEnd(); }
    }
    comp.openInViewer();
    app.endUndoGroup();
    if (missing.length) { alert("Images not found (put them in a frames/ folder next to this script):\n" + missing.join("\n")); }
})();
"""


def write_jsx(timeline, preset, out, rendered=None, music=None):
    W, H = (int(v) for v in timeline["size"].split("x"))
    imgs = timeline["images"]
    g = preset["grade"]
    fps = timeline["fps"]

    def fade(kind, x):
        if kind in ("morph", "dissolve"):
            return round(x, 4)
        return round(2 / fps, 4) if kind in ("whip", "zoom", "flash") else 0

    layers = []
    for i, im in enumerate(imgs):
        prev = imgs[i - 1] if i else None
        end = im["end"] if i < len(imgs) - 1 or timeline.get("loop") else timeline["duration"]
        layers.append({"file": im["file"], "in_point": im["start"], "out_point": end, "keys": im["keys"],
                       "fade_in": fade(prev["transition_out"], prev["x"]) if prev else 0,
                       "kind": prev["transition_out"] if prev else None})
    if timeline.get("loop"):
        last = imgs[-1]
        layers.append({"file": imgs[0]["file"], "in_point": round(last["end"] - last["x"], 4),
                       "out_point": timeline["duration"], "keys": imgs[0]["keys"][:1],
                       "fade_in": fade(last["transition_out"], last["x"]), "kind": last["transition_out"]})
    data = {
        "name": Path(out).stem.replace("_ae", ""), "preset": timeline.get("preset", "painted-anime"),
        "w": W, "h": H, "fps": timeline["fps"], "duration": timeline["duration"],
        "shake": timeline.get("handheld_px", 0),
        "handle": timeline.get("handle", ""),
        "handle_x": timeline.get("handle_style", {}).get("x", 60), "handle_y": timeline.get("handle_style", {}).get("y", 270),
        "handle_size": timeline.get("handle_style", {}).get("size", 38),
        "handle_opacity": round(100 * timeline.get("handle_style", {}).get("opacity", 0.85), 1),
        "layers": layers,
        "g": {"warm_density": round(g["warmth"] * 500, 1), "saturation": round((g["saturation"] - 1) * 100, 1),
              "glow": round(g["glow"] * 3, 2), "glow_radius": g["glow_radius"] * 2, "noise": round(g["grain"] / 2, 1),
              "vignette": round(g["vignette"] * 100, 1)},
        "rendered": str(Path(rendered).as_posix()) if rendered else None,
        "music": str(Path(music).as_posix()) if music else None,
    }
    for L in data["layers"]:
        L["file"] = Path(L["file"]).as_posix()
    out = Path(out)
    out.write_text(JSX.replace("__DATA__", json.dumps(data, indent=1)), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description="Timeline JSON -> After Effects script that builds the comp.")
    ap.add_argument("timeline", help="<video>_timeline.json written by smooth_video.py")
    ap.add_argument("--out", default=None, help="output .jsx (default: next to the timeline)")
    ap.add_argument("--preset", default=str(DEFAULT_PRESET), help="look preset JSON (default: the skill's preset)")
    ap.add_argument("--rendered", default=None, help="rendered MP4 to add as a switched-off reference layer")
    ap.add_argument("--music", default=None, help="audio file to add (e.g. the mix.wav from sound.py)")
    args = ap.parse_args()
    tl_path = Path(args.timeline)
    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    preset = json.loads(Path(args.preset).read_text(encoding="utf-8"))
    out = Path(args.out) if args.out else tl_path.with_name(tl_path.stem.replace("_timeline", "") + "_ae.jsx")
    print(f"wrote {write_jsx(timeline, preset, out, args.rendered, args.music)}")


if __name__ == "__main__":
    main()

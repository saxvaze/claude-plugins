#!/usr/bin/env python3
"""
svg_to_font.py - maintain an IcoMoon icon font locally, without the IcoMoon website.

Works on any project layout: a one-time `discover` finds the IcoMoon project file, the font
files and the stylesheet(s) that map icon names to characters, and records them in
.svg-to-font.json at the repo root. Every other command reads that file.

Commands:
  discover [--write]                         find icon fonts in the repo, propose/write .svg-to-font.json
  check    [--target T] [--list]             JSON / stylesheet / font consistency report
  add      [--target T] --svg FILE[=name] ... add icons (FILE may be a folder of SVGs)
  replace  [--target T] --svg FILE=name ...  new artwork for existing icons, same characters
  rename   [--target T] --from OLD --to NEW
  remove   [--target T] --name NAME ...
add/replace/rename/remove accept --dry-run.

Existing glyphs are copied from the current font files; only new/replaced glyphs are drawn
from SVG, with a placement calibrated on the existing glyphs, and every rebuilt font is
self-checked before anything is written.
"""
import argparse
import base64
import copy
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile

DEP_HELP = """Missing Python packages: {missing}
Install the pinned versions (Python 3.11+, nothing is added to your project):
  pip:  python3 -m pip install --user -r {reqs}
  venv: python3 -m venv /tmp/svg-to-font-venv && /tmp/svg-to-font-venv/bin/pip install -r {reqs}
        then run the script with /tmp/svg-to-font-venv/bin/python
  Nix:  nix-shell -p 'python3.withPackages (ps: [ ps.fonttools ps.picosvg ps.brotli ps.pillow ])'
"""
REQS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "requirements.txt")

try:
    from fontTools.ttLib import TTFont
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.reverseContourPen import ReverseContourPen
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.areaPen import AreaPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.svgLib.path import parse_path
    from fontTools.misc.timeTools import timestampNow
except ImportError:
    sys.exit(DEP_HELP.format(missing="fonttools", reqs=REQS))

CONFIG_NAME = ".svg-to-font.json"
LEGACY_CONFIG_NAMES = (".iconfont.json",)
BINARY_FONT_EXTS = (".ttf", ".otf", ".woff", ".woff2")
STYLE_EXTS = (".css", ".scss", ".less")
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "out", ".next", ".nuxt", ".angular", "coverage",
             ".cache", "vendor", "tmp", ".turbo", ".nx", "bower_components"}
NAME_OK = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def die(msg):
    sys.exit("ERROR: " + msg)


def warn(msg):
    print("WARNING   : " + msg)


# ============================================================================ repo + config

def repo_root(start):
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start, capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout.strip()
    except FileNotFoundError:
        pass
    return os.path.abspath(start)


def repo_files(root):
    """Tracked + untracked-but-not-ignored files (falls back to a filtered walk)."""
    try:
        r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root,
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return [os.path.join(root, p) for p in r.stdout.splitlines()
                    if not (set(p.split("/")) & {"node_modules"})]
    except FileNotFoundError:
        pass
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        out += [os.path.join(d, f) for f in files]
    return out


def load_config(root):
    p = os.path.join(root, CONFIG_NAME)
    if not os.path.isfile(p):
        p = next((os.path.join(root, n) for n in LEGACY_CONFIG_NAMES if os.path.isfile(os.path.join(root, n))), None)
    if not p:
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


class Target:
    def __init__(self, root, name, cfg):
        self.root, self.name = root, name
        ab = lambda p: os.path.normpath(os.path.join(root, p))
        try:
            self.icomoon = ab(cfg["icomoon"])
            self.fonts = [ab(p) for p in cfg["fonts"]]
            self.stylesheets = [ab(p) for p in cfg["stylesheets"]]
        except KeyError as e:
            die(f"target '{name}' in {CONFIG_NAME} is missing {e}")
        self.prefix = cfg.get("prefix")
        for p in [self.icomoon] + self.fonts + self.stylesheets:
            if not os.path.isfile(p):
                die(f"{os.path.relpath(p, root)} (target '{name}' in {CONFIG_NAME}) does not exist. "
                    f"Fix the path or run `discover` again.")

    def rel(self, p):
        return os.path.relpath(p, self.root)


def get_target(args):
    root = repo_root(args.root)
    cfg = load_config(root)
    if not cfg or not cfg.get("targets"):
        die(f"no {CONFIG_NAME} in {root}. Run `discover` first.")
    targets = cfg["targets"]
    if args.target:
        if args.target not in targets:
            die(f"unknown target '{args.target}'. Targets: {', '.join(targets)}")
        name = args.target
    elif len(targets) == 1:
        name = next(iter(targets))
    else:
        die(f"several targets in {CONFIG_NAME}; pass --target ({', '.join(targets)})")
    return Target(root, name, targets[name])


# ============================================================================ IcoMoon JSON

class IconEntry:
    def __init__(self, name, code, paths, width, height, icon, props, container):
        self.name, self.code, self.paths = name, code, paths
        self.width, self.height = width, height
        self.icon, self.props, self.container = icon, props, container


def looks_like_icomoon(data):
    if not isinstance(data, dict):
        return False
    if "iconSets" in data and isinstance(data["iconSets"], list):
        return True
    icons = data.get("icons")
    return isinstance(icons, list) and bool(icons) and isinstance(icons[0], dict) and "properties" in icons[0]


class IcoMoonJson:
    """Project format (iconSets[].icons + iconSets[].selection) or selection.json (icons[].icon/properties)."""

    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as f:
            self.raw = f.read()
        self.data = json.loads(self.raw)
        if not looks_like_icomoon(self.data):
            die(f"{path} is not an IcoMoon project or selection file")
        self.fmt = "project" if "iconSets" in self.data else "selection"
        self.trailing_nl = self.raw.endswith("\n")
        m = re.search(r"\n([ \t]+)\"", self.raw)
        self.indent = (m.group(1) if m else 2) if "\n" in self.raw.strip() else None

    def font_prefix(self):
        return self.data.get("preferences", {}).get("fontPref", {}).get("prefix")

    def height(self):
        if self.fmt == "project":
            return self.data["iconSets"][0].get("height", 1024) if self.data["iconSets"] else 1024
        return self.data.get("height", 1024)

    def entries(self):
        out = []
        if self.fmt == "project":
            for s in self.data["iconSets"]:
                h = s.get("height", 1024)
                sel = s.get("selection", [])
                by_id = {x.get("id"): x for x in sel}
                for i, icon in enumerate(s.get("icons", [])):
                    p = by_id.get(icon.get("id"))
                    if p is None and i < len(sel):
                        p = sel[i]
                    p = p if p is not None else {}
                    name = p.get("name") or (icon.get("tags") or [""])[0]
                    out.append(IconEntry(name, p.get("code"), icon.get("paths", []),
                                         icon.get("width", h), h, icon, p, s))
        else:
            h = self.data.get("height", 1024)
            for it in self.data["icons"]:
                icon, p = it.get("icon", {}), it.get("properties", {})
                name = p.get("name") or (icon.get("tags") or [""])[0]
                out.append(IconEntry(name, p.get("code"), icon.get("paths", []),
                                     icon.get("width", h), h, icon, p, it))
        return out

    def by_code(self, code):
        return next((e for e in self.entries() if e.code == code), None)

    def add(self, name, code, paths, width):
        h = self.height()
        icon = {"paths": paths, "attrs": [{} for _ in paths], "isMulticolor": False,
                "isMulticolor2": False, "grid": 0, "tags": [name]}
        if width != h:
            icon["width"] = width
        if self.fmt == "project":
            sets = self.data["iconSets"]
            if not sets:
                die("IcoMoon project has no icon sets")
            s = max(sets, key=lambda st: len(st.get("selection", [])))
            ids = [ic.get("id", 0) for st in sets for ic in st.get("icons", [])]
            orders = [x.get("order", 0) for st in sets for x in st.get("selection", [])]
            nid = max(ids, default=-1) + 1
            sample = (s.get("icons") or [{}])[-1]
            if "grid" in sample:
                icon["grid"] = sample["grid"]
            icon = {"id": nid, **icon}
            sel_sample = (s.get("selection") or [{}])[-1]
            s.setdefault("icons", []).append(icon)
            s.setdefault("selection", []).append(
                {"order": max(orders, default=0) + 1, "id": nid, "name": name,
                 "prevSize": sel_sample.get("prevSize", 32), "code": code, "tempChar": ""})
        else:
            icons = self.data["icons"]
            last = icons[-1] if icons else {}
            lp = last.get("properties", {})
            props = {"order": max((i.get("properties", {}).get("order", 0) for i in icons), default=0) + 1,
                     "id": max((i.get("properties", {}).get("id", 0) for i in icons), default=-1) + 1,
                     "name": name, "prevSize": lp.get("prevSize", 32), "code": code}
            entry = {"icon": icon, "attrs": [{} for _ in paths], "properties": props}
            for k in ("setIdx", "setId"):
                if k in last:
                    entry[k] = last[k]
            entry["iconIdx"] = max((i.get("iconIdx", 0) for i in icons), default=-1) + 1
            icons.append(entry)

    def replace(self, e, paths, width):
        e.icon["paths"] = paths
        e.icon["attrs"] = [{} for _ in paths]
        e.icon["isMulticolor"] = False
        e.icon["isMulticolor2"] = False
        e.icon.pop("colorPermutations", None)
        if width != e.height:
            e.icon["width"] = width
        else:
            e.icon.pop("width", None)
        if self.fmt == "selection" and "attrs" in e.container:
            e.container["attrs"] = [{} for _ in paths]

    def rename(self, e, new):
        old = e.name
        e.props["name"] = new
        tags = e.icon.get("tags")
        if isinstance(tags, list):
            e.icon["tags"] = [new if t == old else t for t in tags] or [new]

    def remove(self, e):
        if self.fmt == "project":
            s = e.container
            s["icons"] = [i for i in s["icons"] if i is not e.icon]
            s["selection"] = [x for x in s.get("selection", []) if x is not e.props]
        else:
            self.data["icons"] = [i for i in self.data["icons"] if i is not e.container]

    def save(self):
        txt = json.dumps(self.data, indent=self.indent, ensure_ascii=False,
                         separators=None if self.indent else (",", ":"))
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(txt + ("\n" if self.trailing_nl else ""))


# ============================================================================ stylesheets
# Entry kinds (all matched per line-start, the template for new entries is the last entry of a kind):
#   rule    .icon-x::before { content: '\f081'; }      (also :before, $var, @var, var(--x) values)
#   nested  .icon-x { &:before { content: $icon-x; } }  (IcoMoon's SCSS/LESS export)
#   var     $icon-x: "\f081";   @icon-x: "\f081";   --icon-x: "\f081";
#   map     "x": "\f081",   x: "\f081"                  (Sass map / Less detached ruleset)

_HEX = r"(?P<q>['\"])\\(?P<hex>[0-9a-fA-F]{2,6})(?P=q)"
_VAL = r"(?P<val>[^;{}\n]+)"
KINDS = [
    ("nested", re.compile(r"^[ \t]*\.(?P<tok>[A-Za-z0-9_-]+)\s*\{\s*&::?before\s*\{[^{}]*?content\s*:\s*"
                          + _VAL + r"\s*(?:!important\s*)?;?[^{}]*\}\s*\}[ \t]*(?:\n|$)", re.M)),
    ("rule", re.compile(r"^[ \t]*\.(?P<tok>[A-Za-z0-9_-]+)::?before\s*\{[^{}]*?content\s*:\s*"
                        + _VAL + r"\s*(?:!important\s*)?;?[^{}]*\}[ \t]*(?:\n|$)", re.M)),
    ("var", re.compile(r"^[ \t]*(?P<sig>\$|@|--)(?P<tok>[A-Za-z0-9_-]+)\s*:\s*" + _HEX
                       + r"\s*(?:!default\s*)?;[ \t]*(?:\n|$)", re.M)),
    ("map", re.compile(r"^[ \t]*(?P<kq>['\"]?)(?P<tok>[A-Za-z0-9_-]+)(?P=kq)\s*:\s*" + _HEX
                       + r"\s*,?[ \t]*(?:\n|$)", re.M)),
]
HEX_IN = re.compile(r"(['\"])\\([0-9a-fA-F]{2,6})\1")
REF_IN = re.compile(r"^(?:\$|@)([A-Za-z0-9_-]+)$|^var\(\s*--([A-Za-z0-9_-]+)\s*\)$")
SKIP_TOKENS = {"content"}


class StyleEntry:
    def __init__(self, kind, tok, start, end, text, hexs, ref):
        self.kind, self.tok, self.start, self.end, self.text = kind, tok, start, end, text
        self.hex, self.ref = hexs, ref  # literal hex in this entry, or a variable it references
        self.code = int(hexs, 16) if hexs else None


def parse_style(text):
    taken, out = [], []
    for kind, rx in KINDS:
        for m in rx.finditer(text):
            s, e = m.span()
            if any(s < te and ts < e for ts, te in taken):
                continue
            tok = m.group("tok")
            if tok in SKIP_TOKENS or re.fullmatch(r"path\d+", tok):
                continue
            hx = m.group("hex") if "hex" in m.groupdict() else None
            ref = None
            if kind in ("rule", "nested"):
                val = re.sub(r"\s*!important\s*$", "", m.group("val").strip())
                h = HEX_IN.fullmatch(val)
                if h:
                    hx = h.group(2)
                else:
                    r = REF_IN.match(val)
                    if not r:
                        continue
                    ref = r.group(1) or r.group(2)
            taken.append((s, e))
            out.append(StyleEntry(kind, tok, s, e, m.group(0), hx, ref))
    out.sort(key=lambda x: x.start)
    return out


class Stylesheets:
    def __init__(self, paths, prefix):
        self.paths = paths
        self.texts = {}
        for p in paths:
            with open(p, encoding="utf-8") as f:
                self.texts[p] = f.read()
        self.prefix = prefix or self.detect_prefix()

    def entries(self):
        """{path: [StyleEntry]} with variable references resolved across all files."""
        res = {p: parse_style(t) for p, t in self.texts.items()}
        varmap = {}
        for es in res.values():
            for e in es:
                if e.kind == "var":
                    varmap[e.tok] = e.code
        for es in res.values():
            for e in es:
                if e.ref and e.code is None:
                    e.code = varmap.get(e.ref)
        return res

    def all_entries(self):
        return [e for es in self.entries().values() for e in es]

    def detect_prefix(self):
        counts = {}
        for p, t in self.texts.items():
            for e in parse_style(t):
                if e.kind in ("rule", "nested", "var") and "-" in e.tok:
                    k = e.tok.split("-")[0] + "-"
                    counts[k] = counts.get(k, 0) + 1
        return max(counts, key=counts.get) if counts else "icon-"

    def name_of(self, tok):
        return tok[len(self.prefix):] if tok.startswith(self.prefix) else tok

    def icons(self):
        """{code: canonical name} preferring class names, then variables, then map keys."""
        rank = {"rule": 0, "nested": 0, "var": 1, "map": 2}
        best = {}
        for e in self.all_entries():
            if e.code is None:
                continue
            if e.code not in best or rank[e.kind] < rank[best[e.code].kind]:
                best[e.code] = e
        return {c: self.name_of(e.tok) for c, e in best.items()}

    def unresolved(self):
        return [e for e in self.all_entries() if e.code is None]

    # ---- edits -------------------------------------------------------------------------
    @staticmethod
    def _swap_tok(text, old, new):
        # boundary: not part of a longer name, but "--icon-x" (CSS custom property) still matches "icon-x"
        return re.sub(r"(?<![A-Za-z0-9_])(?<![A-Za-z0-9_]-)" + re.escape(old) + r"(?![A-Za-z0-9_-])", new, text)

    @staticmethod
    def _fmt_hex(code, like):
        s = format(code, "x" if any(c in "abcdef" for c in like) else "X")
        if not any(c.isalpha() for c in like) and any(c.isalpha() for c in s):
            s = s.upper()
        return s.rjust(len(like), "0")

    def add(self, name, code):
        """Clone the last entry of every kind present in each file. Returns list of (file, kind)."""
        done = []
        for p in self.paths:
            for kind in ("rule", "nested", "var", "map"):
                es = [e for e in parse_style(self.texts[p]) if e.kind == kind]
                if not es:
                    continue
                tpl = es[-1]
                tok = (self.prefix + name) if tpl.tok.startswith(self.prefix) else name
                new = self._swap_tok(tpl.text, tpl.tok, tok)
                if tpl.ref:
                    rt = (self.prefix + name) if tpl.ref.startswith(self.prefix) else name
                    new = self._swap_tok(new, tpl.ref, rt)
                if tpl.hex:
                    new = new.replace("\\" + tpl.hex, "\\" + self._fmt_hex(code, tpl.hex), 1)
                text = self.texts[p]
                sep = ""
                if len(es) > 1:
                    gap = text[es[-2].end:tpl.start]
                    if gap.strip() == "":
                        sep = gap
                head = text[:tpl.end]
                if kind == "map" and not re.search(r",[ \t]*\n?$", tpl.text):
                    stripped = tpl.text.rstrip("\n")
                    head = text[:tpl.start] + stripped + "," + tpl.text[len(stripped):]
                if not head.endswith("\n"):
                    head += "\n"
                if not new.endswith("\n"):
                    new += "\n"
                self.texts[p] = head + sep + new + text[tpl.end:]
                done.append((p, kind))
        return done

    def remove(self, code):
        n = 0
        for p in self.paths:
            for e in reversed(self.entries()[p]):
                if e.code == code:
                    t = self.texts[p]
                    before, after = t[:e.start], t[e.end:]
                    if before.endswith("\n\n") and (after.startswith("\n") or not after.strip()):
                        before = before[:-1]
                    self.texts[p] = before + after
                    n += 1
        return n

    def rename(self, code, new_name):
        n = 0
        for p in self.paths:
            for e in reversed(self.entries()[p]):
                if e.code == code:
                    tok = (self.prefix + new_name) if e.tok.startswith(self.prefix) else new_name
                    txt = self._swap_tok(e.text, e.tok, tok)
                    if e.ref:
                        rt = (self.prefix + new_name) if e.ref.startswith(self.prefix) else new_name
                        txt = self._swap_tok(txt, e.ref, rt)
                    t = self.texts[p]
                    self.texts[p] = t[:e.start] + txt + t[e.end:]
                    n += 1
        return n

    def save(self):
        changed = []
        for p, t in self.texts.items():
            with open(p, encoding="utf-8") as f:
                if f.read() == t:
                    continue
            with open(p, "w", encoding="utf-8") as f:
                f.write(t)
            changed.append(p)
        return changed


# ============================================================================ SVG -> grid paths

WHITE = {"white", "#fff", "#ffffff", "rgb(255,255,255)", "rgb(100%,100%,100%)"}


def svg_to_grid_paths(svg_path, height):
    try:
        from picosvg.svg import SVG
        from picosvg.svg_transform import Affine2D
        from picosvg.svg_types import SVGPath
        from picosvg import svg_pathops
    except ImportError:
        sys.exit(DEP_HELP.format(missing="picosvg", reqs=REQS))
    warnings = []
    try:
        pico = SVG.parse(svg_path).topicosvg()
    except Exception as e:
        die(f"{os.path.basename(svg_path)}: could not normalise SVG ({e}). Icons must be plain vector shapes: "
            "convert text and strokes to outlines in the design tool.")
    vb = pico.view_box()
    if vb is None or vb.h == 0:
        die(f"{os.path.basename(svg_path)}: no usable viewBox / width+height")
    dark, holes = [], []
    for sh in pico.shapes():
        fill = (getattr(sh, "fill", "black") or "black").replace(" ", "").lower()
        if fill == "none":
            continue
        try:
            if float(getattr(sh, "opacity", 1) or 1) == 0 or float(getattr(sh, "fill_opacity", 1) or 1) == 0:
                continue
        except (TypeError, ValueError):
            pass
        rule = getattr(sh, "fill_rule", "nonzero") or "nonzero"
        seq = list(sh.as_cmd_seq())
        if fill in WHITE:
            holes.append((seq, rule))
        else:
            if fill.startswith("url("):
                warnings.append("gradient/pattern fill treated as solid")
            dark.append((seq, rule))
    if not dark:
        die(f"{os.path.basename(svg_path)}: no visible filled shapes")
    if holes:
        warnings.append(f"{len(holes)} white shape(s) treated as cut-outs (font icons are single-colour)")
    cmds = list(svg_pathops.union([d[0] for d in dark], [d[1] for d in dark]))
    if holes:
        cmds = list(svg_pathops.difference([cmds] + [h[0] for h in holes], ["nonzero"] + [h[1] for h in holes]))
    path = SVGPath.from_commands(cmds)
    s = height / vb.h
    path = path.apply_transform(Affine2D(s, 0, 0, s, -vb.x * s, -vb.y * s)).round_floats(3)
    width = round(vb.w * s)
    if abs(vb.w - vb.h) > 1e-6:
        warnings.append(f"non-square viewBox {vb.w:g}x{vb.h:g}: glyph is {width}/{height} wide")
    return [path.d], width, warnings


def kebab(s):
    s = re.sub(r"\.svg$", "", s, flags=re.I)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", s)
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s


def expand_svg_args(items, prefix):
    """'file.svg' | 'file.svg=name' | 'folder' -> [(path, name)]"""
    out = []
    for it in items:
        path, _, name = it.partition("=") if "=" in it and not os.path.exists(it) else (it, "", "")
        path = os.path.expanduser(path)
        if os.path.isdir(path):
            if name:
                die(f"can't give one name to a folder: {it}")
            files = sorted(f for f in os.listdir(path) if f.lower().endswith(".svg"))
            if not files:
                die(f"no .svg files in {path}")
            out += [(os.path.join(path, f), kebab(f)) for f in files]
        elif os.path.isfile(path):
            out.append((path, name or kebab(os.path.basename(path))))
        else:
            die(f"not found: {path}")
    res = []
    for p, n in out:
        n = n.lstrip(".")
        if prefix and n.startswith(prefix):
            n = n[len(prefix):]
        res.append((p, n))
    return res


# ============================================================================ fonts

def is_cff(font):
    return "CFF " in font or "CFF2" in font


def cmap_of(font):
    """Icon characters only (IcoMoon fonts also map U+0020 space)."""
    return {c: g for c, g in (font.getBestCmap() or {}).items() if c > 0x20}


def json_bounds(paths):
    bp = BoundsPen(None)
    for d in paths:
        parse_path(d, bp)
    return bp.bounds


def glyph_bounds(font, gname):
    gs = font.getGlyphSet()
    bp = BoundsPen(gs)
    gs[gname].draw(bp)
    return bp.bounds


def _linfit(pairs):
    n = len(pairs)
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    vx = sum((p[0] - mx) ** 2 for p in pairs)
    if vx == 0:
        return None
    a = sum((p[0] - mx) * (p[1] - my) for p in pairs) / vx
    b = my - a * mx
    return a, b, max(abs(a * p[0] + b - p[1]) for p in pairs)


def calibrate(entries, ref, height):
    """Fit JSON-grid -> font-unit transform from glyphs present in both (falls back to IcoMoon defaults)."""
    upm = ref["head"].unitsPerEm
    cmap = cmap_of(ref)
    hmtx = ref["hmtx"].metrics
    xs, ys, adv = [], [], []
    for e in entries:
        if e.code in cmap and e.paths:
            try:
                jb, fb = json_bounds(e.paths), glyph_bounds(ref, cmap[e.code])
            except Exception:
                continue
            if not jb or not fb:
                continue
            xs += [(jb[0], fb[0]), (jb[2], fb[2])]
            ys += [(jb[1], fb[3]), (jb[3], fb[1])]
            adv.append((e.width, hmtx[cmap[e.code]][0]))
    descent = abs(ref["hhea"].descent)
    cal = dict(sx=upm / height, tx=0, sy=-upm / height, ty=upm - descent, aa=upm / height, ab=0, err=None, n=0)
    if len(xs) >= 4:
        fx, fy = _linfit(xs), _linfit(ys)
        if fx and fy:
            cal.update(sx=fx[0], tx=fx[1], sy=fy[0], ty=fy[1], err=max(fx[2], fy[2]), n=len(adv))
            fa = _linfit(adv)
            if fa:
                cal.update(aa=fa[0], ab=fa[1])
            else:
                cal.update(aa=fx[0], ab=sum(p[1] - fx[0] * p[0] for p in adv) / len(adv))
    return cal


def record_glyph(paths, cal, want_cff):
    rec = RecordingPen()
    tp = TransformPen(rec, (cal["sx"], 0, 0, cal["sy"], cal["tx"], cal["ty"]))
    for d in paths:
        parse_path(d, tp)
    ap = AreaPen()
    rec.replay(ap)
    if (want_cff and ap.value < 0) or (not want_cff and ap.value > 0):
        r2 = RecordingPen()
        rec.replay(ReverseContourPen(r2))
        rec = r2
    return rec


def safe_glyph_name(name, taken):
    base = re.sub(r"[^A-Za-z0-9_.]", "_", name) or "icon"
    if base[0].isdigit():
        base = "g" + base
    n, i = base, 1
    while n in taken:
        i += 1
        n = f"{base}.{i}"
    return n


class Changes:
    def __init__(self):
        self.add = []        # (code, name, paths, width)
        self.replace = {}    # code -> (paths, width)
        self.remove = set()  # codes

    def adv(self, cal, width):
        return round(cal["aa"] * width + cal["ab"])


def rebuild_binary(ref_path, ch, cal, out_path):
    ref = TTFont(ref_path)
    cff = is_cff(ref)
    if "CFF2" in ref:
        die(f"{os.path.basename(ref_path)} is a variable CFF2 font; not supported")
    gs = ref.getGlyphSet()
    cmap = dict(ref.getBestCmap() or {})  # full cmap, including the space glyph
    hmtx = dict(ref["hmtx"].metrics)
    order = list(ref.getGlyphOrder())
    upm = ref["head"].unitsPerEm

    removed_glyphs = set()
    for c in ch.remove:
        g = cmap.pop(c, None)
        if g and g not in cmap.values() and g != ".notdef":
            removed_glyphs.add(g)
    order = [g for g in order if g not in removed_glyphs]

    draw_new = {}
    for c, (paths, width) in ch.replace.items():
        g = cmap.get(c)
        if not g:
            die(f"U+{c:04X} not in {os.path.basename(ref_path)}")
        draw_new[g] = record_glyph(paths, cal, cff)
        hmtx[g] = (ch.adv(cal, width), 0)
    taken = set(order)
    for c, name, paths, width in ch.add:
        g = safe_glyph_name(name, taken)
        taken.add(g)
        order.append(g)
        cmap[c] = g
        draw_new[g] = record_glyph(paths, cal, cff)
        hmtx[g] = (ch.adv(cal, width), 0)

    fb = FontBuilder(upm, isTTF=not cff)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    names = ref["name"]
    if cff:
        charstrings = {}
        for g in order:
            pen = T2CharStringPen(hmtx[g][0], None)
            (draw_new[g].replay(pen) if g in draw_new else gs[g].draw(pen))
            charstrings[g] = pen.getCharString()
        fam = names.getDebugName(1) or "icomoon"
        fb.setupCFF(names.getDebugName(6) or fam, {"FullName": names.getDebugName(4) or fam, "FamilyName": fam,
                                                   "Weight": "Regular"}, charstrings, {})
        metrics = {}
        for g in order:
            try:
                b = charstrings[g].calcBounds(None)
            except Exception:
                b = None
            metrics[g] = (hmtx[g][0], round(b[0]) if b else 0)
    else:
        glyphs = {}
        for g in order:
            pen = TTGlyphPen(None)
            (draw_new[g].replay(Cu2QuPen(pen, max_err=1.0)) if g in draw_new else gs[g].draw(pen))
            glyphs[g] = pen.glyph()
        fb.setupGlyf(glyphs)
        metrics = {}
        for g in order:
            gl = fb.font["glyf"][g]
            gl.recalcBounds(fb.font["glyf"])
            metrics[g] = (hmtx[g][0], getattr(gl, "xMin", 0))
    fb.setupHorizontalMetrics(metrics)
    hh = ref["hhea"]
    fb.setupHorizontalHeader(ascent=hh.ascent, descent=hh.descent, lineGap=hh.lineGap)
    keep = ["sTypoAscender", "sTypoDescender", "sTypoLineGap", "usWinAscent", "usWinDescent",
            "fsType", "achVendID", "usWeightClass", "usWidthClass", "fsSelection"]
    os2 = ref["OS/2"] if "OS/2" in ref else None
    kw = {k: getattr(os2, k) for k in keep if os2 is not None and hasattr(os2, k)}
    codes = [c for c in cmap] or [0x20]
    fb.setupOS2(**kw, usFirstCharIndex=min(min(codes), 0xFFFF), usLastCharIndex=min(max(codes), 0xFFFF))
    fb.setupNameTable({"familyName": "x", "styleName": "Regular"})
    fb.font["name"] = copy.deepcopy(names)
    fb.setupPost()
    fb.setupHead(fontRevision=ref["head"].fontRevision, created=ref["head"].created or timestampNow(),
                 modified=timestampNow())
    fb.font.flavor = ref.flavor
    try:
        fb.save(out_path)
    except ImportError as e:
        sys.exit(DEP_HELP.format(missing=f"brotli (needed for woff2: {e})", reqs=REQS))


SVG_GLYPH = re.compile(r"^[ \t]*<glyph\b[^>]*/>[ \t]*\n?", re.M)


def _svg_attr(tag, name):
    m = re.search(r'\b' + name + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def _svg_set(tag, name, value):
    if re.search(r'\b' + name + r'="', tag):
        return re.sub(r'(\b' + name + r'=")[^"]*(")', lambda m: m.group(1) + value + m.group(2), tag, count=1)
    return tag.replace("<glyph", f'<glyph {name}="{value}"', 1)


def _svg_code(tag):
    u = _svg_attr(tag, "unicode")
    if not u:
        return None
    m = re.fullmatch(r"&#x([0-9a-fA-F]+);", u) or re.fullmatch(r"&#([0-9]+);", u)
    if m:
        return int(m.group(1), 16 if "x" in u else 10)
    return ord(u) if len(u) == 1 else None


def rebuild_svg_font(path, ch, cal, ref, out_path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r'units-per-em="([\d.]+)"', text)
    k = float(m.group(1)) / ref["head"].unitsPerEm if m else 1.0

    def d_for(paths):
        rec = record_glyph(paths, cal, True)
        pen = SVGPathPen(None, ntos=lambda v: ("%.2f" % (v * k)).rstrip("0").rstrip("."))
        rec.replay(pen)
        return pen.getCommands()

    glyphs = list(SVG_GLYPH.finditer(text))
    for g in reversed(glyphs):
        c = _svg_code(g.group(0))
        if c in ch.remove:
            text = text[:g.start()] + text[g.end():]
        elif c in ch.replace:
            paths, width = ch.replace[c]
            tag = _svg_set(g.group(0), "d", d_for(paths))
            if _svg_attr(tag, "horiz-adv-x") is not None:
                tag = _svg_set(tag, "horiz-adv-x", "%g" % round(ch.adv(cal, width) * k))
            text = text[:g.start()] + tag + text[g.end():]
    glyphs = [g for g in SVG_GLYPH.finditer(text) if _svg_code(g.group(0)) is not None]
    if ch.add:
        if not glyphs:
            die(f"{os.path.basename(path)}: no <glyph> to use as a template")
        tpl = glyphs[-1].group(0)
        new = ""
        for c, name, paths, width in ch.add:
            tag = _svg_set(tpl, "unicode", f"&#x{c:x};")
            tag = _svg_set(tag, "d", d_for(paths))
            if _svg_attr(tag, "glyph-name") is not None:
                tag = _svg_set(tag, "glyph-name", name)
            if _svg_attr(tag, "horiz-adv-x") is not None or width != 0:
                tag = _svg_set(tag, "horiz-adv-x", "%g" % round(ch.adv(cal, width) * k))
            tag = re.sub(r'\s(data-tags)="[^"]*"', lambda m: f' {m.group(1)}="{name}"', tag)
            new += tag if tag.endswith("\n") else tag + "\n"
        end = glyphs[-1].end()
        text = text[:end] + new + text[end:]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)


def svg_font_codes(path):
    with open(path, encoding="utf-8") as f:
        return {c for c in (_svg_code(m.group(0)) for m in SVG_GLYPH.finditer(f.read())) if c is not None and c > 0x20}


def font_codes(path):
    if path.lower().endswith(".svg"):
        return svg_font_codes(path)
    return set(cmap_of(TTFont(path, lazy=True)))


# ============================================================================ shared state

class State:
    def __init__(self, t):
        self.t = t
        self.json = IcoMoonJson(t.icomoon)
        self.css = Stylesheets(t.stylesheets, t.prefix or self.json.font_prefix())
        self.binary = [p for p in t.fonts if p.lower().endswith(BINARY_FONT_EXTS)]
        self.svgfonts = [p for p in t.fonts if p.lower().endswith(".svg")]
        self.other = [p for p in t.fonts if p not in self.binary and p not in self.svgfonts]
        if not self.binary:
            die("target has no .ttf/.otf/.woff/.woff2 font to work from")
        order = {".ttf": 0, ".otf": 1, ".woff": 2, ".woff2": 3}
        self.ref_path = sorted(self.binary, key=lambda p: order[os.path.splitext(p)[1].lower()])[0]
        self.ref = TTFont(self.ref_path)

    def codes_in_use(self):
        c = {e.code for e in self.json.entries() if e.code is not None}
        c |= set(self.css.icons())
        for p in self.t.fonts:
            if p.lower().endswith(BINARY_FONT_EXTS + (".svg",)):
                c |= font_codes(p)
        return c

    def resolve(self, name):
        raw = name.strip().lstrip(".")
        cand = raw[len(self.css.prefix):] if raw.startswith(self.css.prefix) else raw
        icons = self.css.icons()
        for c, n in icons.items():
            if n == cand:
                return c, n
        for e in self.json.entries():
            if e.name == cand and e.code is not None:
                return e.code, cand
        known = sorted(set(icons.values()) | {e.name for e in self.json.entries()})
        close = difflib.get_close_matches(cand, known, n=5)
        die(f"no icon named '{cand}'." + (f" Did you mean: {', '.join(close)}?" if close else ""))

    def problems(self):
        probs = []
        jcodes = {}
        for e in self.json.entries():
            if e.code is not None:
                jcodes.setdefault(e.code, []).append(e.name)
        scodes = self.css.icons()
        ref_codes = set(cmap_of(self.ref))
        for c, ns in jcodes.items():
            if len(ns) > 1:
                probs.append(f"JSON: U+{c:04X} used by several icons: {', '.join(ns)}")
        for c, n in scodes.items():
            if c not in ref_codes:
                probs.append(f"stylesheet '{n}' -> U+{c:04X} is not in the font (shows as a blank/box)")
        for c in sorted(ref_codes):
            if c not in jcodes:
                probs.append(f"font glyph U+{c:04X} has no icon in the IcoMoon JSON")
            if c not in scodes:
                probs.append(f"font glyph U+{c:04X} has no stylesheet entry")
        for p in self.t.fonts:
            if p == self.ref_path or not p.lower().endswith(BINARY_FONT_EXTS + (".svg",)):
                continue
            fc = font_codes(p)
            if fc != ref_codes:
                probs.append(f"{self.t.rel(p)} has {len(fc)} glyphs, {self.t.rel(self.ref_path)} has {len(ref_codes)}")
        seen = {}
        for p, es in self.css.entries().items():
            for e in es:
                key = (p, e.kind, e.tok)
                if key in seen and seen[key] != e.code:
                    probs.append(f"{self.t.rel(p)}: '{e.tok}' is defined more than once with different characters")
                seen[key] = e.code
        for e in self.css.unresolved():
            probs.append(f"stylesheet entry '{e.tok}' references ${e.ref} which isn't defined in the configured files")
        for p in self.other:
            probs.append(f"{self.t.rel(p)}: this format can't be rebuilt and will go stale")
        return probs


# ============================================================================ apply (shared by add/replace/remove)

def apply_font_changes(st, ch, dry_run, label_names):
    cal = calibrate(st.json.entries(), st.ref, st.json.height())
    work = tempfile.mkdtemp(prefix="svg-to-font-")
    built = []
    for fp in st.binary:
        out = os.path.join(work, os.path.basename(fp))
        rebuild_binary(fp, ch, cal, out)
        built.append((fp, out))
    for fp in st.svgfonts:
        out = os.path.join(work, os.path.basename(fp))
        rebuild_svg_font(fp, ch, cal, st.ref, out)
        built.append((fp, out))

    # self-check
    touched = set(ch.replace) | ch.remove | {a[0] for a in ch.add}
    for fp, out in built:
        if fp.lower().endswith(".svg"):
            oc, nc = svg_font_codes(fp), svg_font_codes(out)
            if (oc - touched) - nc or any(a[0] not in nc for a in ch.add) or (ch.remove & nc):
                die(f"self-check failed for {os.path.basename(fp)}; nothing written")
            continue
        old, new = TTFont(fp), TTFont(out)
        oc, nc = cmap_of(old), cmap_of(new)
        lost = [c for c in oc if c not in nc and c not in ch.remove]
        if lost or any(a[0] not in nc for a in ch.add) or any(c in nc for c in ch.remove):
            die(f"self-check failed for {os.path.basename(fp)}; nothing written")
        drift = 0
        for c, g in oc.items():
            if c in touched or c not in nc:
                continue
            a, b = glyph_bounds(old, g), glyph_bounds(new, nc[c])
            if a and b:
                drift = max(drift, max(abs(x - y) for x, y in zip(a, b)))
        if drift > 2:
            die(f"self-check: existing glyphs moved by up to {drift} units in {os.path.basename(fp)}; nothing written")

    if cal["n"]:
        print(f"placement : calibrated on {cal['n']} existing glyphs (max error {cal['err']:.2f} units)")
    else:
        print("placement : no glyphs to calibrate on, using IcoMoon defaults")

    pngs = []
    png_font = next((o for f, o in built if o.lower().endswith((".ttf", ".otf"))), None)
    for c, name in label_names:
        if png_font:
            png = os.path.join(work, f"{name}.png")
            if write_png(png_font, c, png):
                pngs.append(png)
    preview_font = next((o for f, o in built if o.lower().endswith((".woff", ".ttf", ".otf", ".woff2"))), None)
    preview = os.path.join(work, "preview.html")
    write_preview(st, preview_font, {c for c, _ in label_names}, preview)
    print(f"preview   : {preview}")
    for p in pngs:
        print(f"png       : {p}")
    for p in st.other:
        warn(f"{st.t.rel(p)} can't be rebuilt; it's now out of date (consider dropping it from @font-face)")
    return built, work


def commit(st, built, dry_run, work):
    if dry_run:
        print(f"\nDRY RUN - nothing written (built files are in {work})")
        return
    for fp, out in built:
        with open(out, "rb") as s, open(fp, "wb") as d:
            d.write(s.read())
    st.json.save()
    changed = st.css.save()
    print("\nupdated:")
    for f in [st.json.path] + changed + [fp for fp, _ in built]:
        print("  " + st.t.rel(f))


def write_png(font_path, code, out_png):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    try:
        font = ImageFont.truetype(font_path, 200)
        l, t, r, b = font.getbbox(chr(code))
        pad = 30
        img = Image.new("L", (max(r - l, 1) + 2 * pad, max(b - t, 1) + 2 * pad), 255)
        ImageDraw.Draw(img).text((pad - l, pad - t), chr(code), font=font, fill=0)
        img.save(out_png)
        return True
    except Exception:
        return False


def write_preview(st, font_path, highlight, out_html):
    if not font_path:
        return
    with open(font_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    ext = font_path.rsplit(".", 1)[1].lower()
    fmt = {"ttf": "truetype", "otf": "opentype", "woff": "woff", "woff2": "woff2"}[ext]
    icons = sorted(st.css.icons().items(), key=lambda kv: kv[1])
    cells = "\n".join(
        f'<div class="c{" new" if c in highlight else ""}"><i>&#x{c:x};</i><b>{n}</b><small>\\{c:X}</small></div>'
        for c, n in icons)
    html = f"""<!doctype html><meta charset="utf-8"><title>{st.t.name} icons</title>
<style>
@font-face {{ font-family: PreviewIcons; src: url(data:font/{ext};base64,{b64}) format('{fmt}'); }}
:root {{ color-scheme: light dark; }}
body {{ font: 13px system-ui, sans-serif; margin: 24px; }}
.g {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; }}
.c {{ border: 1px solid #8884; border-radius: 8px; padding: 12px; text-align: center; }}
.c.new {{ border: 2px solid #e05; }}
i {{ font: normal 32px PreviewIcons; display: block; margin-bottom: 6px; }}
b {{ display: block; font-weight: 500; word-break: break-all; }} small {{ opacity: .6; }}
</style>
<h1>{st.t.name}: {len(icons)} icons</h1>
<div class="g">{cells}</div>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)


def check_name(n):
    if not NAME_OK.fullmatch(n):
        die(f"icon name '{n}' should be lowercase kebab-case, e.g. 'arrow-left' (use FILE.svg=name to set it)")


# ============================================================================ commands

def cmd_add(args):
    st = State(get_target(args))
    items = expand_svg_args(args.svg, st.css.prefix)
    existing = set(st.css.icons().values()) | {e.name for e in st.json.entries()}
    seen = set()
    for _, n in items:
        check_name(n)
        if n in existing:
            die(f"'{n}' already exists. Use `replace` to change its artwork, or pick another name.")
        if n in seen:
            die(f"'{n}' is given twice")
        seen.add(n)
    if args.code and len(items) > 1:
        die("--code only works when adding a single icon")
    taken = st.codes_in_use()
    ch = Changes()
    nxt = (max(taken) + 1) if taken else 0xE900
    h = st.json.height()
    for p, n in items:
        if args.code:
            code = int(args.code.replace("\\", "").replace("U+", "").replace("u+", ""), 16)
            if code in taken:
                die(f"U+{code:04X} is already used")
        else:
            while nxt in taken:
                nxt += 1
            code = nxt
        taken.add(code)
        paths, width, warns = svg_to_grid_paths(p, h)
        for w in warns:
            warn(f"{n}: {w}")
        ch.add.append((code, n, paths, width))
    built, work = apply_font_changes(st, ch, args.dry_run, [(c, n) for c, n, _, _ in ch.add])
    for code, n, paths, width in ch.add:
        st.json.add(n, code, paths, width)
        kinds = st.css.add(n, code)
        if not kinds:
            warn("no existing stylesheet entry to copy the format from; add the entry by hand")
        print(f"added     : {n:28s} U+{code:04X}  ({', '.join(sorted({k for _, k in kinds})) or 'no stylesheet entry'})")
    commit(st, built, args.dry_run, work)


def cmd_replace(args):
    st = State(get_target(args))
    items = expand_svg_args(args.svg, st.css.prefix)
    ch = Changes()
    h = st.json.height()
    labels = []
    for p, n in items:
        code, name = st.resolve(n)
        paths, width, warns = svg_to_grid_paths(p, h)
        for w in warns:
            warn(f"{name}: {w}")
        ch.replace[code] = (paths, width)
        labels.append((code, name))
    built, work = apply_font_changes(st, ch, args.dry_run, labels)
    for code, name in labels:
        e = st.json.by_code(code)
        if e:
            st.json.replace(e, *ch.replace[code])
        else:
            warn(f"'{name}' has no icon in the IcoMoon JSON; font updated, JSON left as is")
        print(f"replaced  : {name:28s} U+{code:04X} (character unchanged, no code changes needed)")
    commit(st, built, args.dry_run, work)


def cmd_remove(args):
    st = State(get_target(args))
    ch = Changes()
    labels = []
    for n in args.name:
        code, name = st.resolve(n)
        ch.remove.add(code)
        labels.append((code, name))
    built, work = apply_font_changes(st, ch, args.dry_run, [])
    for code, name in labels:
        e = st.json.by_code(code)
        if e:
            st.json.remove(e)
        k = st.css.remove(code)
        print(f"removed   : {name:28s} U+{code:04X} ({k} stylesheet entr{'y' if k == 1 else 'ies'})")
    print("note      : the character is now free; it won't be reused automatically unless it's the highest one")
    commit(st, built, args.dry_run, work)


def cmd_rename(args):
    st = State(get_target(args))
    code, old = st.resolve(args.old)
    new = args.new.strip().lstrip(".")
    if new.startswith(st.css.prefix):
        new = new[len(st.css.prefix):]
    check_name(new)
    if new in set(st.css.icons().values()) | {e.name for e in st.json.entries()}:
        die(f"'{new}' already exists")
    n = st.css.rename(code, new)
    e = st.json.by_code(code)
    if e:
        st.json.rename(e, new)
    print(f"renamed   : {old} -> {new}  (U+{code:04X}; {n} stylesheet entr{'y' if n == 1 else 'ies'}; fonts unchanged)")
    if args.dry_run:
        print("\nDRY RUN - nothing written")
        return
    st.json.save()
    for p in st.css.save():
        print("  " + st.t.rel(p))
    print("  " + st.t.rel(st.json.path))
    p = st.css.prefix
    print(f"\nnext      : search the code for '{p}{old}' and '{old}' (e.g. icon name lists) and update usages")


def cmd_check(args):
    st = State(get_target(args))
    t = st.t
    print(f"target    : {t.name}")
    print(f"icomoon   : {t.rel(t.icomoon)} ({st.json.fmt} format, {len(st.json.entries())} icons)")
    print("fonts     : " + ", ".join(t.rel(p) for p in t.fonts))
    print("styles    : " + ", ".join(t.rel(p) for p in t.stylesheets) + f"  (prefix '{st.css.prefix}')")
    kinds = sorted({e.kind for e in st.css.all_entries()})
    print(f"formats   : stylesheet entry kinds: {', '.join(kinds) or 'none found'}")
    codes = st.codes_in_use()
    if codes:
        print(f"codes     : U+{min(codes):04X}..U+{max(codes):04X}, next free U+{max(codes) + 1:04X}")
    probs = st.problems()
    print(f"\n{'OK - everything is in sync' if not probs else f'{len(probs)} issue(s):'}")
    for p in probs[:50]:
        print("  - " + p)
    if len(probs) > 50:
        print(f"  ... and {len(probs) - 50} more")
    if args.list:
        jn = {e.code: e.name for e in st.json.entries()}
        sn = st.css.icons()
        fc = set(cmap_of(st.ref))
        print("\n  code    stylesheet name              json name")
        for c in sorted(set(jn) | set(sn) | fc):
            if c is None:
                continue
            print(f"  U+{c:04X}  {sn.get(c, '-'):28s} {jn.get(c, '-')}{'' if c in fc else '   (not in font)'}")
    sys.exit(1 if probs and args.strict else 0)


# ---------------------------------------------------------------------------- discover

GENERIC_DIRS = {"icomoon", "fonts", "font", "assets", "src", "public", "static", "styles", "style", "css",
                "scss", "icons", "icon", "lib", "libs", "apps", "app", "packages", "projects", "resources", "www"}


def target_name(json_path, root, taken):
    stem = re.sub(r"(\.icomoon)?\.json$", "", os.path.basename(json_path))
    rel = os.path.relpath(os.path.dirname(json_path), root).split(os.sep)
    if stem.lower() in {"selection", "icomoon", "untitled", "project", "icons"}:
        stem = next((d for d in reversed(rel) if d.lower() not in GENERIC_DIRS and d != "."), "icons")
    name = kebab(stem) or "icons"
    n, i = name, 1
    while n in taken:
        i += 1
        n = f"{name}-{i}"
    return n


def cmd_discover(args):
    root = repo_root(args.root)
    files = repo_files(root)
    jsons, fonts, styles = [], [], []
    for p in files:
        low = p.lower()
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        if low.endswith(".json") and size < 50_000_000 and not low.endswith(("package-lock.json", "package.json",
                                                                             "tsconfig.json", "composer.lock")):
            jsons.append(p)
        elif low.endswith(BINARY_FONT_EXTS) or low.endswith(".eot"):
            fonts.append(p)
        elif low.endswith(".svg") and size > 200:
            fonts.append(p)
        elif low.endswith(STYLE_EXTS) and size < 3_000_000 and not low.endswith(".min.css"):
            styles.append(p)

    projects = []
    for p in jsons:
        try:
            with open(p, encoding="utf-8") as f:
                head = f.read(4096)
            if "IcoMoon" not in head and "iconSets" not in head and '"properties"' not in head:
                continue
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if not looks_like_icomoon(data):
                continue
            ij = IcoMoonJson(p)
            codes = {e.code for e in ij.entries() if e.code is not None}
            if codes:
                projects.append((p, ij, codes))
        except Exception:
            continue
    if not projects:
        print("No IcoMoon project/selection JSON found in the repo.")
        print("If the project only has the font + stylesheet, it needs the IcoMoon JSON (export it from icomoon.io "
              "via 'Download JSON' in the project manager) before this tool can add icons.")
        sys.exit(2)

    font_info = []
    for p in fonts:
        try:
            if p.lower().endswith(".svg"):
                with open(p, encoding="utf-8", errors="ignore") as f:
                    if "<font" not in f.read(5000):
                        continue
                font_info.append((p, svg_font_codes(p)))
            elif p.lower().endswith(".eot"):
                font_info.append((p, None))
            else:
                font_info.append((p, font_codes(p)))
        except Exception:
            continue

    style_info = []
    for p in styles:
        try:
            with open(p, encoding="utf-8") as f:
                txt = f.read()
        except Exception:
            continue
        if "\\" not in txt and "content" not in txt:
            continue
        es = parse_style(txt)
        if es:
            style_info.append((p, es))
    varmap = {e.tok: e.code for _, es in style_info for e in es if e.kind == "var"}

    cfg = load_config(root) or {}
    targets = {} if args.write and not args.merge else dict(cfg.get("targets", {}))
    proposal = {}
    for jp, ij, codes in projects:
        if any(os.path.normpath(os.path.join(root, v.get("icomoon", ""))) == jp for v in targets.values()):
            continue
        fsel = []
        for fp, fc in font_info:
            if fc and len(fc & codes) >= max(1, 0.6 * len(fc)):
                fsel.append(fp)
        for fp, fc in font_info:  # legacy .eot next to a selected font
            if fc is None and any(os.path.splitext(fp)[0] == os.path.splitext(s)[0] for s in fsel):
                fsel.append(fp)
        ssel = []
        for sp, es in style_info:
            ec = {e.code if e.code is not None else varmap.get(e.ref) for e in es}
            ec.discard(None)
            if ec and len(ec & codes) >= max(1, 0.5 * len(ec)):
                ssel.append(sp)
        name = target_name(jp, root, set(targets) | set(proposal))
        prefix = ij.font_prefix() or (Stylesheets(ssel, None).prefix if ssel else "icon-")
        proposal[name] = {"icomoon": os.path.relpath(jp, root),
                          "fonts": [os.path.relpath(f, root) for f in sorted(fsel)],
                          "stylesheets": [os.path.relpath(s, root) for s in sorted(ssel)],
                          "prefix": prefix}

    if not proposal:
        print(f"All IcoMoon projects are already in {CONFIG_NAME}.")
        return
    print(json.dumps({"targets": proposal}, indent=2))
    for name, v in proposal.items():
        if not v["fonts"]:
            print(f"\n! {name}: no font files matched the JSON's characters")
        if not v["stylesheets"]:
            print(f"\n! {name}: no stylesheet with matching characters; set 'stylesheets' by hand")
        dup_dirs = {os.path.dirname(f) for f in v["fonts"]}
        if len(dup_dirs) > 1:
            print(f"\n! {name}: font files found in several folders ({', '.join(sorted(dup_dirs))}); "
                  "remove copies that are build output or IcoMoon download leftovers")
        dup_styles = [s for s in v["stylesheets"] if re.search(r"demo|example|docs?/", s, re.I)]
        if dup_styles:
            print(f"\n! {name}: these look like demo/doc files, probably not the real stylesheet: {', '.join(dup_styles)}")
    if args.write:
        targets.update(proposal)
        with open(os.path.join(root, CONFIG_NAME), "w", encoding="utf-8") as f:
            json.dump({"targets": targets}, f, indent=2)
            f.write("\n")
        print(f"\nwrote {CONFIG_NAME}")
    else:
        print(f"\n(not written - rerun with --write to save to {CONFIG_NAME})")


# ============================================================================ main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=".", help="anywhere inside the repo (default: cwd)")
    tgt = argparse.ArgumentParser(add_help=False, parents=[common])
    tgt.add_argument("--target", "-t", help=f"target name from {CONFIG_NAME} (optional if there is only one)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("discover", parents=[common], help="find icon fonts and propose " + CONFIG_NAME)
    p.add_argument("--write", action="store_true")
    p.add_argument("--merge", action="store_true", help="keep existing targets when writing")
    p.set_defaults(fn=cmd_discover)

    p = sub.add_parser("check", parents=[tgt])
    p.add_argument("--list", action="store_true")
    p.add_argument("--strict", action="store_true", help="exit 1 on issues (for CI)")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("add", parents=[tgt])
    p.add_argument("--svg", action="append", required=True, help="FILE.svg, FILE.svg=name, or a folder")
    p.add_argument("--code", help="force a character for a single icon, e.g. F081")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_add)

    p = sub.add_parser("replace", parents=[tgt])
    p.add_argument("--svg", action="append", required=True, help="FILE.svg=name (or FILE.svg named like the icon)")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_replace)

    p = sub.add_parser("rename", parents=[tgt])
    p.add_argument("--from", dest="old", required=True)
    p.add_argument("--to", dest="new", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_rename)

    p = sub.add_parser("remove", parents=[tgt])
    p.add_argument("--name", action="append", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_remove)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

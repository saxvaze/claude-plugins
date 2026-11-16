# Formats reference

Read this when `discover` got something wrong, when writing `.svg-to-font.json` by hand, or when a stylesheet uses a pattern not listed here.

## `.svg-to-font.json`

At the repo root (an older `.iconfont.json` is still read). Paths are relative to the root. One entry per icon font ("target"):

```json
{
  "targets": {
    "core": {
      "icomoon": "apps/core/icomoon/core.icomoon.json",
      "fonts": [
        "apps/core/public/fonts/icomoon/Untitled.ttf",
        "apps/core/public/fonts/icomoon/Untitled.woff",
        "apps/core/public/fonts/icomoon/Untitled.woff2"
      ],
      "stylesheets": ["apps/core/public/styles/icomoon/icons.css"],
      "prefix": "icon-"
    }
  }
}
```

- `icomoon` — the IcoMoon project file (`*.icomoon.json`, has `iconSets`) or a `selection.json` (has `icons[].properties`). Both work.
- `fonts` — every font file served for this icon font. All are rebuilt. Supported: `.ttf`, `.otf`, `.woff`, `.woff2` (needs `brotli`), IcoMoon's SVG font (`.svg` containing `<font>`). `.eot` can be listed but isn't rebuilt (a warning is shown).
- `stylesheets` — every file holding per-icon entries. List both files when names and characters are split (IcoMoon's `variables.scss` + `style.scss`). Don't list files that only hold `@font-face` or shared `[class^="icon-"]` rules.
- `prefix` — class/variable prefix. Optional; defaults to the JSON's `preferences.fontPref.prefix`, then to what's most common in the stylesheets.

## Stylesheet entries the script understands

New entries are made by copying the **last entry of the same kind in the same file** (indentation, quotes, hex case and padding preserved) and inserting it right after that one. Remove and rename edit the same entries. Kinds:

| Kind | Example |
|---|---|
| rule | `.icon-edit::before { content: '\F081'; }` — also `:before`, multi-line, extra declarations, `!important` |
| rule using a variable | `.icon-edit:before { content: $icon-edit; }`, `content: @icon-edit`, `content: var(--icon-edit)` |
| nested (IcoMoon SCSS/LESS export) | `.icon-edit { &:before { content: $icon-edit; } }` |
| variable | `$icon-edit: "\f081";` (Sass), `@icon-edit: "\f081";` (Less), `--icon-edit: "\f081";` (CSS custom property) |
| map entry | `"edit": "\f081",` or `edit: "\f081"` — Sass maps used with `@each`; trailing comma handled |

Not handled (add by hand, copying an existing entry): selector lists sharing one rule, icons defined in JS/TS objects (`{ edit: '\uf081' }`), Stylus, indented `.sass` syntax, IcoMoon multicolor icons (`.icon-x .path1:before`).

## Characters

New icons get the highest character in use (JSON, stylesheets and fonts combined) plus one; `U+E900` if there are none. IcoMoon uses the Private Use Area (`U+E000`–`U+F8FF`). In CSS the character is written as a hex escape: `\e905` / `\E905`.

## How placement works

New glyphs are converted from SVG (strokes outlined, transforms applied, white shapes become holes, all scaled to the JSON's grid, usually 1024 high, keeping the SVG's aspect ratio). The script then fits the mapping from the JSON grid to font units on the existing icons that appear in both, so new glyphs use the same baseline, size and side-bearing as the rest of the font, whatever settings IcoMoon was exporting with.

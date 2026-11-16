---
name: svg-to-font
description: Add, replace, rename or remove icons in an IcoMoon icon font — updating the IcoMoon JSON, the font files (ttf/otf/woff/woff2/svg) and the CSS/SCSS/LESS that maps icon classes to characters — entirely locally, without the IcoMoon website. Use whenever the user wants to put an SVG into their icon font, add or change an `.icon-*` class, update or swap an icon's artwork, delete an icon, regenerate icon font files, or check why an icon shows as a blank box, in any project layout or framework (Angular, React, Nx, plain HTML…), even if they just drop an SVG and say "add this to our icons".
---

# svg-to-font

An IcoMoon icon font is three things that must stay in sync: the **IcoMoon JSON** (the project file or `selection.json`, holding each icon's SVG path and character), the **font files**, and one or more **stylesheets** mapping names to characters (`.icon-edit::before { content: "\e905"; }`, `$icon-edit: "\e905";`, a Sass map…). `scripts/svg_to_font.py` updates all three locally. Existing glyphs are copied unchanged from the current fonts, only new artwork is drawn, and every rebuilt font is self-checked before anything is written.

Below, `RUN` stands for the command that runs the script (Step 0). Run it from inside the user's repo.

## Step 0 — how to run the script

`SCRIPT` is `${CLAUDE_SKILL_DIR}/scripts/svg_to_font.py` (outside Claude Code: `scripts/svg_to_font.py` in the folder containing this file). It needs Python 3.11+ and the exact package versions in `scripts/requirements.txt`.

1. If `python3 -c "import fontTools, picosvg"` succeeds, `RUN` is `python3 SCRIPT`.
2. Otherwise tell the user the script needs a few Python packages, then install the pinned versions for their user only: `python3 -m pip install --user -r ${CLAUDE_SKILL_DIR}/scripts/requirements.txt`. If pip refuses (externally managed Python, Nix), make a venv in `/tmp/svg-to-font-venv`, install the requirements there, and use its `python` as `RUN`. Never add these packages to the project's own dependency files.

## Step 1 — make sure the project is set up

Commands read `.svg-to-font.json` at the repo root (an older `.iconfont.json` also works). If it doesn't exist, set it up — this happens once per project:

```bash
RUN discover
```

It searches the repo for IcoMoon JSON files, then finds the fonts and stylesheets whose characters match. Show the user what it found in plain words — one line per target: the JSON, font files and stylesheets — and repeat any `!` warnings it printed (demo files, font copies in several folders, nothing matched). Ask them to confirm, then run `RUN discover --write` and suggest committing `.svg-to-font.json` so teammates skip this step. If something is wrong or missing, edit `.svg-to-font.json` by hand; the format is in `references/formats.md`. Run `RUN discover --write --merge` later to add a newly created icon font without touching existing targets.

If discovery finds no IcoMoon JSON, explain that the tool needs it (it's the source of the icons' outlines) and that it can be downloaded from the project on icomoon.io once; don't try to rebuild one from the font.

## Understanding the request

Typical ways to call it (the command prefix depends on how the skill is installed, e.g. `/saxvaze:svg-to-font`): `add ~/Downloads/pencil.svg as edit`, `add ./new-icons/`, `replace edit with pencil-v2.svg`, `rename edit pencil`, `remove old-logo`, `check`. A word before the action that matches a target name (`admin add …`) selects that target; pass it as `--target`. With one target, never ask. With several and no hint, ask which, offering the target names.

Icon names are the part after the class prefix: `.icon-arrow-left` → `arrow-left`. The script accepts either form.

## Add icons

1. **Collect SVGs.** A file path or a folder (the user may drag files into the prompt; that inserts paths). Pasted `<svg>` markup → save to `/tmp/<name>.svg`. A PNG/JPG/screenshot → stop and ask for the SVG; fonts need vector outlines.
2. **Names.** `--svg file.svg=name` sets a name; otherwise it comes from the file name in kebab-case (`Arrow Left.svg` → `arrow-left`). Run `RUN check --list` to see existing names, and if derived names don't fit the project's naming style (or carry junk like `ic_24px`), propose better ones before adding.
3. **Dry run**, then look:
   ```bash
   RUN add --svg ./icons/ --svg ~/Downloads/pencil.svg=edit --dry-run
   ```
   View every `png:` image it prints and check each icon is upright, not mirrored, not clipped. Relay `WARNING` lines in plain words (e.g. "the white circle became a hole — font icons are single-colour").
4. **Apply** with the same command without `--dry-run`. (`--code E950` forces a character, single icon only, when the user asks.)
5. **Other icon lists.** Many projects also list icon names elsewhere (a TypeScript union or enum, an icon picker, Storybook, docs). Pick three existing icon names and search for files containing all of them, outside the files in `.svg-to-font.json`:
   ```bash
   rg -l -F home --glob '!node_modules' | xargs rg -l -F square | xargs rg -l -F circle
   ```
   If a real list turns up, show it and offer to add the new names in the same style.
6. **Report**: each new name with its character, the files changed (`git status --short`), the `preview:` page (every icon rendered from the new font; new ones highlighted), and a usage example that copies how the codebase already uses icons.

## Replace an icon's artwork

`RUN replace --svg new.svg=edit` (repeat `--svg` for several). Same dry-run → look → apply flow. The character and class stay the same, so no code needs to change — say so.

## Rename an icon

`RUN rename --from edit --to pencil` (with `--dry-run` first if the user is unsure). It updates the stylesheets and JSON; fonts don't change since stylesheets address glyphs by character. Then search for usages of the old name — the class (`icon-edit`), and the bare name in icon lists from step 5 above — matching whole names only so `icon-edit` doesn't hit `icon-edit-outline`:

```bash
rg -n -P --glob '!node_modules' '(?<![\w-])(icon-)?edit(?![\w-])'
```

Show what was found and ask before replacing; bare words like `edit` will have false positives, so judge each hit. Mention what search can't catch: names built at runtime (`` `icon-${name}` ``), names stored in a database or CMS.

## Remove icons

Before removing, search for usages the same way as for rename. If the icon is still used, show where and ask whether to proceed. Then `RUN remove --name old-logo` (repeat `--name` for several; dry-run first). Also remove the name from icon lists found in step 5. Mention that the freed character isn't reused unless it was the highest one.

## Check

`RUN check` (add `--list` for every icon). Use it when the user asks why an icon shows as an empty box or a wrong symbol, after manual edits, or before a release. `--strict` exits non-zero on issues, for CI. Explain issues in plain words and offer fixes, but don't fix pre-existing problems unasked.

## When things go wrong

- **`could not normalise SVG`** — text, embedded images, masks or filters. Ask for a version with text and strokes converted to outlines (Figma: *Outline stroke* + *Flatten*; Illustrator: *Object → Expand*; Inkscape: *Path → Object to Path*).
- **`self-check … nothing written`** — the rebuilt font would have changed existing icons. Don't work around it; show the message to the user.
- **A stylesheet isn't updated** (the result lists no entry kinds, or the user's format isn't in `references/formats.md`) — the script already chose the character; add the entry by hand, copying the last existing entry in that file exactly, then run `check`.
- **Icon looks small or off-centre** — the SVG has empty space around the artwork. The font keeps SVG proportions (like IcoMoon); suggest matching the padding convention of the other icons.
- **Browser still shows the old icons** — cached font. Suggest a hard reload; if the `@font-face` URL has a version query (`icons.woff?v=3`), bump it.
- **`.eot` warning** — that legacy format can't be rebuilt. Suggest dropping it from `@font-face`; no current browser needs it.
- **Multicolor IcoMoon icons** (stylesheet entries with `.path1`, `.path2`) are left untouched and can't be added with this tool.

The updated JSON stays a valid IcoMoon file. If the user ever wants to confirm, they can import it on icomoon.io and see the new icons there.

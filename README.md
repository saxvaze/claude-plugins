# saxvaze — Claude Code plugins

## `/saxvaze:svg-to-font`

Add, replace, rename and remove icons in an **IcoMoon icon font** without opening icomoon.io. Claude updates the IcoMoon JSON, rebuilds every font file and edits your stylesheet, in your project's existing format.

```
/saxvaze:svg-to-font add ~/Downloads/pencil.svg as edit
/saxvaze:svg-to-font add ./new-icons/
/saxvaze:svg-to-font replace edit with pencil-v2.svg
/saxvaze:svg-to-font rename edit pencil
/saxvaze:svg-to-font remove old-logo
/saxvaze:svg-to-font check
```

You don't have to type the command: asking Claude something like "add this SVG to our icon font" also triggers the skill.

### Install

In Claude Code:

```
/plugin marketplace add saxvaze/claude-plugins
/plugin install saxvaze@saxvaze-plugins
```

To install it for everyone working on a repository, add this to the repo's `.claude/settings.json`; teammates are asked to install it when they trust the folder:

```json
{
  "extraKnownMarketplaces": {
    "saxvaze-plugins": { "source": { "source": "github", "repo": "saxvaze/claude-plugins" } }
  },
  "enabledPlugins": { "saxvaze@saxvaze-plugins": true }
}
```

Updates: `/plugin marketplace update saxvaze-plugins`.

**Requirements:** Python 3.9+. With [uv](https://docs.astral.sh/uv/) installed nothing else is needed; otherwise Claude installs `fonttools`, `picosvg`, `brotli` and `pillow` with `pip --user` on first use. Nothing is added to your project's dependencies.

### Works with your layout

The first run searches the repo and writes `.svg-to-font.json` (commit it so teammates skip setup). Any folder structure and framework works — the skill only edits files. Monorepos with several icon fonts get one target each (`/saxvaze:svg-to-font admin add …`).

| | Supported |
|---|---|
| IcoMoon files | project `*.icomoon.json`, `selection.json` |
| Fonts | `.ttf`, `.otf`, `.woff`, `.woff2`, IcoMoon SVG fonts |
| Stylesheets | CSS `::before` rules, IcoMoon's SCSS/LESS export, Sass/Less variables, CSS custom properties, Sass maps |

Details: [`references/formats.md`](skills/svg-to-font/references/formats.md).

### Safe by design

- Existing glyphs are copied from your current fonts, never redrawn; every rebuilt font is checked so existing icons can't move.
- New glyphs are placed with a transform fitted to your existing icons, so they line up with the rest.
- Strokes are converted to outlines, transforms applied, white shapes become cut-outs.
- Every change can be previewed (`--dry-run`, a PNG per icon, an HTML page of all icons) before files are written.

### Limitations

- Needs the IcoMoon JSON, which holds the icons' outlines. Download it once from icomoon.io if your repo only has the fonts.
- `.eot` files aren't rebuilt; IcoMoon multicolor icons and variable fonts aren't supported.

## Repository layout

```
.claude-plugin/
  marketplace.json      marketplace "saxvaze-plugins", one plugin
  plugin.json           plugin "saxvaze" (the /saxvaze: prefix)
skills/
  svg-to-font/          the skill: SKILL.md, scripts/, references/
tests/run_tests.py      end-to-end tests over four sample project styles
```

New skills go in `skills/<name>/` and become `/saxvaze:<name>`. Bump `version` in `.claude-plugin/plugin.json` when releasing so users get the update.

## Development

```bash
pip install fonttools picosvg brotli pillow opentype-sanitizer
npm install -g sass less        # optional: compiles the edited stylesheets in tests
python3 tests/run_tests.py
claude --plugin-dir .           # try the plugin locally without installing
```

The tests build four fake projects — an Nx-style monorepo with plain CSS, an untouched IcoMoon SCSS export with woff2/SVG/EOT fonts, a React-style app with LESS + CSS variables, and a Sass map — and run every command against each, then compile the stylesheets and validate the fonts with the same sanitizer browsers use. CI runs them on every push.

## License

MIT

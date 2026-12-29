# SVG to Font

Turn SVG files into icons in your project's icon font, without leaving your editor. **SVG to Font** is a Claude Code skill for projects that use an icon font made with [IcoMoon](https://icomoon.io): give Claude an SVG and a name, and it updates the IcoMoon project file, rebuilds every font file and adds the class to your stylesheet in the style your project already uses. It can also replace an icon's artwork, rename an icon, remove icons, and check that everything is in sync.

```
/saxvaze:svg-to-font add ~/Downloads/pencil.svg as edit
/saxvaze:svg-to-font add ./new-icons/
/saxvaze:svg-to-font replace edit with pencil-v2.svg
/saxvaze:svg-to-font rename edit pencil
/saxvaze:svg-to-font remove old-logo
/saxvaze:svg-to-font check
```

You don't have to type the command: asking Claude something like "add this SVG to our icon font" also uses the skill.

SVG to Font is an independent project and isn't affiliated with or endorsed by IcoMoon.

## How it works

1. **One-time setup per project.** The first run searches the repository for the IcoMoon JSON, the font files and the stylesheets that map class names to characters, shows you what it found, and saves it to `.svg-to-font.json` at the repo root. Commit that file so teammates skip this step. Monorepos with several icon fonts get one entry ("target") each.
2. **Adding an icon.** The SVG is converted into a single filled shape (strokes outlined, transforms applied, white shapes turned into holes), given the next free character, added to the IcoMoon JSON, and drawn into every font file. Claude shows you a preview image of each new icon before writing anything.
3. **Stylesheet entries** are copied from your existing ones, so indentation, quotes and hex style match.
4. **Afterwards** Claude looks for other places your project lists icon names, such as a TypeScript type, and offers to update them.

| | Supported |
|---|---|
| IcoMoon files | project `*.icomoon.json`, `selection.json` |
| Fonts | `.ttf`, `.otf`, `.woff`, `.woff2`, IcoMoon SVG fonts |
| Stylesheets | CSS `::before` rules, IcoMoon's SCSS/LESS export, Sass/Less variables, CSS custom properties, Sass maps |

Existing icons are never redrawn: their glyphs are copied from your current fonts, and every rebuilt font is checked so they can't move. More detail: [`formats.md`](skills/svg-to-font/references/formats.md).

## What it runs and changes on your machine

- **Runs** one bundled Python script, [`svg_to_font.py`](skills/svg-to-font/scripts/svg_to_font.py), plus `git ls-files` to list the repository's files, and `rg`/`grep` searches for icon usages.
- **Installs**, only if missing and after telling you: the Python packages pinned in [`requirements.txt`](skills/svg-to-font/scripts/requirements.txt) (fonttools, picosvg, skia-pathops, brotli, pillow), for your user or in a temporary virtual environment. Nothing is added to your project's dependencies.
- **Writes** only the files listed in `.svg-to-font.json` (the IcoMoon JSON, the font files and the stylesheets), `.svg-to-font.json` itself, and preview files in your system's temp folder. Code that uses a renamed or removed icon is changed only after you confirm.
- **Network:** none. No telemetry, no uploads, and the IcoMoon website isn't contacted.

## Install

In Claude Code:

```
/plugin marketplace add saxvaze/claude-plugins
/plugin install saxvaze@saxvaze-plugins
```

To offer it to everyone working in a repository, add this to the repository's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "saxvaze-plugins": { "source": { "source": "github", "repo": "saxvaze/claude-plugins" } }
  },
  "enabledPlugins": { "saxvaze@saxvaze-plugins": true }
}
```

**Requirements:** Python 3.11 or later, and a local checkout of your project, so it's built for Claude Code (and Cowork with a project folder).

## Limitations

- The IcoMoon JSON is required, because it holds the icons' outlines. If your repository only has the fonts, download the JSON once from your IcoMoon project.
- `.eot` files aren't rebuilt; IcoMoon multicolor icons and variable fonts aren't supported.

## Also in this marketplace

[**three.js Game Craft**](plugins/threejs-games/README.md): a skill for building good-looking, smooth three.js games in the browser. Install it with `/plugin install threejs-games@saxvaze-plugins`.

## Development

```
.claude-plugin/        plugin.json (plugin "saxvaze"), marketplace.json, icon
skills/svg-to-font/    SKILL.md, scripts/, references/
tests/run_tests.py     end-to-end tests over four sample project layouts
```

Run the tests with the packages from `requirements.txt` installed (`sass`, `lessc` and `opentype-sanitizer` are optional extras that compile the edited stylesheets and validate fonts like a browser does): `python3 tests/run_tests.py`. Try local changes with `claude --plugin-dir .`. Raise `version` in `plugin.json` for each release.

## License

MIT, see [LICENSE](LICENSE).

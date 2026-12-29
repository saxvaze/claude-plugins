# Claude Code plugins by saxvaze

Skills that teach [Claude Code](https://claude.com/claude-code) to do specific jobs well. Install only the ones you need.

| Skill | What it does | Plugin | Guide |
|---|---|---|---|
| **SVG to Font** | Adds, replaces, renames and removes icons in an IcoMoon icon font, and keeps the font files and stylesheets in step | `saxvaze` | [Read](skills/svg-to-font/README.md) |
| **three.js Game Craft** | Helps build three.js games that look good and run smoothly in the browser | `threejs-games` | [Read](plugins/threejs-games/README.md) |

## Install

In Claude Code, add this marketplace once:

```
/plugin marketplace add saxvaze/claude-plugins
```

Then install what you want:

```
/plugin install saxvaze@saxvaze-plugins
```

```
/plugin install threejs-games@saxvaze-plugins
```

Claude uses an installed skill by itself when your request fits it. Each guide shows how to call it directly, what it needs and what it changes on your machine.

## Update

In a terminal, for each plugin you use:

```
claude plugin update saxvaze@saxvaze-plugins
claude plugin update threejs-games@saxvaze-plugins
```

Then run `/reload-plugins` in Claude Code or start a new session.

## Development

```
.claude-plugin/          marketplace.json, and plugin.json of the plugin "saxvaze"
skills/svg-to-font/      the SVG to Font skill
plugins/threejs-games/   the three.js Game Craft plugin
tests/                   tests of SVG to Font
```

Try a local change with `claude --plugin-dir .` for SVG to Font, or `claude --plugin-dir plugins/threejs-games`. Raise `version` in the plugin's `plugin.json` for each release, or users keep the old copy.

## License

MIT, see [LICENSE](LICENSE).

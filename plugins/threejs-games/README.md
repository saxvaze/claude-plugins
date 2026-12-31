# three.js Game Craft

A Claude Code skill for three.js games that look good and run smoothly. It tells Claude which graphics techniques a scene needs, in what order to build them, which numbers to use, and how to prove that each one works.

It was written while building [Nightline](https://nightline-ecru.vercel.app), a first-person shooter in the browser with everything generated in code. Checked against three.js 0.188, for both `WebGLRenderer` and `WebGPURenderer` (TSL).

## Install

In Claude Code:

```
/plugin marketplace add saxvaze/claude-plugins
/plugin install threejs-games@saxvaze-plugins
```

Claude uses the skill by itself when you work on a three.js game. You can also call it:

```
/threejs-games:threejs-game-craft make the harbour look like a stormy night
/threejs-games:threejs-game-craft why does the game stop when the first enemy explodes?
/threejs-games:threejs-game-craft review the graphics before I publish
/threejs-games:threejs-game-craft what could still be better in this game? Only a list, change nothing
```

## What is in it

| File | Holds |
|---|---|
| [`SKILL.md`](skills/threejs-game-craft/SKILL.md) | The rules, which techniques a scene needs, the build order, the numbers that are usually wrong, the final report |
| [`techniques.md`](skills/threejs-game-craft/references/techniques.md) | 32 techniques, from normal maps to Gerstner waves: how to build each one, what goes wrong, how to check it |
| [`pipeline.md`](skills/threejs-game-craft/references/pipeline.md) | Tested effects chains for WebGL and WebGPU, smoke with soft edges, waves that things can float on, arm and leg joints |
| [`nature.md`](skills/threejs-game-craft/references/nature.md) | Woods that move: one wind, real grass and ferns, bent trunks, uneven ground, and windows with a room behind them |
| [`wood-and-cloth.md`](skills/threejs-game-craft/references/wood-and-cloth.md) | Seven looks of wood with real grain, worn paint, woven seats and carpets, all without picture files |
| [`hits-and-sound.md`](skills/threejs-game-craft/references/hits-and-sound.md) | What a hit causes: marks that stay on moving bodies, damage you can read, falling bodies, sound by material, and measuring how loud a sound is |
| [`speed-and-traps.md`](skills/threejs-game-craft/references/speed-and-traps.md) | Limits, stutter, lamps, phones, strange errors, names that are out of date |
| [`gameplay.md`](skills/threejs-game-craft/references/gameplay.md) | Movement that is the same at every frame rate, collision, enemies, comfort, saving, tests |

The skill is text only. It runs no scripts, installs nothing and uses no network.

## Update

```
claude plugin update threejs-games@saxvaze-plugins
```

Then run `/reload-plugins` or start a new session. What changed is in [CHANGELOG.md](CHANGELOG.md).

## Credits

The list of 32 keywords and the idea of one switch for each come from a video by [AI Pulse Georgia](https://www.instagram.com/p/DhfMJMhqkOa/). The notes, numbers and code were written for this skill.

This is an independent project. It is not affiliated with three.js.

## License

MIT, see [LICENSE](LICENSE).

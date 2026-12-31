---
name: threejs-game-craft
description: Use when building, restyling, reviewing or speeding up a three.js game or real-time 3D scene in the browser, with WebGLRenderer, WebGPURenderer or TSL. Triggers include "make it look better", "realistic", "AAA" or "it looks flat or cheap"; adding bloom, shadows, water, waves, weather, wind, grass, trees, snow, particles, motion blur, god rays or any other visual effect; a game that stutters, runs slowly, looks different on phones or behaves differently at other frame rates; hits, damage and weapon or engine sound that feel weak; and calling a game or its graphics finished.
license: MIT
---

# three.js game craft

A real-time picture looks good when a few techniques are chosen for the scene, built in the right order, and each one is seen to work. Checked against **three.js 0.188** (December 2026). Names change often: before you import something, look for it in `node_modules/three`.

**Which rules win:** the user's request, then the project's own `CLAUDE.md` or `AGENTS.md`, then this skill.

## Rules that matter most

1. **The game comes first.** One playable minute with plain shapes: move, act, win or lose, restart. Then graphics.
2. **Shape, then material, then light, then effects.** Bloom does not make a box look good.
3. **Every effect has a switch that works while the game runs.** A constant at the top of the file is not a switch. It proves that the effect does something, finds what costs time, and makes the lower quality level.
4. **Prove it with two pictures.** Same camera, switch off and on. If you cannot see the difference, fix the effect or remove it.
5. **Numbers, not adjectives.** Not "a dense forest" but "three tree models, one `InstancedMesh` each per 40 m block, 20,000 trees, under 60 draw calls".
6. **Choose; do not collect.** A desert has no Gerstner waves.
7. **An effect never hides what the player has to see**: enemies, edges, the way forward, the interface.
8. **Look at the picture yourself.** A build without errors is not proof.

## Where to look

Read the page when you reach that work, not all of them at the start.

| You are about to | Read |
|---|---|
| Build or fix one of the 32 techniques | [references/techniques.md](references/techniques.md): how to build it, what goes wrong, how to check it. Search for `**<number>.` |
| Set up the renderer, effects chain, soft smoke, waves, or arm and leg joints | [references/pipeline.md](references/pipeline.md): tested code to copy |
| Make shots, blows, damage, falling bodies or sounds feel right | [references/hits-and-sound.md](references/hits-and-sound.md) |
| Make woods, grass, wind, uneven ground, or windows one can look into | [references/nature.md](references/nature.md) |
| Make wood, painted boards, furniture, seats, carpets or other cloth | [references/wood-and-cloth.md](references/wood-and-cloth.md) |
| Add lamps, shadows, loading, quality levels or phone support, or find what is slow | [references/speed-and-traps.md](references/speed-and-traps.md) |
| Write movement, collision, enemies, comfort settings, saving or tests | [references/gameplay.md](references/gameplay.md) |

## 1. Decide first

Take the answer from the request or the project. Otherwise choose, and tell the user in one line each.

| Decision | Default |
|---|---|
| Look | One sentence naming the place, the time of day, the weather and three main colours |
| Camera | First person, chase or top-down. It decides where detail is worth making |
| Target | 60 frames a second on an average laptop at medium quality; 30 or more on a phone |
| Assets | Generated in code unless the user supplies or allows files. Check the licence of every file |
| Units | 1 unit = 1 metre, seconds, y up |
| Renderer | See below. Never mix the two, and do not move an existing game unless asked |

| | `WebGPURenderer` with TSL | `WebGLRenderer` with GLSL |
|---|---|---|
| Use it for | **A new game that wants many of these techniques** | An existing WebGL game, or a small one |
| Without WebGPU | Falls back to WebGL 2 by itself | – |
| Own shaders | TSL nodes only. `ShaderMaterial` is rejected | `ShaderMaterial`, `onBeforeCompile` |
| Effects chain | `RenderPipeline` | `EffectComposer` |
| Ready in the addons | AO, god rays, motion blur, TRAA, SSR, bloom, LUT, depth of field | Bloom, LUT, SMAA, FXAA, depth of field. **No AO, SSR, god rays or motion blur: you write them** |

### A game that already exists

1. **Read what it does before you advise it.** Search the code for each technique you want to propose. A good game has most of them already, sometimes in a better form than here.
2. **Measure before you promise speed.** Which part of the frame is slow in the busiest view?
3. **Give a short list first**, at most six lines: what is missing now, what the player will notice, small, medium or large. Say also what you would leave alone. Change nothing yet.
4. **One item at a time**, each compared with the old version and accepted before the next.

## 2. Choose the techniques

**Always:** 3 normal map, 4 PBR, 5 mesh detail, 6 roughness map, 8 ambient occlusion, 9 sky as light, 10 soft shadows, 19 light falloff, 21 tone mapping, 22 texture mapping, 32 color grade. For anything large, also 1 noise and 7 instancing.

| Scene | Add |
|---|---|
| Snow, sand, mud | 2 trails, 11 particles, 13 subsurface scattering |
| Forest, grass | 7 instancing, 13 (leaves), 17 volumetric light, 24 Fresnel |
| Night city, tunnel, interior | 15 planar reflection (wet floor), 17, 18 emissive maps, 20 bloom |
| Lake, river, pool | 15, 23 caustics, 24, 25 depth absorption |
| Open sea | 24, 25, 26 Gerstner waves, 27 buoyancy, 28 foam |
| Storm | 11 (rain), 29 cloth, 30 clouds, 31 lightning |
| Vehicles and speed | 2, 11, 16 motion blur |
| People and creatures | 13 (skin), 14 inverse kinematics, 29 |
| Things that break | 11, 12 Voronoi fracture |

## 3. Build in this order

Finish a stage, look at it, then go on.

| Stage | Build | Techniques |
|---|---|---|
| 0 | Loop, input, collision, one playable minute, the switches | – |
| 1 | Shapes and scale: outlines, bevels, terrain | 1, 5 |
| 2 | Surfaces | 3, 4, 6, 22 |
| 3 | Light: sky, sun, shadows, tone mapping | 9, 10, 19, 21 |
| 4 | Filling the world | 7, 8, 18 |
| 5 | Life and movement | 2, 11, 12, 14, 29 |
| 6 | Water and weather | 15, 23, 25 to 28, 30, 31 |
| 7 | Finish | 13, 16, 17, 20, 24, 32 |
| 8 | Speed, quality levels, phones, warming up | – |

Tone mapping comes early on purpose. Every colour and lamp tuned without it has to be tuned again.

## 4. Numbers that are usually wrong

Check these in new code and in code you were given, also when nobody asked about them.

| Setting | Right |
|---|---|
| Bloom | Threshold 1 or above, strength 0.2 to 0.5, before tone mapping. Below 1, plain walls glow |
| Light at night (exposure about 1) | Moon 0.3 to 1, hemisphere light 0.7 to 1, `environmentIntensity` 0.3 to 0.45. More of each makes a grey day, not a brighter night |
| Smooth floor facing the sun, the moon or a strong lamp | Roughness 0.5 or more, or broken up by a map. Smoother, and the light burns a white strip into the ground. For a wet street keep the light low and let signs do the mirroring |
| Light shafts, haze, glow | Together they add at most 0.2 to a pixel away from the lamp. Dark walls stay dark behind them |
| Sun or moon | The disc in the sky, the light and the shadows use **one** direction vector |
| Edge smoothing with an effects chain | `antialias: false` and `samples: 0`, then SMAA after tone mapping, or TRAA. Multisampling a detailed scene can cost more than all else together |
| Pixel ratio | At most 1.5 to 2, and on phones a limit on total pixels |
| Movement, animation, recoil | Multiplied by the time that passed. `position.z -= 0.15` in the loop is a bug: it runs twice as fast at 120 Hz |
| Motion blur | Shutter 0.3 to 0.5 of a **frame at 60 Hz**, so it is not stronger on a slow computer |
| Lamps | `decay` 2. Switch one off with `intensity = 0`, never by removing it or with `visible` |
| Colour textures | `SRGBColorSpace`; normal, roughness and height maps `NoColorSpace` |

**If you cannot see the picture**, start everything that adds light at the lower end of its range. Too weak is a small correction; a white screen in front of somebody is a failure.

**The player can turn off** camera shake, motion blur and flashes, in the game itself. These make some people ill. Never more than three flashes in one second.

## 5. Report

End every piece of visual work with this table, one row for each effect you added or changed. Write "not looked at" or "not measured" where that is the truth: the user decides better with a gap than with a guess.

| Effect | Switch | Off and on compared | Cost | Player setting |
|---|---|---|---|---|
| Bloom | `view.set('bloom', false)` | Yes: only the signs change | 0.6 ms | – |
| Motion blur | `view.set('blur', false)` | Not looked at: no browser here | Not measured | Settings, "Motion blur" |

Under the table, say what you left out, what is slow and what you did not test. **If time is short, build fewer effects, not fewer checks.** Without a browser you cannot call it ready: say which two or three views the user should look at first.

## Before you call a game finished

- [ ] It can be played from start to end, and restarted, without errors in the console.
- [ ] You looked at the main view, the darkest place, the brightest place and the busiest moment. The player, the enemies and the way forward can be found at a glance in all four.
- [ ] The whole frame was measured in the busiest view: draw calls, triangles, milliseconds.
- [ ] The first shot, the first explosion and the first enemy do not make the game stop.
- [ ] Loading the same level again leaves `renderer.info.memory` as it was.
- [ ] Low quality and a phone screen were looked at, and the WebGL 2 fallback if you use WebGPU (`forceWebGL: true`).
- [ ] Shake, blur and flashes can be turned off.

## Asking for one technique

A keyword alone gives an average result. When the user asks how to ask, give them this:

> Add **[technique]** to **[place or object]**: **[how, with numbers]**. Put it behind the switch `[name]`. It must stay within **[limit]**. Show me the same view with it off and on.

# Speed, light and traps of three.js

Checked against three.js 0.188. What is marked **WebGL** does not apply to `WebGPURenderer`.

| Looking for | Section |
|---|---|
| Limits for draw calls, triangles, lamps | Budget |
| The game stops for a moment | Stutter |
| Many lamps, light that hides things | Lamps and brightness |
| Phones, Safari, resize | Phones |
| A crash or a wrong picture you cannot explain | Traps |
| An import that is not there | Names that are out of date |

## Budget

Starting limits for the busiest view. Measure on the real target and write down every exception.

| | Laptop | Phone |
|---|---|---|
| Draw calls, shadows included | 300 | 150 |
| Triangles, shadows included | 1.5 million | 0.5 million |
| Lamps that cast shadows | 2 | 1 |
| Real lights at once | 10 | 6 |
| Shadow map | 2048 | 1024 |
| Pixel ratio, at most | 1.5 to 2 | 1.5, with a limit on total pixels |
| Extra full-screen effects | 5 | 2 |

- **`renderer.info` is reset for every pass**, so with an effects chain it shows only the last one, often 1 or 2 triangles. Set `info.autoReset = false` and call `info.reset()` once a frame.
- **Find the cause before you fix it.** Halve the resolution. If it gets much faster, pixels are the problem: effects, see-through layers, resolution. If not, look at draw calls and scripts.
- **Compare with and without a change in the same minutes.** Frame times depend on the battery and on what else is running, so an earlier number proves nothing.
- **Low, medium and high.** Lower in this order: resolution, clouds and shafts, reflections, AO, shadow size, number of copies. Colours and brightness stay the same at every level, or enemies are easier to see on one than on another.
- **Lower the resolution by itself** when frames keep coming late, and be slow to raise it again: double the wait after each try that failed, or the picture pumps.
- **Cut the world into blocks** of 30 to 50 m, merged or instanced per block. A mesh or `InstancedMesh` as large as the map is never culled.
- **Merge what shares a material.** Give surfaces their colour, roughness and metalness through vertex attributes, and a whole car is one draw call.
- **Effects read one depth texture.** Never draw the scene a second time to get depth.
- **`MeshPhysicalMaterial` with clear coat lights every pixel twice.** Use it for a few things near the camera, not for a street full of cars.
- **Create nothing during play.** Reuse vectors, particles, sounds and lamps. Call `dispose()` on geometry, materials, textures and render targets when a level ends.
- **Load the same level three times and compare `renderer.info.memory`.** The numbers must be the same each time. What is forgotten most often is what was made only to warm up: by the end of the level it is no longer in the scene, so a clean-up that walks through the scene does not find it. Keep a list of it.

## Stutter

A stop of 0.1 to 2 s the first time something appears is nearly always a shader being built or a texture being uploaded.

1. **Confirm.** `renderer.info.programs.length` (WebGL) grows at the moment of the stop.
2. **Warm up behind the loading screen.** Put one of everything in the scene, also of what appears later: the explosion, the last enemy, the muzzle flash. Turn off `frustumCulled`, call `await renderer.compileAsync(scene, camera)`, then draw one frame. Compiling alone does not upload textures or build shadow shaders. Free these things with the level.
3. **Compile for the target you draw into** (WebGL). Tone mapping and colour space are part of the shader. Call `renderer.setRenderTarget(yourTarget)` before `compileAsync`, or everything is built twice.
4. **The number of lights is part of every lit shader** (WebGL). Adding a light, removing one, or changing its `visible` or `castShadow` rebuilds them all. Keep the number fixed and set `intensity` to 0.
5. **Shadows of cut-out leaves and of solid things share one depth material** (WebGL). Which variant is needed can depend on the order of drawing, so warm up with both in view and check the count again after a minute of play.
6. **A test that skips the warm-up says nothing about smoothness.**

## Lamps and brightness

- **A hundred lamps, eight real lights.** Keep a list of lamps and a fixed pool of `PointLight`s. A few times a second give the pool to the lamps with the highest `power * range / (4 + distance²)`, and fade each one out and in as it changes hands, so nobody sees the swap. After a teleport skip the fade, or the player stands in the dark.
- **Clustered lighting** (`ClusteredLighting`, TSL) does this for you on WebGPU.
- **A glowing surface lights nothing.** Put a lamp beside it or paint its light onto the ground.
- **A lamp less than 1 m from a pale wall or snow burns a white hole into it.** Move it away, or lower its power.
- **Put a ceiling on what one bright thing adds to the bloom.** Otherwise a strip of light a few pixels wide hides a whole wall. In the bright pass: `c / length(vec2(1.0, brightness / 2.4))`.
- **Blurs count pixels.** The same `UnrealBloomPass` covers a far larger share of a phone screen than of a monitor. Work it out at one fixed height, as in [pipeline.md](pipeline.md).
- **Keep shadow edges still.** Move the shadow camera with the player in whole shadow texels.
- **Low quality without shadows lets the sun shine through roofs.** Keep one coarse shadow map and draw it again only every few metres.
- **Set `mesh.castShadow = false` on small dressing, far scenery and anything moved in a vertex shader**, whose shadow would stay behind.
- **Edges need a bevel to catch light.** 1 to 3 cm is enough.

## Phones

- **Decide two things separately:** what the device can draw, and whether the player uses touch. A tablet with a mouse is a phone for the first and a computer for the second.
- **An iPad says it is a Mac.** `navigator.maxTouchPoints > 1` tells them apart.
- **Do not trust `resize` alone.** iPhones send it before the new size is known. Compare the size in every frame.
- **Never wait for full screen or for the orientation lock.** Some browsers never answer. iPhones let a page fill the screen only when it is started from the home screen.
- **Put buttons where the thumbs reach**, inside `env(safe-area-inset-*)`, and check the interface at 667 x 375.
- **Add `?device=phone` to the address** to force the light version on a computer. Look at both after changing a model.
- **Solid shapes for collision are the same everywhere.** Never derive them from a mesh that was simplified for phones.
- **Keep long hot loops in small functions of their own.** Safari may never optimise one inside a very large function.
- **Test in Safari.** It behaves and performs differently from Chrome.

## Traps

| What you see | Cause and fix |
|---|---|
| A cloned object crashes, or its geometry is a plain object | `clone()` copies `userData` through JSON. Keep geometry, meshes and classes in a `WeakMap` |
| Half a shape is missing; "Computed min/max have NaN values" | `Math.pow` of a cosine just below zero. Use `Math.max(0, …)` |
| Black squares or flashes, only with bloom | One NaN pixel, spread by the blur. Clamp before `pow`, `sqrt` and `normalize`, and stop NaN before the bloom |
| Every surface that faces up is black, others are fine | One NaN pixel in the environment picture (`PMREMGenerator.fromScene`). Often a hand-made shape without normals: call `computeVertexNormals()`. To find it, draw the scene into a float target, look for NaN with `readRenderTargetPixels`, and hide one child after another |
| Something that never moves cannot be hit until it was first seen | Its world matrix was never worked out. Call `updateMatrixWorld()` once after placing it |
| Leaves of a tree lit from the wrong side, only without shadows | Triangles face inwards. Check the winding of generated tubes and trunks |
| Things vanish at the edge of the screen | Bounds are out of date. Call `computeBoundingSphere()` after moving vertices or instances |
| A thrown or animated body vanishes although you stand beside it | The bounds of a `SkinnedMesh` stay where it first stood. `takeBounds` in [hits-and-sound.md](hits-and-sound.md) |
| Smoke or fog that reads depth is not drawn at all; `gl.getError()` gives 1282 (feedback loop) | It reads the depth texture that is being written. Copy it first: `soft.js` in [pipeline.md](pipeline.md) |
| Specks along the edge of an effect inside an `if` | `dFdx`, `dFdy`, `fwidth` or `texture2D` with mipmaps inside a branch. Work them out before it |
| Metal is black | No environment map |
| Flat things flicker on the ground | Two surfaces in one place. `polygonOffset`, or 1 to 2 cm of distance |
| Everything see-through is drawn twice | `DoubleSide` with `transparent`. Set `forceSinglePass = true` |
| Far things flicker | `near` is too small. Raise it before you raise `far` |
| Dark band across a flat floor | AO reads depth between pixels. Round to the middle of a depth pixel |
| Your change to a shader does nothing after an update | `onBeforeCompile` and `ShaderChunk` replace text, and the text changed. Test that the replacement happened |

## Names that are out of date

You may remember the left column. In 0.188 it is gone or about to go.

| Do not write | Write |
|---|---|
| `PCFSoftShadowMap` | `PCFShadowMap` with `shadow.radius` |
| `RGBELoader` | `HDRLoader` |
| `THREE.Clock` | `THREE.Timer`: call `update()` once a frame |
| `PostProcessing` (TSL) | `RenderPipeline` |
| `renderAsync()` | `await renderer.init()` once, then `render()` |
| `LightProbe` | `LightProbeGrid` or `scene.environment` |
| `GTAOPass`, `SSAOPass`, `SAOPass`, `SSRPass` | No longer in the addons. TSL has `ao()` and `SSRNode`; in GLSL write your own |
| `outputEncoding`, `sRGBEncoding` | `outputColorSpace`, `SRGBColorSpace` |

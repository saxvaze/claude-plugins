# The 32 techniques

Checked against three.js 0.188. Search this file for `**<number>.` instead of reading all of it.

| Group | Numbers |
|---|---|
| Ground and shapes | 1 noise, 2 trails, 3 normal map, 4 PBR, 5 mesh detail, 6 roughness map, 22 texture mapping |
| Many things, and what touches what | 7 instancing, 8 ambient occlusion, 12 Voronoi fracture |
| Light | 9 HDRI sky, 10 soft shadows, 13 subsurface scattering, 17 volumetric light, 18 emissive maps, 19 light falloff, 24 Fresnel |
| Movement | 11 particles, 14 inverse kinematics, 16 motion blur, 29 cloth |
| Water, sky and weather | 15 planar reflection, 23 caustics, 25 depth absorption, 26 Gerstner waves, 27 buoyancy, 28 Jacobian foam, 30 raymarched clouds, 31 lightning |
| The finished picture | 20 bloom, 21 tone mapping, 32 color grade |

Each has the reason it exists, how to build it, what goes wrong, and how to check it. *TSL* means `WebGPURenderer`; *GLSL* means `WebGLRenderer`.

## Ground and shapes

**1. Procedural noise** – nature never repeats itself.
- Build: add 3 to 5 octaves of noise. Use it for terrain height, colour, roughness and where things stand. TSL: `mx_fractal_noise_float`, `mx_worley_noise_float`. On the CPU: `SimplexNoise` with a seeded random function. Bend the input of one noise with another for ridges and flow.
- Avoid: `Math.random()` for anything that must be the same after a reload; one octave (it looks like blobs); many octaves per pixel every frame. Bake them into a texture instead.
- Check: no visible repeat from the highest camera position.

**2. Trail renderers** – things leave marks: tyres, feet, blades, bullets.
- Build: a ribbon from a ring buffer of points, one draw call per kind of trail, fading by age. For marks on the ground, draw stamps into a texture that follows the player and use it for height, normal and roughness.
- Avoid: a new mesh for every point; ribbons that join up after a jump (start a new strip); flat marks that flicker against the ground (use `polygonOffset`).
- Check: drive in a circle, jump, stop. No stretched triangles, and memory stays level.

**3. Normal map** – small relief without extra triangles.
- Build: `normalMap` and `normalScale`. Generate it from the same height that made the colour, so that light and dirt agree. Leave its `colorSpace` as `NoColorSpace`.
- Avoid: marking it as sRGB; using it for large shapes, because the outline stays flat. Ruts deeper than about 3 cm need real geometry. If bumps look like dents, flip the sign of `normalScale.y`.
- Check: move a lamp across the surface. The relief must follow.

**4. PBR materials** (physically based rendering) – metal looks like metal and glass like glass.
- Build: `MeshStandardMaterial`. `metalness` is 0 or 1, with values between only where dirt meets metal. Keep base colours away from pure black and pure white. Use `MeshPhysicalMaterial` only where its extra feature is visible: clear coat, transmission, sheen.
- Brushed metal: `anisotropy` on `MeshPhysicalMaterial`. A lamp is smeared **across** the scratches, not along them. three.js smears it along the u direction of the texture, so either u runs across the scratches or `anisotropyRotation` is `Math.PI / 2`. Start at 0.4 and compare with 0: much more, and the metal looks like dull plastic. Fade out drawn scratches where they are thinner than two pixels, or they flicker.
- Wood and cloth: [wood-and-cloth.md](wood-and-cloth.md).
- Avoid: metal without an environment map (it turns black); `transmission` on many objects, since it draws the scene again; light and shadow painted into the colour texture.
- Check: put a metal, a rubber and a glass ball side by side. Anybody can tell which is which.

**5. Mesh detail** – the difference between a car and a toy.
- Build: rounded edges, panel gaps, thickness, bolts, a true outline. Spend triangles where the camera gets close and on the outline. Merge the parts that share a material. Give repeated or distant things an `LOD`.
- Avoid: sharp 90° edges, which catch no light; detail nobody gets near; plain boxes beside the player.
- Check: fill the shape with black. The outline alone must say what it is.

**6. Roughness map** – every surface knows where it is smooth and where it is dull.
- Build: `roughnessMap` uses the **green** channel, `metalnessMap` the **blue** one and `aoMap` the **red** one, so one texture carries all three. Wet: darker colour and lower roughness. Worn: smoother on edges that hands touch.
- Avoid: one roughness for a whole object; values under 0.05 with small bright lamps, which makes the picture sparkle.
- Check: look along the surface towards a light. The reflection must break up.

**22. Texture mapping** – gravel, rock and wood instead of one flat colour.
- Build: set `colorSpace = SRGBColorSpace` on colour textures only. Use mipmaps, `anisotropy` 4 to 8 and the same number of texels per metre everywhere. Project from three sides (triplanar) on cliffs. Hide the repeat with large, slow noise over the tiles. Compress large files to KTX2.
- Avoid: stretched textures on slopes; tiles you can count from above; 4K textures on small props.
- Check: stand on it, then look at it from 100 m.

## Many things, and what touches what

**7. GPU instancing** – a whole forest for a few draw calls.
- Build: at least three different models, one `InstancedMesh` for each. Vary turn, size and tint per copy. Cut the world into blocks, because an `InstancedMesh` is shown or hidden **as a whole**. Far copies use a simple model or a flat picture. `BatchedMesh` suits different shapes that share one material.
- Avoid: one mesh for the whole map; forgetting `instanceMatrix.needsUpdate` or `computeBoundingSphere()` after moving copies; uploading thousands of matrices each frame.
- Check: ten times as many copies must not mean ten times as many draw calls.

**8. Ambient occlusion** – light hardly reaches corners, so things stand *on* the ground.
- Build in TSL: `ao()` at half resolution, given to the scene through `builtinAOContext`, so that it darkens only indirect light ([pipeline.md](pipeline.md)). In GLSL: your own pass, or baked into vertex colours or `aoMap`.
- Avoid: multiplying the finished picture, which also dirties sunlit areas; a radius so large that everything has a black outline.
- Check: show the AO alone. It is white, with soft dark contacts. Nothing floats.

**12. Voronoi fracture** – ice breaks into uneven pieces, not into two halves.
- Build: scatter 10 to 30 seed points, closer together near the hit. A piece is the part of the shape nearest to its seed: cut the shape with the plane halfway to every other seed. Give the cut faces an inner material. Cut while loading, keep the pieces hidden, and swap them in on the hit. Push them away from the point of impact and remove them after a few seconds.
- Avoid: cutting during play; hollow pieces. `ConvexObjectBreaker` cuts with planes through the point of impact: it is *not* Voronoi and needs a convex shape.
- Check: the pieces fill the original shape exactly, and the frame of the hit is not slow.

## Light

**9. HDRI sky** – the picture you see is also the light that falls on everything.
- Build: load `.hdr` with `HDRLoader`, set `mapping = EquirectangularReflectionMapping`, and use it for both `scene.background` and `scene.environment`. **Without files:** draw a sky (`SkyMesh` in TSL, `Sky` in GLSL, or your own) and turn it into light with `PMREMGenerator.fromScene`. Point the sun lamp where the sun is in the picture.
- Avoid: a sky that lights nothing; shadows that point the wrong way; a very bright sun in the sky *and* a sun lamp, which counts the sun twice.
- Check: a chrome ball mirrors the sky. Turn the sky and the light on the ground changes.

**10. Soft shadows** – the further away the thing that casts it, the softer its shadow.
- Build: `PCFShadowMap` with `shadow.radius`. Fit the shadow camera tightly round the view. In large worlds use cascades: `CSMShadowNode` (TSL) or `CSM` (GLSL). Tune `normalBias` first, then `bias`. three.js softens all edges by the same amount. Real softening with distance (PCSS) is a filter of your own, set on `shadow.filterNode` in TSL. Use it for the sun only.
- Avoid: `PCFSoftShadowMap` (removed); more than two lamps that cast shadows; shadows from tiny props.
- Check: no stripes on lit faces, no gap between a foot and its shadow, no shimmer while the camera moves.

**19. Light falloff** – a lamp is strong nearby and weak far away.
- Build: keep `decay = 2`. Set `distance` to where the light no longer matters, to save time. Choose the intensity after tone mapping is on. For dozens of lamps use `ClusteredLighting` (TSL), or a pool that moves a few real lamps to the nearest places (GLSL).
- Avoid: `decay = 0`; adding or removing lamps during play in WebGL, which rebuilds shaders. Set the intensity to 0 instead.
- Check: walk away from a lamp on a dark road. The light fades smoothly, with no edge.

**18. Emissive maps** – the lamps, screens and windows that glow by themselves.
- Build: `emissiveMap` (sRGB) with `emissiveIntensity` above 1, so that bloom picks it up. A glowing surface does **not** light its surroundings: add a lamp beside it, or paint its light onto the ground.
- Avoid: signs too bright to read; everything glowing.
- Check: turn off every other light. Only what should glow is visible.

**17. Volumetric light** – you see the beam because dust or snow hangs in the air.
- Build: sun, moon or a point lamp in TSL: `godrays()` with `bilateralBlur` and `depthAwareBlend` ([pipeline.md](pipeline.md)). It needs a light that casts shadows, and **spot lights are not supported**. For headlights and torches use a cone that fades at its edges and where it meets a surface, or march through a `VolumeNodeMaterial`.
- Avoid: beams in clear air; fog so thick that it hides enemies; banding (add noise, then blur).
- Check: something passing through the beam cuts a dark gap in it.

**13. Subsurface scattering** – wax, snow, skin and leaves glow from inside when lit from behind.
- Build in TSL: `MeshSSSNodeMaterial` with a `thicknessColorNode`. In GLSL: add a small term for light that comes through from behind, stronger where the shape is thin.
- Avoid: confusing it with `SSSNode.js`, which is screen-space **shadows**; using it on stone or metal.
- Check: put the light behind the object. Thin parts glow warm and thick parts stay dark.

**24. Fresnel** – every surface mirrors more when you look along it.
- Build: standard materials already do this, so do not add it twice. Write it yourself for water, glass, shields and grass: `F = F0 + (1 - F0) * (1 - dot(N, V))^5`, with F0 = 0.02 for water and 0.04 for most other things.
- Avoid: a coloured rim on everything; `pow` of a negative number, which gives NaN. Bloom then spreads one bad pixel over the whole screen, so clamp first.
- Check: water is clear when you look down and a mirror near the horizon.

## Movement

**11. Particles** – snow, sparks and dust, each on its own path.
- Build: one draw call per kind, from a fixed pool. Move them on the GPU when there are thousands. Give each its own speed, size, turn and lifetime. Fade them where they meet a surface: `softParticles` in TSL, `soft.js` in [pipeline.md](pipeline.md) for GLSL. Snow and dust take on the colour of the light around them.
- Avoid: creating objects during play; large see-through sprites close to the camera, which are the most common cause of a slow frame; glow on things that do not glow.
- Check: the heaviest burst, right in front of the camera, stays within the frame time.

**14. Inverse kinematics** – you say where the hand goes, and the elbow finds its place.
- Build: for arms and legs, the two-bone formula in [pipeline.md](pipeline.md). For tails and chains use `CCDIKSolver` or FABRIK. Run it **after** the animation and blend it in and out. Feet: cast a ray down, place the foot, then lower the hips.
- Avoid: targets further away than the limb is long; elbows that flip over (use a pole point); reaching the target in one frame.
- Check: turn the wheel all the way and walk up stairs. No joint bends backwards.

**16. Motion blur** – the speed is the same, but now you feel it.
- Build in TSL: `motionBlur()` with `velocity`. Convert it first: velocity runs from -1 to 1 with y up, the picture from 0 to 1 with y down, so multiply by `vec2(0.5, -0.5)`. Then multiply by the share of the frame during which the shutter is open, 0.3 to 0.5. In GLSL: rebuild the movement from depth and the last camera matrix.
- Avoid: `AfterimagePass` as motion blur (it only leaves ghosts); strong blur when the player turns the view. Whatever your own `positionNode` moves smears even when it stands still, unless you also set `positionPrevious` (see `sea.js` in [pipeline.md](pipeline.md)). **It must be a setting that can be turned off**, because it makes some people sick.
- Check: the road streaks while the car, which moves with the camera, stays sharp.

**29. Cloth simulation** – flags, capes and curtains.
- Build: a grid of points held together by distances (Verlet), 3 to 8 passes per step, in **fixed** steps of 1/60 s. Pin some points. The wind changes with time and place, and pushes along the normal. Recalculate the normals. For distant flags a sine wave in the vertex shader is enough.
- Avoid: steps that depend on the frame rate, which make it explode; the same wind for every flag.
- Check: it still hangs calmly after ten minutes and after the browser tab was hidden.

## Water, sky and weather

**15. Planar reflection** – a lake mirrors mountains because the world is drawn a second time, upside down.
- Build: `reflector()` (TSL) or `Reflector` (GLSL) at a quarter to half resolution. Leave small things out of it. Bend the lookup with the normals of the water. Mix it in by Fresnel (24).
- Avoid: more than one mirror in view; mirrors on rough ground, where the environment map or SSR is enough; drawing the mirror when it is not on screen.
- Check: the reflection touches the object exactly at the waterline.

**23. Water caustics** – every small wave is a lens that throws a net of light on the bottom.
- Build: nothing ready-made in three.js. Project a moving pattern onto everything under water, along the direction of the sun. Take the darker of two layers that move differently. Fade it with depth, and leave it out where the bottom is in shadow.
- Avoid: caustics above the water, in shadow or at night; a pattern stuck to the object instead of the world.
- Check: it moves over a stone and the riverbed as one continuous net.

**25. Depth absorption** – sand shows through at the shore, and further out the water turns blue and dark.
- Build: measure how far the view travels through the water: depth behind the surface minus depth of the surface. Then `light = exp(-absorb * metres)` for each colour, with red going first. Start with `absorb = vec3(0.45, 0.09, 0.06)` and tune.
- Avoid: one opacity for all water; using height instead of the distance along the view.
- Check: walk in from the beach. Red things lose their colour first.

**26. Gerstner waves** – sharp crests and wide troughs, which sine waves do not have.
- Build: 3 to 6 waves with different directions and lengths, speed `sqrt(9.81 * k)`. Take the normal from the formula ([pipeline.md](pipeline.md)), and add fine ripples with a normal map.
- Avoid: a total steepness above 1, where the surface loops through itself; all waves in one direction; a grid too coarse for the shortest wave (at least 8 points per wave).
- Check: watch one place for a minute. No visible repeat and no loops at the crests.

**27. Buoyancy** – the road or boat follows the same waves you see.
- Build: use **one** table of waves for the GPU and the CPU. Read the height at 4 or more points of the hull. Push up by how deep each point is, with damping. A Gerstner wave also moves points sideways, so find the height with a few corrections (`heightAt` in [pipeline.md](pipeline.md)).
- Avoid: a second, slightly different formula on the CPU; setting the height directly, which looks glued on.
- Check: put a small ball at `heightAt` on a moving sea. It never sinks in or floats above.

**28. Jacobian foam** – foam appears exactly where a wave folds over.
- Build: the Jacobian from [pipeline.md](pipeline.md) says how much the surface is squeezed. Below about 0.7 there is foam. Multiply it by a foam texture. For foam that stays behind the crest, keep it in a texture that fades over 2 to 4 seconds.
- Avoid: foam by height alone; smooth white blobs without a texture; shiny foam (its roughness is about 0.8).
- Check: foam is born at the crest and stays behind when the wave moves on.

**30. Raymarched clouds** – heavy clouds with real depth.
- Build: march through a layer with 32 to 64 steps, plus 4 to 6 towards the sun. Bake the noise into a tiling 3D texture once. Draw at a quarter to half resolution, shift the start of each ray with noise, and smooth over time. TSL has `RaymarchingBox`. If the player never comes near them, the clouds built into `SkyMesh` and `Sky` cost far less.
- Avoid: full resolution; noise calculated at every step; clouds that ignore the colour of the sun.
- Check: the side near the sun is bright and the underside dark. Measure the time on the weakest target.

**31. Fractal lightning** – a branching bolt that lights the clouds from inside.
- Build: take a line, move its middle sideways, and repeat 5 to 7 times with half the distance. Branch at some points, thinner and shorter. It lives 0.1 to 0.3 s and flickers a little. For a moment, light the clouds and the ground too. The thunder comes `distance / 343` seconds later.
- Avoid: **more than three flashes in one second**, which can cause seizures; offer a setting for reduced flashes. Also avoid a bolt without any light on the world.
- Check: freeze it. It looks like a river from above, not like a zigzag.

## The finished picture

**21. ACES tone mapping** – squeezes strong light the way film does, so that the end of the tunnel is not a white hole.
- Build: `renderer.toneMapping = ACESFilmicToneMapping`, then set `toneMappingExposure`. Do it **once**, after bloom. Keep the picture in `HalfFloatType` until then. ACES makes bright colours paler and shifts their hue. If the game depends on pure colours, compare `AgXToneMapping` and `NeutralToneMapping`.
- Avoid: tone mapping twice; brightening dark scenes with more lamps instead of exposure.
- Check: look from a dark room to a bright window. Both have detail.

**20. Bloom** – a screen cannot be brighter than white, so a ring of light tells the eye that a lamp is bright.
- Build: `bloom()` (TSL) or `UnrealBloomPass` (GLSL), before tone mapping. Set the threshold at 1 or above, so that only real light sources glow, and keep the strength low (0.2 to 0.5).
- Avoid: a bright sky inside the glow, which washes out the whole picture (raise the threshold or lower the sky); a glow that hides an enemy beside a lamp.
- Check: switch it off. The picture must still be good, only less bright.

**32. Color grade** – one mood for all colours, as in a film.
- Build: a LUT after tone mapping: `lut3D()` (TSL) or `LUTPass` (GLSL). One per place, blended over a second or two when the place changes. A few lines for contrast, tint of the shadows and saturation work too.
- Avoid: grading to hide bad lighting; a tint that makes enemies and background the same colour; crushed blacks.
- Check: put a small picture of every place side by side. Each has its own mood and all belong to one game.

## What the 32 leave out

A game with all 32 can still look or feel wrong. Also plan for these:

| Add | Why |
|---|---|
| **Smooth edges** (TRAA, SMAA) | Shimmering edges ruin every other effect. The largest gap in the list |
| **Fog with height and distance** | Depth and scale for almost nothing, and it hides where the world ends |
| **Levels of detail and culling** | What makes instancing affordable |
| **Decals** | Dirt, cracks, bullet marks and paint break up repeated surfaces. On bodies that move: [hits-and-sound.md](hits-and-sound.md) |
| **Wetness** | Darker and smoother after rain. A cheap way to a rich picture |
| **Screen-space reflections** | For wet or polished floors where one flat mirror is not enough |
| **Bounced light** (`LightProbeGrid`, baked light) | Keeps rooms from looking dead in the shade |
| **Depth of field** | For cutscenes and menus. Rarely during play |
| **Camera feel** | Shake, recoil and field of view that follow what happens, all with a setting |
| **Answers to a hit** | Marks, sparks, movement and sound that follow from the material: [hits-and-sound.md](hits-and-sound.md) |
| **Sound** | Half of the feeling of weight. Echo by place, small variations, nothing repeated exactly |
| **Comfort settings** | Off switches for shake, motion blur and flashes |

---

*The 32 keywords and the idea of one switch for each come from a video by [AI Pulse Georgia](https://www.instagram.com/p/DhfMJMhqkOa/). The build notes, numbers, warnings and code were written for this skill.*

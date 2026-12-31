# Woods, wind and windows

What makes an outdoor place look alive from the height of a person's eyes. Built and measured in a finished game (`WebGLRenderer`, three.js 0.188). For `WebGPURenderer` write the same formulas as TSL nodes.

## What gives a wood away as fake

| You see | Do this |
|---|---|
| Grass is a picture on the ground or on crossed cards | Blades of their own: bent strips, dark at the root, thin at the tip |
| Every trunk is a straight cylinder | Bend the axis, taper it, add ridges and roots, 6 to 8 different kinds |
| The ground is one smooth slope | Three sizes of unevenness, and a path worn into it |
| Nothing moves | One wind for everything |
| Everything moves in step, or trembles | The gust travels, and big things move slowly |

## One wind

Write one formula, once in JavaScript (sound, tests, particles) and once in GLSL. It depends on place **and** time, so a gust crosses the wood and the player sees it coming.

```js
export const WIND = { x: 0.8, z: 0.6, speed: 4.6 };            // direction one metre long, metres a second
const smooth = (a, b, v) => { const t = Math.min(1, Math.max(0, (v - a) / (b - a))); return t * t * (3 - 2 * t); };
export function gust(x, z, t) {                                 // 0 still, 1 the strongest gust
  const d = x * WIND.x + z * WIND.z - t * WIND.speed, s = -x * WIND.z + z * WIND.x;
  const a = Math.sin(d * 0.23 + 1.6 * Math.sin(s * 0.071 + d * 0.031)), b = Math.sin(d * 0.083 + s * 0.043 + 2);
  return Math.min(1, 0.12 + 0.88 * smooth(-0.9, 1.15, a * 0.62 + b * 0.62) * (0.8 + 0.2 * Math.sin(t * 0.13)));
}
export const GUST = `
  const vec2 WINDWARD = vec2(0.8, 0.6);
  float gustAt(vec2 p, float t) {
    float d = dot(p, WINDWARD) - t * 4.6, s = dot(p, vec2(-WINDWARD.y, WINDWARD.x));
    float a = sin(d * 0.23 + 1.6 * sin(s * 0.071 + d * 0.031)), b = sin(d * 0.083 + s * 0.043 + 2.0);
    return min(1.0, 0.12 + 0.88 * smoothstep(-0.9, 1.15, a * 0.62 + b * 0.62) * (0.8 + 0.2 * sin(t * 0.13)));
  }`;
```

- **Three speeds:** the trunk leans once in about 6 s, with the square of the height. Branches dip in about 3.5 s. Needles tremble at about one a second, a centimetre or two, only at their ends.
- **Give each point a number `flex`**: 0 at the stem, 1 at the end of a twig. Without it the trunk trembles too.
- **Take the gust at the foot of the plant** (`instanceMatrix[3].xz`), or one tree is torn in different directions. A number made from the same place shifts each plant's rhythm.
- **A shift in world space must be turned into the space of the instance**, or turned trees lean different ways.
- **Give it a switch** (a uniform of 0 or 1). To prove it works, compare two pictures 50 frames apart, wind on and off: with it off almost no pixel may change.
- Shadows need the same movement in their depth material, or they stay behind. Painted shadows may stay.

## Grass and ferns that stand up to a close look

- **A blade** is a strip with 3 or 4 joints. A tuft has about 17 blades 1 cm wide and at most 220 triangles. Point the normals mostly upwards, or half the meadow is black.
- **A fern** is 7 to 9 fronds with two rows of leaflets each, not a textured triangle.
- **Blocks of about 11 m**, one `InstancedMesh` for each kind. Beyond 5 m of the player swap to a tuft with 40% of the blades, each 2.4 times as wide.
- **Let far tufts sink into the ground one after another**, each at its own distance. Nothing pops, and nothing needs blending.
- **Bend the blades away from the player's feet.** It costs one uniform.
- **Keep it short where people aim or search**, and free the path.
- **Dispose of both shapes of a swapped mesh.** The one not in use is not in the scene, so a clean-up that walks the scene misses it.
- Measured on a laptop: 1.0 ms a frame for all grass and ferns.

## Trunks and ground

- **A trunk is an axis with rings round it.** Shift the axis with two slow waves, more above head height. Near the ground stay within about 14 cm of the foot, because the solid box is straight.
- **Push the rings in and out for ridges**, more at the foot, where they become roots. Bark drawn on a round tube still looks like a tube.
- **Ground:** hills (tens of metres), a path 20 to 30 cm lower than its banks, and bumps of a few centimetres. People walk on the first two; the last is only drawn. Test that no step of the path is too steep and that starting places are level.
- **Break the line between two kinds of ground** with noise, needles and small stones. A soft gradient looks like spilled paint.

## Windows with something behind them

A lit picture on a wall gives itself away as soon as the player walks past it, because nothing shifts.

- **Cut real openings** in the wall. Build the side in strips round them; rounded frames hide the seams.
- **Build a shallow room behind**: floor, back wall, ceiling, seats, a table, a lamp. Near and far things then shift against each other by themselves.
- **Describe each window as data made from its number** (`windowOf(car, i)`: who sits there, luggage, how far the blind is down), and test that no two windows side by side are equal.
- **Bake the light of the room into its vertices.** Ten windows with real lamps would cost ten lamps.
- **Glass is its own mesh**, `depthWrite: false`, and its reflection must not fade with its opacity: use premultiplied colours (`OneFactor`, `OneMinusSrcAlphaFactor`).
- **For far away** use a version without the room. Where the room looks smooth and flat, only what stands at the window needs detail.
- A vehicle stops looking like a box when its sides curve in towards the roof and it has ribs, frames and rails that catch the light.

## Before you call it done

- [ ] Stand still for ten seconds: a gust passes and reaches near and far plants one after another.
- [ ] Walk along the windows: the inside shifts, and no two are alike.
- [ ] Look down at your feet, then along the path, then through the scope or zoom.
- [ ] Measure with and without the plants in the same run, and load the level twice to check the memory.
- [ ] A bot walks the whole level on the new ground.

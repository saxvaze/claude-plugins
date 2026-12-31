# Wood and woven cloth

How to make boards, furniture, gun stocks, seats and carpets look like what they are, without picture files. Built and measured in a finished game (`WebGLRenderer`, three.js 0.188, one shared material with `onBeforeCompile`). For `WebGPURenderer` write the same formulas as TSL nodes.

## What gives wood away as fake

| You see | Do this |
|---|---|
| Brown noise, or the same stripes on every part | Year rings: contour lines of a slow field stretched along the grain |
| The grain runs across a board | Along the longest side of the part, unless told otherwise |
| Every plank is the same | Build planks one by one, each with a number of its own |
| All wood in the game is one brown | Choose a kind and a finish for each thing |
| Stripes like a zebra from across the room | Less contrast, and lines that fade when a pixel is wider than they are |
| Flat paint | Brush strokes, grain pushing through, worn patches with wood under them |

## Choose the wood by age and use

| Kind | Looks like | Use it for |
|---|---|---|
| Pine, raw | Pale and dark bands, knots, saw marks | Crates, pallets, rough boards |
| Pine, oiled | The same, smoother and warmer | Floors, benches, a hut |
| Grey | Silvery, long cracks, no shine | Anything years in the weather: platforms, fences, water tanks |
| Oak | Open pores, clear rings | Furniture, tables, train floors |
| Walnut | Dark flowing veins | Fine panels, gun stocks |
| Mahogany | Quiet red ribbons, little ring contrast | Bars, dining rooms, ships |
| Painted | Strokes, grain showing through, bare patches | Station walls, gates, doors |

Three finishes are enough, and mostly change roughness: raw about 0.86, oiled 0.6, varnished 0.3. The deeper the finish, the less the grain is felt as bumps. **Use at least two kinds in one room**; one kind everywhere looks like plastic film.

## The figure

`d` is the way of the grain in the space of the object, `u` and `v` are square to it, `seed` is the part's own number, `p` the point in metres.

```glsl
float L = dot(p, d) + seed * 3.7;
vec2 q = vec2(dot(p, u), dot(p, v)) + seed * vec2(1.7, 2.9);
float end = smoothstep(0.75, 0.95, abs(dot(n, d)));          // 1 on the sawn end of a board
float wide = 5.0, rings = 30.0;                              // walnut 3.4 and 52, oak 5 and 38
vec3 slow = vec3(q * wide, L * mix(0.5, wide, end));         // ten times slower along the grain
float field = noise(slow) * 0.72 + noise(slow * vec3(2.3, 2.3, 2.7) + 5.0) * 0.28;
float ring = fract(field * rings);
float late = smoothstep(0.3, 0.9, ring) * (1.0 - smoothstep(0.92, 1.0, ring)); // slowly darker, then a sharp edge
float px = length(fwidth(viewPosition));                     // metres in one pixel
late = mix(0.36, late, 1.0 - smoothstep(0.22, 0.6, px * rings * wide * 0.62)); // fades into its own average
```

- **This gives the long arches of real boards by itself**, because a flat board cuts the rings at a low angle.
- **Dark rings are redder, not blacker**: base colour times about `(0.50, 0.38, 0.28)`; the pale wood between times `(1.34, 1.26, 1.14)`. Bright base colours turn orange: start darker than you think.
- **Add two more sizes:** broad bands seen across a room (noise at 9 to 34 a metre), and fibres seen in the hand (330 a metre across, 5 along).
- **Knots** push the field up around a point, so the rings flow round them. One in three cells of about 14 by 80 cm, on pine and grey only.
- **Pores** (oak, walnut, mahogany) are short dark dashes, only on the face, not on the sawn end.
- **Bump comes from the same numbers**: rings 0.3 mm, cracks 1.6 mm. Varnish fills it.
- **Worn paint** sits where noise and the edge of the part add up. Give the hole a sharp rim and a small step down. A little is enough: too much looks like camouflage.
- Rain beads on varnish and metal, but soaks into raw wood. Turn drops down there.

## Tell every part how it is cut

One material for all wood keeps the draw calls low, so the differences travel with the points: kind, finish, own number and the way of the grain.

- **They fit into one float** as a whole number below 2^22, which a float keeps exactly: kind + 8 × finish + 32 × number + two steps for the direction (octahedral, 6 bits each). Unpack it in the **vertex** shader; it is the same over the whole part.
- **Take the number from the place** of the part, so it is the same at every load.
- **Turn the grain with the shape.** `applyMatrix4` turns points and normals but not your packed direction. Write one function that does both, and test it.
- **Test:** pack and unpack give the same direction to within a few degrees; two planks side by side have different numbers; a turned plank has turned grain.

## Woven cloth

- **Yarns** are cells of about 1.8 mm (560 a metre); wool about 3 mm. In each cell one yarn lies on top: `mod(id.x + id.y, 2.0)` for linen, a step of four for a twill. Round it with a small bump.
- **The pattern is woven, not printed**: herringbone, small diamonds or stripes, a shade lighter than the cloth in the **same** colour. It is seen from two metres, the yarns only from half a metre.
- **Roughness about 0.94**, a soft pale edge where the cloth turns away, and slow uneven shading 2 to 5 cm wide from people sitting on it.
- **Carpets** may be a texture: draw the pattern, then shift each point by a pixel or two and vary its brightness, so edges look tufted. About 1024 pixels for a runner seen from standing height.
- **Leather, linen, wool and paper are different surfaces.** A head cloth, a newspaper and a seat with the same weave look wrong together.

## Cost

- Measured on a laptop: 0 to 0.2 ms a frame in a train full of wood and cloth, 0.5 ms where wood fills the whole picture.
- On phones leave out knots and pores; the rings alone still read as wood.
- Work out the fine parts only while the camera is near.

## Before you call it done

- [ ] Look from 0.3 m, 2 m and across the room. All three look like wood, and nothing flickers while walking.
- [ ] The grain runs along every plank, leg, handle and frame, also on parts that were turned.
- [ ] No two neighbouring boards are alike.
- [ ] Shots and steps on the new surfaces still sound like wood and cloth.
- [ ] Off and on were compared from the same camera, and measured in the same run.

# Hits, marks and sound

What the world does in the half second after the player acts. Players call a game "flat" as often because nothing answers them as because of its picture. The code here was run in Chrome with three.js 0.188.

| Looking for | Section |
|---|---|
| What a shot, a blow or a crash should cause | Every hit answers |
| Marks that stay on somebody who moves | Marks on bodies |
| Machines and vehicles that look damaged | Damage you can read |
| Bodies that are thrown | Falling bodies |
| Sounds that differ by material, by state, by distance | Sound |
| Whether a sound is too loud, without hearing it | Measure a sound |

## Every hit answers

- **One name for each surface, read by everything.** Mark, sparks, splinters and sound all follow from it. Keep the name in the model (a material, a vertex attribute), not in a second list of boxes that has to agree with it.
- **Four parts, none of them long:** a flash or sparks at once, a mark that stays, a movement of what was hit, and a sound of its material.
- **Something always happens.** A shot that passes through a car, a bird or an airship as if it were painted there tells the player that the world is scenery. If it must not be destroyed, let it spark, rock and settle.
- **Rock things on a spring with limits**, and use the exact formula of the damped spring or fixed steps, so that it is the same at every frame rate. Divide the push by the mass: a bus hardly moves, a small drone is thrown about. The limits keep things that fly in lanes out of the walls.
- **A hit on scenery is not a hit.** Leave it out of the hit marker, the score and the accuracy.
- **Decide what hides behind an effect.** Marks never cover eyes, visors, lamps or weak points that the player aims for.

## Marks on bodies

`DecalGeometry` and flat cards suit walls. On a skinned body they slide off as soon as it moves. Keep the mark in the **pose at rest** instead, and it stays on its plate or sleeve in every pose, also in a fall.

```js
// marks.js – where a hit in the world lies on the body at rest.
import { Matrix4 } from 'three';
const M = new Matrix4(), B = new Matrix4();

/** `bone` is the index of the bone that was hit, `point` the hit in the world. Gives a place in the space of the geometry. */
export function atRest(mesh, bone, point, out = point.clone()) {
  const { bones, boneInverses } = mesh.skeleton;
  M.multiplyMatrices(bones[bone].matrixWorld, boneInverses[bone]).invert();
  return out.copy(point).applyMatrix4(M).applyMatrix4(B.copy(mesh.bindMatrix).invert());
}
```

- **In the shader** hand on the `position` attribute as it is before skinning, and compare it with the marks: `length(vRest - mark.xyz) / mark.w`. The same distance gives the hole, the bare metal round it, the soot and the glow. A little noise on the distance makes the edge ragged.
- **Six to eight marks on each body** are enough. The oldest makes room for the newest, and a shot into an old mark only widens it, up to a limit.
- **The heat fades in a second or two, the mark does not.**
- **By material:** a hole with bare metal and soot in plate, a dark burn in cloth, a star of cracks in glass.
- **Everybody shares one material** and still has marks of their own: a few unused bones at the end of the skeleton carry the numbers to the graphics card. Override `skeleton.update()`, call the original, then write the marks into the last matrices of `boneMatrices`. In the shader read `boneTexture` with `texelFetch`. A uniform array needs a material for each body.
- **Take slopes before the `if`.** `dFdx`, `dFdy` and `fwidth` are not defined inside a branch that only some pixels take, and give specks along the edge of the mark.
- Cost, measured on one Mac: nine marked bodies filling the screen added 0.6 to 0.8 ms to a frame, and 0.4 ms before the first shot, because the shader is the same for all.

## Damage you can read

- **One step is enough: whole, hurt, down.** Below about two thirds of its health a machine shows it from any side: soot on one shoulder, one lamp dead, one rotor dragging, thin smoke, now and then a spark. More steps cost work and nobody can tell them apart.
- **Hurt is not down.** Whatever says "this one is alive" (the glowing eye, the visor) stays lit until the end, and goes out then.
- **Movement tells more than colour:** a shudder or a limp is seen from further away than soot.
- **Let smoke come from heat that cools**, not from a timer for each shot. Then quick fire smokes and a single shot does not.

## Falling bodies

- **Points and rods in fixed steps**, also in slow motion. Very small steps make each correction too strong, and arms fly up.
- **Take the bounds along.** A `SkinnedMesh` works out its `boundingSphere` once, in the pose and place it has then. A body thrown 6 m from its root is culled by the place where it stood, so it vanishes while you stand beside it. `computeBoundingSphere()` skins every vertex on the CPU: too slow for each frame. Move the ball by the bones:

```js
// bounds.js – call after the bones have moved, while a body falls or flies.
import { Sphere, Vector3 } from 'three';
const P = new Vector3();

/** `hips` and `ends` are bones: the middle of the body, then head, hands and feet. `flesh` is how far the body reaches beyond a joint. */
export function takeBounds(mesh, hips, ends, flesh = 0.5) {
  mesh.updateWorldMatrix(true, true); // the bones too, if they hang below the mesh. If not, update their root first
  const ball = (mesh.boundingSphere ??= new Sphere());
  mesh.worldToLocal(ball.center.setFromMatrixPosition(hips.matrixWorld)); ball.radius = 0;
  for (const b of ends) ball.radius = Math.max(ball.radius, mesh.worldToLocal(P.setFromMatrixPosition(b.matrixWorld)).distanceTo(ball.center));
  ball.radius += flesh;
}
```

- What a body holds (a gun, a shield) needs the same, or a larger `flesh`.
- **Check:** throw somebody, walk to where they lie, and turn until the place where they stood is behind you.

## Sound

- **Each material has a voice:** plate clacks, cloth thuds, glass splinters, metal rings on a level note. Two short layers are enough: a knock of filtered noise and one or two notes.
- **Keep the materials within 5 dB of each other**, so that no surface sounds like a stronger weapon.
- **The sound with a meaning stays on top.** If a head hit has its own ping, nothing else rings on that note, and the material lies quietly under it.
- **Let the ear read the numbers on the screen.** The last quarter of a magazine gets a short ring over each shot, a little higher every round, and the last one an open bolt. Leave the shot itself as it is, and end the ring before the next shot. Fights are loud: a ring that adds less than 1 dB to the shot was too quiet, 4 dB more was right.
- **Never put a warning behind a wall.** What the player must react to is not muffled or delayed.
- **Vary what repeats** by a few percent in pitch and loudness.
- **At most a few of a kind at once.** For engines, voices and fires, choose the 3 loudest several times a second. Whoever is heard already stays until another is 1.3 times as loud, or two of them flicker in and out. Halve them all while somebody fights.
- **`PannerNode` has no Doppler.** Set the pitch yourself: `343 / (343 + away)`, with `away` in metres a second. At the speed of a car it is hard to notice, so use twice the real speed.
- **Loops fade out by themselves** when nobody calls them for a moment. Otherwise one hangs on after a restart or a pause.

## Measure a sound

Sound can be judged by numbers without a loudspeaker. That does not say whether it is good, but it finds what is too loud, clipped or missing.

```js
// loud.js – how loud a sound is, without playing it.
/** `make(ctx, out)` starts the sound at time 0. Gives the loudest tenth of a second in dB, and the highest peak: above 1 the speakers cut it off. */
export async function loud(make, secs = 1, rate = 48000) {
  const ctx = new OfflineAudioContext(1, Math.ceil(secs * rate), rate);
  make(ctx, ctx.destination);
  const x = (await ctx.startRendering()).getChannelData(0), n = Math.min(x.length, Math.round(rate / 10));
  let sum = 0, most = 0, peak = 0;
  for (let i = 0; i < x.length; i++) {
    sum += x[i] * x[i]; if (i >= n) sum -= x[i - n] * x[i - n];
    most = Math.max(most, sum); peak = Math.max(peak, Math.abs(x[i]));
  }
  return { db: 10 * Math.log10(Math.max(1e-12, most / n)), peak };
}
```

- **Compare the new sound with the one it replaces**, in the same run. A few dB is much: 3 is clearly louder, 10 about twice as loud.
- **Turn off random variation** while you measure (`Math.random = () => 0.5`), and put it back afterwards.
- **Then ask a person.** Name two or three places to listen to ("empty a full magazine in a fight") and ask one question: too loud, too quiet, or too often?

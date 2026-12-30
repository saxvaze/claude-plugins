# Order of a frame, two pipelines, exact formulas

All code here was run in Chrome with three.js 0.188: the TSL pipeline on both its WebGPU and WebGL 2 backends.

The order is not a matter of taste. Bloom needs light values above 1, and a LUT needs finished colours from 0 to 1.

`shadows → depth, normals, velocity → scene with AO → light shafts → motion blur → bloom → tone mapping and sRGB → LUT → edge smoothing → interface (HTML)`

For smooth edges use `traa()` before bloom in TSL (turn MSAA off), or `smaa()` / `SMAAPass` at the end.

## WebGPURenderer (TSL)

```js
// pipeline.js – for WebGPURenderer. Every effect has a switch from 0 to 1.
import * as THREE from 'three/webgpu';
import { pass, mrt, normalView, velocity, screenUV, builtinAOContext, convertToTexture, renderOutput, texture3D, uniform, mix, float, vec2 } from 'three/tsl';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { godrays } from 'three/addons/tsl/display/GodraysNode.js';
import { bilateralBlur } from 'three/addons/tsl/display/BilateralBlurNode.js';
import { depthAwareBlend } from 'three/addons/tsl/display/depthAwareBlend.js';
import { motionBlur } from 'three/addons/tsl/display/MotionBlur.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { lut3D } from 'three/addons/tsl/display/Lut3DNode.js';

/** `sun` must cast shadows. `lut` is a Data3DTexture with `lutSize` steps a side. */
export function makePipeline(renderer, scene, camera, sun, lut, lutSize) {
  const on = { ao: uniform(1), shafts: uniform(1), blur: uniform(1), bloom: uniform(1), grade: uniform(1) };
  const shutter = uniform(0.4);
  const pipeline = new THREE.RenderPipeline(renderer);
  pipeline.outputColorTransform = false; // renderOutput() below does it, before the LUT

  const before = pass(scene, camera);
  before.transparent = false;
  before.setMRT(mrt({ output: normalView, velocity }));
  const depth = before.getTextureNode('depth');

  const dark = ao(depth, before.getTextureNode(), camera);
  dark.resolutionScale = 0.5;
  const world = pass(scene, camera);
  world.contextNode = builtinAOContext(mix(float(1), dark.getTextureNode().sample(screenUV).r, on.ao));
  const picture = world.getTextureNode();

  const rays = godrays(depth, camera, sun);
  rays.density.value = 0.25;
  rays.maxDensity.value = 0.35;
  const soft = bilateralBlur(rays.getTextureNode()).getTextureNode();
  let c = mix(picture, depthAwareBlend(picture, soft, depth, camera, { blendColor: sun.color }), on.shafts);

  const moved = before.getTextureNode('velocity').xy.mul(vec2(0.5, -0.5)); // from -1..1 to picture coordinates
  c = motionBlur(convertToTexture(c), moved.mul(shutter).mul(on.blur), 8);
  c = c.add(bloom(c, 0.25, 0.4, 1.6).mul(on.bloom));
  pipeline.outputNode = lut3D(renderOutput(c), texture3D(lut), lutSize, on.grade);
  return { pipeline, on, shutter }; // call pipeline.render() instead of renderer.render()
}
```

A switch at 0 hides an effect but still pays for it. For a lower quality level, build the pipeline without that effect.

## WebGLRenderer

Copy this and add to it. It has what is usually forgotten: no multisampling, one depth for all effects, bloom only above white and equally wide on a phone, broken pixels stopped, shaders built for the right target, and a count of the whole frame.

```js
// view.js – for WebGLRenderer. Every effect has a switch; the frame has one depth texture and no multisampling.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js';

/** Draws the world into its own target, so effects can read `target.depthTexture` without drawing the scene again. */
class WorldPass extends Pass {
  constructor(scene, camera) {
    super(); this.scene = scene; this.camera = camera;
    this.target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType) });
    // Hands the picture on. One broken (NaN) pixel would become a black square in the bloom, so it stops here.
    this.quad = new FullScreenQuad(new THREE.ShaderMaterial({
      uniforms: { t: { value: this.target.texture } }, depthTest: false, depthWrite: false,
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: 'uniform sampler2D t; varying vec2 vUv; void main() { vec3 c = texture2D(t, vUv).rgb; if (any(isnan(c)) || any(isinf(c))) c = vec3(0.0); gl_FragColor = vec4(min(c, 100.0), 1.0); }',
    }));
  }
  setSize(w, h) { this.target.setSize(w, h); }
  render(renderer, writeBuffer) {
    renderer.setRenderTarget(this.target); renderer.clear(); renderer.render(this.scene, this.camera);
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer); this.quad.render(renderer);
  }
  dispose() { this.target.depthTexture.dispose(); this.target.dispose(); this.quad.material.dispose(); this.quad.dispose(); }
}

/** `most`: the highest pixel ratio. `pixels`: the most pixels in the picture, which is what counts on a phone. */
export function makeView(scene, camera, { host = document.body, most = 1.75, pixels = 3.7e6 } = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
  renderer.toneMapping = THREE.ACESFilmicToneMapping; // OutputPass applies it, once, after the bloom
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.info.autoReset = false; // counts the whole frame, not only its last pass
  host.append(renderer.domElement);

  const world = new WorldPass(scene, camera);
  const bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.3, 0.3, 1); // strength, radius, threshold: only what is brighter than white
  // The blurs are a fixed number of pixels wide. Worked out at one height, the glow is as wide on every screen.
  const sizeBloom = bloom.setSize.bind(bloom); bloom.setSize = (w, h) => sizeBloom((720 * w) / h, 720);
  const smooth = new SMAAPass(); // after tone mapping, or it misses edges in the dark
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, depthBuffer: false }));
  for (const p of [world, bloom, new OutputPass(), smooth]) composer.addPass(p); // your own AO goes after `world`, a LUT after OutputPass

  const switches = { bloom, smooth };
  let wide = 0, high = 0;
  const fit = () => {
    const w = host.clientWidth || innerWidth, h = host === document.body ? innerHeight : host.clientHeight;
    if (w === wide && h === high) return; wide = w; high = h;
    const ratio = Math.min(devicePixelRatio, most, Math.sqrt(pixels / (w * h)));
    renderer.setPixelRatio(ratio); renderer.setSize(w, h); composer.setPixelRatio(ratio); composer.setSize(w, h);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  };

  return {
    renderer, composer, target: world.target, depth: world.target.depthTexture,
    /** set('bloom', false): a switched-off pass costs nothing. */
    set(name, on) { switches[name].enabled = on; },
    /** Behind the loading screen, with one of everything in view, also of what appears later. */
    async warm() {
      fit(); renderer.setRenderTarget(world.target); // the target is part of a shader: compiled for the screen, all would be built again
      await renderer.compileAsync(scene, camera); renderer.setRenderTarget(null); composer.render();
    },
    /** Looks at the size every frame: phones send `resize` before the new size is known. */
    render(dt) { fit(); renderer.info.reset(); composer.render(dt); },
    /** Draw calls and triangles of the whole last frame. `shaders` must not grow during play, `shapes` and `textures` not when a level is loaded again. */
    cost: () => ({ calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, shaders: renderer.info.programs.length, shapes: renderer.info.memory.geometries, textures: renderer.info.memory.textures }),
  };
}
```

- A sign glows when its **luminance** is above 1 (`0.21 r + 0.72 g + 0.07 b`, linear), not when one channel is. So the factor depends on the colour: about 2 for warm white, 5 for magenta, 15 for pure blue. `new THREE.Color(0xff2bd6).multiplyScalar(5)`, or the same as `emissiveIntensity`.
- three.js 0.188 has no AO, god rays or motion blur for `WebGLRenderer`. Write a pass that reads `view.depth`, put it after `world`, and add it to `switches`.
- **An effect drawn inside the world cannot read `view.depth`**: that texture is still being written. Copy it first, as `soft.js` does.
- When an effect reads depth at a lower resolution, round to the middle of a real depth pixel first: `uv = (floor(uv * fullSize) + 0.5) / fullSize`. Otherwise a dark band lies across flat floors.

### Smoke that fades where it meets something

Without this a cloud of smoke ends in a straight line across a leg, a car or the ground. TSL has `softParticles`; for `WebGLRenderer` use this with `view.js`.

```js
// soft.js – soft smoke for WebGLRenderer. Copies the depth just before the smoke, and only in frames that have any.
import * as THREE from 'three';

/** Spread these into the uniforms of the smoke, `{ ...SOFT, map: … }`, and put SOFTLY at the top of its fragment shader. */
export const SOFT = { tScene: { value: null }, uNear: { value: 0.1 }, uFar: { value: 1000 }, uSoft: { value: 0 } };
export const SOFTLY = `
  uniform highp sampler2D tScene; uniform float uNear, uFar, uSoft;
  float ahead(float z) { return uNear * uFar / (uFar - z * (uFar - uNear)); }
  // 0 where the smoke touches something, 1 from so many metres in front of it
  float softly(float metres) { return uSoft < 0.5 ? 1.0 : smoothstep(0.0, metres, ahead(texelFetch(tScene, ivec2(gl_FragCoord.xy), 0).r) - ahead(gl_FragCoord.z)); }`;

/** `smoke.onBeforeRender = depthForSmoke(view.target)`, on the first see-through mesh that needs it. */
export function depthForSmoke(target) {
  let copy = null;
  return (renderer, scene, camera) => {
    if (renderer.getRenderTarget() !== target) { SOFT.uSoft.value = 0; return; } // a mirror or a small picture has another size
    const { width, height } = target;
    if (!copy) copy = new THREE.WebGLRenderTarget(width, height, { format: THREE.RedFormat, type: THREE.UnsignedByteType, depthTexture: new THREE.DepthTexture(width, height, THREE.UnsignedIntType) });
    else if (copy.width !== width || copy.height !== height) copy.setSize(width, height);
    renderer.initRenderTarget(copy); renderer.copyTextureToTexture(target.depthTexture, copy.depthTexture); renderer.setRenderTarget(target);
    SOFT.tScene.value = copy.depthTexture; SOFT.uNear.value = camera.near; SOFT.uFar.value = camera.far; SOFT.uSoft.value = 1;
  };
}
```

- In the fragment shader: `alpha *= softly(0.4);`. About 0.4 m suits a puff, 1 to 2 m a bank of fog.
- The smoke is `transparent` with `depthWrite: false`, and all of it is one draw call. Hide the mesh (`visible = false`) while no puff is alive, or the copy is paid for in every frame.
- Both depth textures need the same type, here `UnsignedIntType`.
- **Leave it out on phones.** They draw the picture in tiles, and stopping half way to copy is expensive there. On one Mac at 1728 x 1080 it cost 0.2 ms.

## Formulas that must be exact

These three are often written almost right. Copy them.

```js
// waves.js – one table for the picture (26), the foam (28) and what floats (27).
import { uniform, vec3, float, sin, cos, normalize, cross } from 'three/tsl';

const SEA = [ // direction, metres from crest to crest, height above the middle, steepness; all steepness together under 1
  { dir: [1, 0.2], length: 18, height: 0.5, steep: 0.18 },
  { dir: [0.7, 0.7], length: 9, height: 0.22, steep: 0.17 },
  { dir: [0.2, 1], length: 4.5, height: 0.09, steep: 0.13 },
].map((w) => {
  const l = Math.hypot(...w.dir), k = (2 * Math.PI) / w.length;
  return { dx: w.dir[0] / l, dz: w.dir[1] / l, k, high: w.height, side: w.steep / k, steep: w.steep, speed: Math.sqrt(9.81 * k) };
});

/** Where the point that rests at x, z is after t seconds. */
export function waveAt(x, z, t) {
  let px = x, py = 0, pz = z;
  for (const w of SEA) {
    const f = w.k * (w.dx * x + w.dz * z) - w.speed * t;
    px += w.side * w.dx * Math.cos(f); py += w.high * Math.sin(f); pz += w.side * w.dz * Math.cos(f);
  }
  return [px, py, pz];
}

/** Height of the water at a place in the world. Waves also move sideways, so look for the point that ended up here. */
export function heightAt(x, z, t) {
  let gx = x, gz = z;
  for (let i = 0; i < 4; i++) { const p = waveAt(gx, gz, t); gx += x - p[0]; gz += z - p[2]; }
  return waveAt(gx, gz, t)[1];
}

export const seaTime = uniform(0), seaTimeBefore = uniform(0); // the same t as above, in this frame and in the last one

/** The same waves on the GPU. `squeeze` is the Jacobian: 1 is calm, below 0.7 the surface folds and foams. */
export function waveNodes(p, time = seaTime) {
  let at = p, xx = float(1), zz = float(1), xz = float(0), sx = float(0), sz = float(0);
  for (const w of SEA) {
    const f = p.x.mul(w.dx).add(p.z.mul(w.dz)).mul(w.k).sub(time.mul(w.speed)), c = cos(f), s = sin(f);
    at = at.add(vec3(c.mul(w.side * w.dx), s.mul(w.high), c.mul(w.side * w.dz)));
    xx = xx.sub(s.mul(w.steep * w.dx * w.dx)); zz = zz.sub(s.mul(w.steep * w.dz * w.dz)); xz = xz.sub(s.mul(w.steep * w.dx * w.dz));
    sx = sx.add(c.mul(w.k * w.high * w.dx)); sz = sz.add(c.mul(w.k * w.high * w.dz));
  }
  return { position: at, normal: normalize(cross(vec3(xz, sz, zz), vec3(xx, sx, xz))), squeeze: xx.mul(zz).sub(xz.mul(xz)) };
}
```

Use on a flat grid whose vertices lie in x and z, with a node material:

```js
// sea.js
import { Fn, positionLocal, positionPrevious, varying, transformNormalToView, smoothstep, mix, color, float } from 'three/tsl';
import { seaTimeBefore, waveNodes } from './waves.js';

export function dressSea(material) {
  const w = waveNodes(positionLocal), squeeze = varying(w.squeeze), normal = varying(w.normal);
  const foam = smoothstep(0.62, 0.8, squeeze).oneMinus(); // multiply by a foam texture
  material.positionNode = Fn(() => {
    positionPrevious.assign(waveNodes(positionPrevious, seaTimeBefore).position); // for motion blur and TRAA
    return w.position;
  })();
  material.normalNode = transformNormalToView(normal).normalize();
  material.colorNode = mix(color(0x0b3a4a), color(0xf2f6f8), foam);
  material.roughnessNode = mix(float(0.12), float(0.8), foam);
}
```

```js
// limb.js – where the elbow or knee goes (14). `pole` is a point the joint should bend towards.
import { MathUtils, Vector3 } from 'three';

export function middleJoint(root, target, upper, lower, pole) {
  const way = new Vector3().subVectors(target, root);
  const far = MathUtils.clamp(way.length(), Math.abs(upper - lower) + 1e-4, upper + lower - 1e-4);
  way.normalize();
  const along = (upper * upper - lower * lower + far * far) / (2 * far);
  const out = Math.sqrt(Math.max(0, upper * upper - along * along));
  const side = new Vector3().subVectors(pole, root);
  side.addScaledVector(way, -side.dot(way)).normalize();
  return new Vector3().copy(root).addScaledVector(way, along).addScaledVector(side, out);
}
```

If the target is out of reach, the hand stops at the end of the arm: place it at `root + way * far`, not at the target. Reuse the vectors if you call this for many limbs a frame.

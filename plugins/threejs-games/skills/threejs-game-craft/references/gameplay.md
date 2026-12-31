# Movement, collision, enemies, comfort and tests

How a game must behave so that the picture is worth looking at. Written for first-person games on foot; most of it holds for any.

## The same game at every frame rate

A jump must be as high at 30 frames a second as at 240. Two ways work. Do not mix them for one object.

- **Fixed steps** (for example 1/120 s) with the leftover time kept, and the camera drawn between the last two steps. Best for physics with many bodies, cloth and falling bodies.
- **Exact formulas** for the time that passed. Best for one player: nothing lags behind.

```js
// Speed v moves towards `to`; higher k is quicker. x and y come out the same for any dt.
const e = -Math.expm1(-k * dt);
x += to * dt + ((v - to) * e) / k;
v += (to - v) * e;
y += up * dt - (gravity * dt * dt) / 2;
up -= gravity * dt;
```

- **Never `x += v * dt` after damping `v`.** It looks right and differs by a few percent, which is enough to miss a jump.
- **Limit the time of one frame** to about 0.05 s, or a hidden tab sends the player through a wall.
- **Automatic fire keeps the remainder:** `wait += gap` when a shot falls due, not `wait = gap`. Otherwise the gun fires slower on slow screens. Drop the remainder when the trigger was not held.
- **Test it.** Run the player at 30, 60, 144 and uneven frame times, and compare jump height, stopping distance and shots a second. Allow 1 percent.

## Collision

- **The solid shape matches what is drawn.** Change both together. Players notice shots that stop in the air.
- **Move in steps shorter than half the body's radius**, so that a fast body cannot pass a thin wall.
- **Refuse a correction larger than the body.** Being pushed out of one box must never carry somebody through the next one. Stay in place instead.
- **What the player stands on is never a wall**, even when something hangs low above it. Otherwise whoever stands up there sinks through the floor.
- **Standing up needs room.** Stay crouched until there is some.
- **A step of 0.45 m or less is walked up.** So a parapet the player must not step over is at least 0.5 m high.
- **Invisible walls at the edge of a map** stop bodies, not bullets, or bullet marks hang in the air.
- **Falling out of the world always ends somewhere:** back on the last safe ground, with some damage.

## Enemies

- **Rebuild the walkable grid after a door opens or cover breaks.**
- **Leave at least 1 m between solid things** where people should pass.
- **Somebody is stuck when they do not get further, not when they want to go slowly.** Compare places over half a second, then look for a new way.
- **Every attack shows itself first**, for 0.4 s or more, and its sound is not muffled by walls.
- **Shooter and target must be easy to tell apart.** Give enemy shots a colour of their own that nothing else uses.
- **Keep one glowing part on every enemy** in a dark game, and switch it off when they die.
- **The player and the enemies see equally far** in fog and storms. If the picture hides an enemy, the enemy must lose the player too.

## Snipers and long views

- **Zoom is a smaller `fov`**: `2 * atan(tan(fov / 2) / zoom)`. Divide the mouse speed by the same zoom, or nobody can aim.
- **Through a scope everything is near.** Levels of detail, hidden dressing and fog that go by distance must divide it by the zoom, or the player shoots at the coarse model.
- **Give an enemy that shoots from far away a long warning**: a visible line and a tone for about 1.7 s, damage that takes three hits to kill, and never two aiming at once. Then cover near the player decides, not luck.
- **Guards who cannot reach the player do not shoot back.** They run for cover and look out again. That makes them targets worth waiting for.
- **Put targets in the world when the player reaches the place meant for them.** Otherwise everything is shot from the first good view.
- **Test the lines of sight in numbers**: from every hide to every target no tree, hill or rock may stand in the way, and whoever crouches in the hide is out of sight.
- **A task that needs one gun can never run out of its rounds.** Put a box within reach when the gun is nearly empty.
- **A line about what just happened replaces the lines still waiting.** Otherwise the radio warns about somebody who is already down.

## Input that waits

- **A wait must not start again with each press.** An empty gun that reloads by itself after a short pause never reloads for a player who keeps clicking, if each click sets the pause again. Start it once, when the gun runs empty.
- **Test the impatient player:** press each button 2 to 8 times a second through every wait, reload and door.

## Feel and comfort

- **Shake, bob, roll and recoil go through one setting from 0 to 1.** At 0 the camera does not move by itself at all.
- **The gun may jump on screen, the aim springs back.** An aimed burst stays on the target without the player correcting it.
- **An effect must not hide the target.** Make the muzzle flash smaller while aiming, and dimmer on guns that fire quickly.
- **Think of trackpads.** Holding two fingers to aim leaves no finger to click. Offer a setting that fires with the space bar, and keep another key for jumping.
- **No game keys on Ctrl, Cmd or Alt.** Ctrl+W closes the tab, and the page cannot prevent it. Crouch on C.
- **Read `event.code`, not `event.key`**, so that W A S D works on every keyboard. Forget all held keys when the window loses focus.
- **Sound is half of the weight.** Vary each repeated sound a little, let walls dull it, delay what is far away, and give each place its own echo. More in [hits-and-sound.md](hits-and-sound.md).

## Saving

- Every objective is a checkpoint and saves by itself.
- Write a version number into the save, convert old ones, and ignore one that cannot be read. Never crash on it.
- Restarting at a checkpoint must build the world by itself: doors open and bridges down, as if the earlier steps had been played.
- `localhost` and the live site keep separate saves. Test on another address (`http://[::1]:<port>`) to leave your own progress alone.

## Tests

- **Rules without graphics get ordinary tests:** saving, collision, pathfinding, timing, mission steps.
- **A bot that plays through the real inputs** answers two questions: can this level be finished, and how often does one die? Results vary a lot, so judge by at least 10 runs, and compare with the old version in the same minutes.
- **Play whole levels with the bot, not only from checkpoints.** One got stuck in every full run and never when started at a checkpoint.
- **A bot that stops is a finding, not bad luck.** Look at where it stands and what it is trying to do before you run it again. It presses buttons as players do and you do not.
- **A tab in the background draws almost no frames** and slows its timers. Step the game by hand in tests, or keep the tab in view.
- **Let the player run, jump and crouch at random** for some thousand simulated minutes after changing movement or collision, and check that nobody leaves the map.
- **Freeze time for pictures.** A development-only function that puts the camera anywhere and stops an effect half-way makes every check quick and repeatable. Keep it out of the production build.
- **A bot has no eyes and cannot feel the mouse.** Look at every changed place, and ask a person about feel and sound.

// Run: node tools/touch_cues_check.mjs
import assert from 'node:assert/strict';
import { readTouchCues } from '../src/ui/touchCues.ts';

const base = {
  mode: 'ground',
  webActive: false,
  airJumpReady: true,
  zipTarget: null,
  zipPointLaunchReady: false,
  playerVelocity: { x: 0, y: 0, z: 0 },
};
const read = (patch) => readTouchCues({ ...base, ...patch }, {});

assert.deepEqual(read({}), { airborne: false, swing: 'idle', zipReady: false, jump: 'idle' });
assert.equal(read({ mode: 'air' }).swing, 'ready');
const upswing = { mode: 'swing', webActive: true, webTension: 0.6, playerVelocity: { x: 0, y: 10, z: -22 } };
assert.equal(read(upswing).swing, 'release');
assert.equal(read({ ...upswing, playerVelocity: { x: 0, y: -10, z: -22 } }).swing, 'attached');
assert.equal(read({ ...upswing, webTension: 0 }).swing, 'attached'); // slack line
assert.equal(read({ mode: 'zip', webActive: true }).swing, 'idle');
assert.equal(read({ zipTarget: { x: 0, y: 0, z: 0 } }).zipReady, true);
assert.equal(read({ mode: 'air', airJumpReady: false }).jump, 'spent');
assert.equal(read({ mode: 'air', zipPointLaunchReady: true }).jump, 'launch');
console.log('touch cues ok');

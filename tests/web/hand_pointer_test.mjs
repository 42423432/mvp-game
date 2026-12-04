import test from 'node:test';
import assert from 'node:assert/strict';
import { HandPointer, measureHand, buildCalibration } from '../../frontend/webview/hand_pointer.js';

function hand(closed = false, x = .4) {
  const points = Array.from({ length: 21 }, () => [x, .5, 0]);
  Object.assign(points, { 0: [x, .65, 0], 5: [x-.08, .45, 0], 9: [x, .42, 0],
    13: [x+.04, .45, 0], 17: [x+.08, .48, 0], 8: [x-.05, .25, 0], 4: [closed ? x-.04 : x+.12, .25, 0] });
  for (const [pip, tip, dx] of [[10, 12, 0], [14, 16, .04], [18, 20, .08]]) {
    points[pip] = [x+dx, .35, 0];
    points[tip] = [x+dx, .20, 0];
  }
  return points;
}

function ready() {
  const pointer = new HandPointer({ debounce_ms: 60, smoothing_ms: 0 });
  pointer.step([hand()], 0);
  pointer.step([hand()], 60);
  return pointer;
}

test('pinch emits exactly one down and one up across debounce boundaries', () => {
  const pointer = ready();
  const packets = [[true,80], [true,140], [true,200], [false,220], [false,280]]
    .map(([closed, time]) => pointer.step([hand(closed)], time));
  assert.deepEqual(packets.map(packet => packet.phase), ['move','down','move','move','up']);
  assert.ok(packets.every(packet => packet.type === 'pointer' && packet.stream_id === pointer.stream_id));
  assert.deepEqual(packets.map(packet => packet.seq), [3,4,5,6,7]);
});

test('a held pinch never repeats, and closed entry never clicks', () => {
  const pointer = ready();
  const phases = Array.from({length:56}, (_, i) => pointer.step([hand(true)], 80+i*20).phase);
  assert.equal(phases.filter(phase => phase === 'down').length, 1);
  const entering = new HandPointer();
  assert.ok(Array.from({length:15}, (_, i) => entering.step([hand(true)], i*20)).every(packet => packet.phase !== 'down'));
});

test('tracking loss cancels a held press and requires reopening', () => {
  const pointer = ready();
  pointer.step([hand(true)], 80);
  assert.equal(pointer.step([hand(true)], 140).phase, 'down');
  assert.equal(pointer.step([], 160).phase, 'cancel');
  assert.equal(pointer.step([hand(true)], 180).phase, 'move');
  assert.equal(pointer.armed, false);
  pointer.step([hand()], 200);
  pointer.step([hand()], 260);
  assert.equal(pointer.armed, true);
});

test('closed fist and long frame gaps cancel without release edges', () => {
  const pointer = ready();
  const fist = hand(true);
  for (const tip of [12, 16, 20]) fist[tip][1] = .53;
  assert.equal(pointer.step([fist], 80).phase, 'cancel');
  assert.equal(pointer.last_reason, 'closed_fingers');
  assert.equal(pointer.step([hand()], 1000).phase, 'cancel');
  assert.equal(pointer.last_reason, 'gap');
});

test('other or uncertain handedness cannot complete the main hand press', () => {
  for (const identity of ['Right', null]) {
    const pointer = new HandPointer({debounce_ms:60});
    pointer.step([hand()], 0, ['Left']);
    pointer.step([hand()], 60, ['Left']);
    pointer.step([hand(true)], 80, ['Left']);
    assert.equal(pointer.step([hand(true)], 140, ['Left']).phase, 'down');
    assert.equal(pointer.step([hand()], 160, [identity]).phase, 'cancel');
    assert.equal(pointer.armed, false);
  }
});

test('primary hand association survives detector order changes', () => {
  const pointer = ready();
  const x = pointer.step([hand(false,.4), hand(false,.8)], 80).x;
  assert.equal(pointer.step([hand(false,.8), hand(false,.4)], 100).x, x);
  assert.equal(pointer.step([hand(false,.8)], 120).tracking, false);
});

test('image coordinates map as supplied; caller controls camera mirroring', () => {
  const raw = hand();
  const mirrored = raw.map(([x,y,z]) => [1-x,y,z]);
  const first = new HandPointer({smoothing_ms:0});
  const second = new HandPointer({smoothing_ms:0});
  const a = first.step([raw], 0), b = second.step([mirrored], 0);
  assert.ok(Math.abs(a.x+b.x-1) < 1e-12);
  assert.equal(a.y, b.y);
  assert.ok(Math.abs(measureHand(raw).ratio - measureHand(mirrored).ratio) < 1e-12);
  assert.equal(first.step([hand(true)], 20).x, a.x, 'Finger motion does not move the palm cursor');
});

test('invalid geometry, reverse timestamps and unsafe settings are rejected', () => {
  assert.equal(measureHand([]), null);
  const invalid = hand(); invalid[8][0] = NaN;
  assert.equal(measureHand(invalid), null);
  const pointer = ready();
  assert.throws(() => pointer.step([],10), RangeError);
  assert.throws(() => pointer.step([hand()],80,[]), RangeError);
  for (const options of [{close_ratio:.5,release_ratio:.4}, {active_rect:[.8,0,.2,1]}, {debounce_ms:NaN}])
    assert.throws(() => new HandPointer(options), RangeError);
});

test('calibration thresholds use robust separated samples and preserve the range', () => {
  const opened = Array.from({length:40}, (_,i) => .8+i*.002);
  const pinched = Array.from({length:40}, (_,i) => .08+i*.001);
  const calibration = buildCalibration(opened,pinched,{top_left:[.2,.25],bottom_right:[.8,.75]});
  assert.ok(calibration.pointer.close_ratio > calibration.summary.pinch.p90);
  assert.ok(calibration.pointer.release_ratio < calibration.summary.open.p10);
  assert.deepEqual(calibration.pointer.active_rect,[.2,.25,.8,.75]);
  const polluted = buildCalibration([...opened,NaN,-1,Infinity],pinched);
  assert.equal(polluted.summary.open.discarded_count,3);
  assert.throws(() => buildCalibration(opened.slice(0,19),pinched), RangeError);
  assert.throws(() => buildCalibration(opened,opened), RangeError);
  assert.throws(() => buildCalibration(opened,pinched,{top_left:[.2,.25],bottom_right:[.3,.35]}), RangeError);
});

function stableReady(options = {}) {
  const pointer = new HandPointer({debounce_ms:60, smoothing_ms:0, stabilize:true, ...options});
  pointer.step([hand()],0,['Left']);
  pointer.step([hand()],60,['Left']);
  return pointer;
}

test('stabilized pinch keeps its pre-pinch aim through small palm shifts and release', () => {
  const pointer = stableReady();
  const anchor = pointer.position.slice();
  const packets = [[true,.407,80],[true,.415,140],[true,.418,180],[false,.415,200],[false,.411,260]]
    .map(([closed,x,time]) => pointer.step([hand(closed,x)],time,['Left']));
  assert.deepEqual(packets.map(packet => packet.phase),['move','down','move','move','up']);
  assert.ok(packets.every(packet => packet.x === anchor[0] && packet.y === anchor[1]),
    'Closing fingers must not shift a captured click onto a nearby target');
  assert.equal(pointer.press_anchor,null,'A completed release clears the click lock');
});

test('stabilized hold rejects a motion spike but lets sustained movement drag to the actual target', () => {
  const pointer = stableReady();
  const anchor = pointer.position.slice();
  pointer.step([hand(true)],80,['Left']);
  assert.equal(pointer.step([hand(true)],140,['Left']).phase,'down');
  assert.equal(pointer.step([hand(true,.5)],180,['Left']).x,anchor[0]);
  assert.equal(pointer.step([hand(true)],220,['Left']).x,anchor[0]);
  assert.equal(pointer.dragging,false,'One motion spike must not start a drag');
  pointer.step([hand(true,.5)],260,['Left']);
  pointer.step([hand(true,.52)],300,['Left']);
  const dragged = pointer.step([hand(true,.55)],340,['Left']);
  assert.equal(pointer.dragging,true);
  assert.ok(dragged.x > anchor[0]+.1);
  pointer.step([hand(true,.65)],380,['Left']);
  pointer.step([hand(false,.65)],420,['Left']);
  const released = pointer.step([hand(false,.65)],480,['Left']);
  const expected = (measureHand(hand(false,.65)).center[0]-.15)/.7;
  assert.equal(released.phase,'up');
  assert.ok(Math.abs(released.x-expected)<1e-12,'Intentional dragging must reach the true mapped point without an offset');
  assert.ok(Math.abs(pointer.step([hand(false,.65)],520,['Left']).x-expected)<1e-12);
});

function draggingReady() {
  const pointer = new HandPointer({stabilize:true,smoothing_ms:0,debounce_ms:70});
  pointer.step([hand()],0,['Left']);
  pointer.step([hand()],80,['Left']);
  pointer.step([hand(true)],100,['Left']);
  assert.equal(pointer.step([hand(true)],180,['Left']).phase,'down');
  pointer.step([hand(true,.5)],220,['Left']);
  pointer.step([hand(true,.55)],300,['Left']);
  assert.equal(pointer.dragging,true);
  pointer.step([hand(true,.65)],340,['Left']);
  return pointer;
}

test('opening fingers freezes the drag drop point through release debounce despite palm drift', () => {
  for (const drift of [.008,.07]) {
    const pointer = draggingReady();
    const aimed = pointer.position.slice();
    const releasing = pointer.step([hand(false,.65+drift)],380,['Left']);
    assert.equal(releasing.phase,'move');
    assert.deepEqual([releasing.x,releasing.y],aimed);
    const released = pointer.step([hand(false,.65+drift+.01)],460,['Left']);
    assert.equal(released.phase,'up');
    assert.deepEqual([released.x,released.y],aimed,'The drop must use the final held aim, not finger-opening drift');
    assert.equal(pointer.release_anchor,null);
    const moving = pointer.step([hand(false,.65+drift+.01)],500,['Left']);
    const expected = (measureHand(hand(false,.65+drift+.01)).center[0]-.15)/.7;
    assert.ok(Math.abs(moving.x-expected)<1e-12,'Open motion resumes without a permanent drag offset');
  }
});

test('withdrawing a release resumes the drag and a later release captures its new target', () => {
  const pointer = draggingReady();
  const firstAim = pointer.position.slice();
  pointer.step([hand(false,.7)],380,['Left']);
  assert.deepEqual(pointer.release_anchor,firstAim);
  const resumed = pointer.step([hand(true,.69)],420,['Left']);
  assert.equal(resumed.phase,'move');
  assert.equal(resumed.pinched,true);
  assert.equal(pointer.release_anchor,null);
  assert.equal(pointer.dragging,true);
  assert.ok(resumed.x>firstAim[0]);
  pointer.step([hand(true,.7)],460,['Left']);
  const secondAim = pointer.position.slice();
  pointer.step([hand(false,.71)],500,['Left']);
  const released = pointer.step([hand(false,.76)],580,['Left']);
  assert.equal(released.phase,'up');
  assert.deepEqual([released.x,released.y],secondAim);
  assert.equal(pointer.press_anchor,null);
  assert.equal(pointer.release_anchor,null);
});

test('lost tracking clears a pending drag release without emitting up', () => {
  const pointer = draggingReady();
  pointer.step([hand(false,.66)],380,['Left']);
  assert.notEqual(pointer.release_anchor,null);
  assert.equal(pointer.step([],400,[]).phase,'cancel');
  assert.equal(pointer.release_anchor,null);
  assert.equal(pointer.press_anchor,null);
  assert.notEqual(pointer.step([hand()],440,['Left']).phase,'up');
});

test('adaptive smoothing suppresses tiny resting jitter and follows deliberate motion promptly', () => {
  const stable = new HandPointer({stabilize:true}), regular = new HandPointer();
  const motion = [];
  for (let frame=0;frame<12;frame++) {
    const pose = hand(false,.492+(frame%2 ? .0004 : -.0004)).map(([x,y,z]) => [x,y+.01,z]);
    motion.push(stable.step([pose],frame*40).x);
    regular.step([pose],frame*40);
  }
  assert.ok(Math.max(...motion)-Math.min(...motion)<1e-12,'Sub-dead-zone tremor should leave the aim still');
  const target = (measureHand(hand(false,.65)).center[0]-.15)/.7;
  const a = stable.step([hand(false,.65)],480), b = regular.step([hand(false,.65)],480);
  assert.ok(Math.abs(a.x-target)<Math.abs(b.x-target),'Fast movement should avoid the slow resting filter lag');
});

test('tracking loss clears a locked click and cannot release it after re-entry', () => {
  const pointer = stableReady();
  pointer.step([hand(true)],80,['Left']);
  pointer.step([hand(true)],140,['Left']);
  assert.notEqual(pointer.press_anchor,null);
  assert.equal(pointer.step([],160,[]).phase,'cancel');
  assert.equal(pointer.press_anchor,null);
  assert.equal(pointer.dragging,false);
  assert.notEqual(pointer.step([hand(false,.48)],200,['Left']).phase,'up');
  assert.equal(pointer.armed,false);
});

test('world-space depth prevents projected fingertip overlap from acting as a pinch', () => {
  const image = hand(true);
  const world = hand(true).map(point => point.map(value => value*.1));
  world[4][2] = .03;
  assert.ok(measureHand(image).ratio<.25);
  assert.ok(measureHand(image,{worldHand:world}).ratio>.42);
  assert.equal(measureHand(image,{worldHand:world}).ratio_source,'world');
  const objects = world.map(([x,y,z]) => ({x,y,z}));
  assert.equal(measureHand(image,{worldHand:objects}).ratio,measureHand(image,{worldHand:world}).ratio);
  const pointer = new HandPointer({debounce_ms:60});
  const packets = [0,60,80,140,200].map(time => pointer.step([image],time,['Left'],[world]));
  assert.ok(packets.every(packet => packet.phase !== 'down'));
  assert.equal(pointer.armed,true);
  const touching = world.map(point => point.slice()); touching[4][2]=0;
  pointer.step([image],220,['Left'],[touching]);
  assert.equal(pointer.step([image],280,['Left'],[touching]).phase,'down');
});

test('bad world landmarks fall back to image geometry; switching geometry cancels a held press', () => {
  const invalid = hand(); invalid[4][2]=NaN;
  assert.equal(measureHand(hand(),{worldHand:invalid}).ratio_source,'image');
  const pointer = stableReady();
  pointer.step([hand(true)],80,['Left']); pointer.step([hand(true)],140,['Left']);
  const world = hand(true).map(point => point.map(value => value*.1));
  assert.equal(pointer.step([hand(true)],160,['Left'],[world]).phase,'cancel');
  assert.equal(pointer.last_reason,'metric_changed');
  assert.equal(pointer.press_anchor,null);
  assert.equal(pointer.armed,false);
  assert.throws(() => pointer.step([hand()],200,['Left'],[]),RangeError);
});

test('short uncertain handedness keeps the trusted hand while opposite and ambiguous hands cancel', () => {
  const pointer = stableReady({tolerate_unknown:true});
  pointer.step([hand(true)],80,['Left']); pointer.step([hand(true)],140,['Left']);
  assert.equal(pointer.step([hand(true,.405)],160,[null]).tracking,true);
  assert.equal(pointer.primary_id,'Left','An unknown sample must not replace the last trusted identity');
  pointer.step([hand(false,.405)],180,[null]);
  assert.equal(pointer.step([hand(false,.405)],240,[null]).phase,'up');
  for (const [hands,ids] of [[[hand()],['Right']],[[hand(),hand(false,.41)],[null,null]]]) {
    const p = stableReady({tolerate_unknown:true});
    assert.equal(p.step(hands,80,ids).phase,'cancel');
  }
});

test('unknown identities expire and cannot replace a distant or differently sized body', () => {
  const pointer = stableReady({tolerate_unknown:true});
  assert.equal(pointer.step([hand()],100,[null]).tracking,true);
  assert.equal(pointer.step([hand()],200,[null]).tracking,true);
  assert.equal(pointer.step([hand()],280,[null]).phase,'cancel');
  const distant = stableReady({tolerate_unknown:true});
  assert.equal(distant.step([hand(false,.55)],80,[null]).phase,'cancel');
  const resized = hand().map(([x,y,z]) => [.4+(x-.4)*1.5,.65+(y-.65)*1.5,z]);
  const changing = stableReady({tolerate_unknown:true});
  assert.equal(changing.step([resized],80,[null]).phase,'cancel');
  assert.throws(() => new HandPointer({stabilize:1}),TypeError);
  assert.throws(() => new HandPointer({tolerate_unknown:'yes'}),TypeError);
});

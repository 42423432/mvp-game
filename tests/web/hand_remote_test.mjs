import test from 'node:test';
import assert from 'node:assert/strict';
import { HandRemote, countFingers } from '../../frontend/webview/hand_remote.js';
import { handPose } from './helpers/hand_fixture.mjs';
import { measureHand } from '../../frontend/webview/hand_pointer.js';

function harness(style='remote') {
  const remote=new HandRemote({style});let timestamp=-50;
  const step=(hand=handPose(),delta=50,extra={}) => remote.step({hand,timestamp:timestamp+=delta,...extra});
  const steady=(hand=handPose(),frames=10) => Array.from({length:frames},()=>step(hand)).flatMap(r=>r.events);
  return {remote,step,steady};
}

test('finger geometry recognizes 1–5 and rejects a fist with image and world points',()=>{
  for (let number=0;number<=5;number++) {
    const pose=handPose(number);
    assert.equal(countFingers(pose),number);
    const world=pose.map(([x,y,z])=>({x:x*.1,y:y*.1,z}));
    assert.equal(countFingers(pose,world),number);
  }
  assert.equal(countFingers(null),0);
});
test('default remote ignores finger numbers, including natural five-finger rest',()=>{
  const h=harness();
  for (const n of [5,1,2,3,4,5]) assert.deepEqual(h.steady(handPose(n)),[]);
});
test('numbers mode selects stable digits once; selecting does not confirm',()=>{
  const h=harness('numbers');
  assert.deepEqual(h.steady(),[{type:'digit',number:5}]);
  assert.deepEqual(h.steady(),[]);
  for (const n of [1,2,3,4,5]) assert.deepEqual(h.steady(handPose(n)),[{type:'digit',number:n}]);
});
test('brief uncertain digit poses never select',()=>{
  const h=harness('numbers');h.steady();
  for (let i=0;i<12;i++) assert.deepEqual(h.step(handPose(i%2?1:2)).events,[]);
});
test('one excursion moves once, holding does not repeat and brief neutral frames cannot re-arm',()=>{
  const h=harness();h.steady();
  assert.deepEqual(h.step(handPose(5,{dx:.09})).events,[]);
  assert.deepEqual(h.step(handPose()).events,[]);
  const events=h.steady(handPose(5,{dx:.14}),16);
  assert.deepEqual(events,[{type:'navigate',direction:'right'}]);
  assert.deepEqual(h.steady(handPose(5,{dx:.14}),120),[]);
  assert.deepEqual(h.steady(handPose(),2),[]);
  assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[]);
  assert.deepEqual(h.steady(handPose(),16),[]);
  assert.deepEqual(h.steady(handPose(5,{dy:-.14}),16),[{type:'navigate',direction:'up'}]);
});
test('navigation in numbers mode does not return selection to the resting five-finger pose',()=>{
  const h=harness('numbers');h.steady();
  assert.equal(h.steady(handPose(5,{dx:.14}),16)[0].type,'navigate');
  assert.deepEqual(h.steady(handPose(),16),[]);
});
test('pinch confirms once on closure and cannot navigate while held',()=>{
  const h=harness();h.steady();
  assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}]);
  assert.deepEqual(h.steady(handPose(1,{pinch:true,dx:.12})),[]);
  h.steady();
  assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}]);
});
test('closed entry, fist, loss, metric changes, blocked input and long gaps require a fresh open hand',()=>{
  for (const interruption of ['entry','fist','loss','metric','blocked','gap']) {
    const h=harness();
    if (interruption!=='entry') h.steady();
    if (interruption==='fist') h.steady(handPose(0));
    if (interruption==='loss') h.step(null);
    if (interruption==='metric') h.step(handPose(),50,{observation:{ratio:.8,ratio_source:'world',center:[.516,.604],scale:.22,open_fingers:3}});
    if (interruption==='blocked') h.step(handPose(),50,{blocked:true});
    if (interruption==='gap') h.step(handPose(),350);
    assert.deepEqual(h.steady(handPose(1,{pinch:true})),[],interruption);
    h.steady();
    assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}],interruption);
  }
});
test('fist clutch re-centers without navigation when open hand returns elsewhere',()=>{
  const h=harness();h.steady();h.steady(handPose(0,{dx:.18,dy:.12}));
  assert.deepEqual(h.steady(handPose(5,{dx:.18,dy:.12})),[]);
  assert.deepEqual(h.steady(handPose(5,{dx:.04,dy:.12}),16),[{type:'navigate',direction:'left'}]);
});

test('diagonal jitter cannot switch a committed direction until the hand returns to neutral',()=>{
  for (const style of ['remote','numbers']) {
    const h=harness(style);h.steady();
    assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[{type:'navigate',direction:'right'}]);
    assert.deepEqual(h.steady(handPose(5,{dx:.12,dy:.115}),20),[]);
    assert.deepEqual(h.steady(handPose(5,{dx:-.14}),16),[],
      'Crossing to the opposite side without an observed neutral frame must stop, not change direction');
    h.steady(handPose(),16);
    assert.deepEqual(h.steady(handPose(5,{dy:.14}),16),[{type:'navigate',direction:'down'}]);
  }
});

test('direction candidates need continuous stability before the first navigation',()=>{
  const h=harness();h.steady();
  for (let frame=0;frame<12;frame++) {
    const offset=frame%2 ? {dx:.074,dy:.075} : {dx:.075,dy:.074};
    assert.deepEqual(h.step(handPose(5,offset)).events,[]);
  }
  assert.deepEqual(h.steady(handPose(5,{dx:.12,dy:.115}),30),[],
    'An ambiguous diagonal never becomes an area change, even when held');
  h.steady(handPose(),16);
  for(let trial=0;trial<8;trial++) {
    assert.deepEqual(h.steady(handPose(5,{dx:.14}),3),[]);
    assert.deepEqual(h.steady(handPose(),8),[]);
  }
  assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[{type:'navigate',direction:'right'}]);
});

test('idle tremor, alternating detector spikes and apparent scale changes do not move focus',()=>{
  const h=harness();h.steady();
  for(let frame=0;frame<600;frame++) {
    const dx=frame%37===0?.16:Math.sin(frame*.7)*.025;
    const dy=Math.cos(frame*.9)*.025;
    assert.deepEqual(h.step(handPose(5,{dx,dy})).events,[],`idle frame ${frame}`);
  }
  for(let frame=0;frame<240;frame++) {
    const pose=handPose(5,{dx:.06});
    const observation={...measureHand(pose),scale:Math.floor(frame/6)%2?.35:.13};
    assert.deepEqual(h.step(pose,50,{observation}).events,[],`scale frame ${frame}`);
  }
});

test('the readiness center is preserved instead of being replaced by the first noisy open frame',()=>{
  const center=measureHand(handPose()).center;
  const remote=new HandRemote({center});
  for(let frame=0;frame<20;frame++) {
    assert.deepEqual(remote.step({hand:handPose(5,{dx:.025}),timestamp:frame*50}).events,[]);
  }
  assert.deepEqual(remote.center,center);
});

test('pinch and release at a held offset cannot re-arm navigation',()=>{
  const h=harness();h.steady();
  assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[{type:'navigate',direction:'right'}]);
  assert.deepEqual(h.steady(handPose(1,{pinch:true,dx:.14}),8),[{type:'confirm'}]);
  assert.deepEqual(h.steady(handPose(5,{dx:.14}),50),[]);
  h.steady(handPose(),16);
  assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[{type:'navigate',direction:'right'}]);
});

test('single-step movement remains bounded across different capture rates',()=>{
  for(const interval of [40,80,200]) {
    const h=harness();h.steady();
    const events=[];
    for(let frame=0;frame<40;frame++)events.push(...h.step(handPose(5,{dx:.14}),interval).events);
    assert.deepEqual(events,[{type:'navigate',direction:'right'}],`${interval}ms capture`);
    for(let frame=0;frame<12;frame++)h.step(handPose(),interval);
    const next=[];
    for(let frame=0;frame<20;frame++)next.push(...h.step(handPose(5,{dy:-.14}),interval).events);
    assert.deepEqual(next,[{type:'navigate',direction:'up'}],`${interval}ms capture`);
  }
});

test('tracking interruptions cannot turn an already held displacement into another movement',()=>{
  for(const interruption of ['loss','blocked','gap','metric']) {
    const h=harness();h.steady();
    assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[{type:'navigate',direction:'right'}]);
    if(interruption==='loss')h.step(null);
    if(interruption==='blocked')h.step(handPose(5,{dx:.14}),50,{blocked:true});
    if(interruption==='gap')h.step(handPose(5,{dx:.14}),350);
    if(interruption==='metric') {
      const pose=handPose(5,{dx:.14});
      h.step(pose,50,{observation:{...measureHand(pose),ratio_source:'world'}});
    }
    assert.deepEqual(h.steady(handPose(5,{dx:.14}),40),[],interruption);
    h.steady(handPose(),16);
    assert.deepEqual(h.steady(handPose(5,{dx:.14}),16),[{type:'navigate',direction:'right'}],interruption);
  }
});

test('opening the hand after numeric confirmation resets the pose without selecting five',()=>{
  const h=harness('numbers');
  assert.deepEqual(h.steady(handPose(1)),[{type:'digit',number:1}]);
  assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}]);
  assert.deepEqual(h.steady(handPose(1),3),[], 'A brief one-finger release is a transition');
  assert.deepEqual(h.steady(handPose(5),20),[], 'Natural five-finger rest must not change the selected card');
  assert.deepEqual(h.steady(handPose(3)),[{type:'digit',number:3}]);
  assert.deepEqual(h.steady(handPose(5)),[{type:'digit',number:5}],
    'Changing to five after another deliberate numeric pose still selects the fifth card');
});

test('numeric release protection survives busy frames, loss and context resets without replaying confirmation',()=>{
  for (const interruption of ['context','blocked','loss','gap']) {
    const h=harness('numbers');h.steady(handPose(1));
    assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}]);
    if (interruption==='context') h.remote.reset({preserveRelease:true});
    if (interruption==='blocked') h.step(handPose(1,{pinch:true}),50,{blocked:true});
    if (interruption==='loss') h.step(null);
    if (interruption==='gap') h.step(handPose(1,{pinch:true}),350);
    assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[],interruption);
    assert.deepEqual(h.steady(handPose(1),3),[],interruption);
    assert.deepEqual(h.steady(handPose(5),20),[],interruption);
    assert.deepEqual(h.steady(handPose(2)),[{type:'digit',number:2}],interruption);
    assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}],interruption);
  }
});

test('a fist or an explicit fresh reset restores numeric selection after confirmation',()=>{
  for (const interruption of ['fist','fresh-reset']) {
    const h=harness('numbers');h.steady(handPose(1));
    assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}]);
    if (interruption==='fist') h.steady(handPose(0));
    else h.remote.reset();
    assert.deepEqual(h.steady(handPose(5)),[{type:'digit',number:5}],interruption);
    assert.deepEqual(h.steady(handPose(1,{pinch:true}),4),[{type:'confirm'}],interruption);
  }
});

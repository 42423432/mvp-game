import test from 'node:test';
import assert from 'node:assert/strict';
import { QuickCalibration } from '../../frontend/webview/quick_calibration.js';

const observation = (patch={}) => ({center:[.5,.5],ratio:.8,scale:.15,open_fingers:3,...patch});
function hold(calibration,value,start=0,count=21,interval=50) {
  let result;
  for (let frame=0;frame<count;frame++) result=calibration.feed(value,start+frame*interval);
  return result;
}

test('one steady open hand prepares an operating range without corner collection', () => {
  const calibration = new QuickCalibration();
  const result = hold(calibration,observation());
  assert.equal(result.phase,'ready');
  assert.deepEqual(result.profile.pointer.active_rect,[.225,.275,.775,.725]);
  assert.equal(result.profile.summary.kind,'auto-center');
  assert.ok(result.profile.summary.samples >= 12);
  assert.ok(result.profile.summary.duration_ms >= 900);
  const {close_ratio:close,release_ratio:release} = result.profile.pointer;
  assert.ok(close >= .22 && close <= .36);
  assert.ok(release >= close+.14 && release <= .65);
  assert.equal(calibration.feed(null,1500),result,'Readiness is idempotent until reset');
});

test('sample count and actual elapsed observation time are both required', () => {
  const calibration = new QuickCalibration();
  for (let i=0;i<50;i++) assert.notEqual(calibration.feed(observation(),0).phase,'ready');
  assert.equal(calibration.samples.length,1,'The same video timestamp is not a fresh sample');
  calibration.reset();
  for (let i=0;i<5;i++) assert.notEqual(calibration.feed(observation(),i*240).phase,'ready');
  assert.equal(calibration.samples.length,5);
});

test('movement and a large scale change restart the continuous readiness window', () => {
  const calibration = new QuickCalibration();
  hold(calibration,observation(),0,13);
  let result=calibration.feed(observation({center:[.7,.5]}),650);
  assert.equal(result.progress,0);
  result=hold(calibration,observation({center:[.7,.5]}),700,12);
  assert.notEqual(result.phase,'ready');
  result=calibration.feed(observation({center:[.7,.5],scale:.25}),1300);
  assert.equal(result.progress,0);
});

test('a noisy center sample cannot pull the resulting center away from the steady hand', () => {
  const calibration = new QuickCalibration();
  hold(calibration,observation({center:[.48,.51]}),0,13);
  calibration.feed(observation({center:[.9,.2]}),650);
  const result=hold(calibration,observation({center:[.48,.51]}),700,21);
  assert.equal(result.phase,'ready');
  assert.deepEqual(result.profile.summary.center,[.48,.51]);
});

test('missing, folded, tiny, invalid and already pinched hands do not prepare control', () => {
  for (const value of [null,observation({open_fingers:0}),observation({scale:.01}),
    observation({ratio:NaN}),observation({center:[.5,Infinity]}),observation({ratio:.12})]) {
    const calibration = new QuickCalibration();
    assert.notEqual(hold(calibration,value).phase,'ready');
    assert.equal(calibration.samples.length,0);
  }
  const calibration = new QuickCalibration();
  hold(calibration,observation(),0,13);
  calibration.feed(null,650);
  assert.notEqual(hold(calibration,observation(),700,12).phase,'ready');
});

test('frame gaps cannot count as time spent holding a pose', () => {
  const calibration = new QuickCalibration();
  hold(calibration,observation(),0,13);
  const result=calibration.feed(observation(),2000);
  assert.equal(result.progress,0);
  assert.equal(calibration.samples.length,1);
});

test('camera boundaries translate the whole fixed range instead of shrinking it', () => {
  for (const center of [[.01,.02],[.99,.98],[.1,.9]]) {
    const result=hold(new QuickCalibration(),observation({center}));
    const [left,top,right,bottom]=result.profile.pointer.active_rect;
    assert.ok(left >= 0 && top >= 0 && right <= 1 && bottom <= 1);
    assert.ok(Math.abs(right-left-.55)<1e-10);
    assert.ok(Math.abs(bottom-top-.45)<1e-10);
  }
});

test('optional tuning advances from open to pinch automatically and preserves the open range', () => {
  const calibration = new QuickCalibration({mode:'tune'});
  let result=hold(calibration,observation({center:[.4,.55]}),0,15);
  assert.equal(result.phase,'pinch');
  assert.equal(result.progress,0);
  result=hold(calibration,observation({center:[.415,.55],ratio:.12}),750,15);
  assert.equal(result.phase,'ready');
  assert.equal(result.profile.summary.kind,'quick-tune');
  assert.deepEqual(result.profile.pointer.active_rect,[.125,.325,.675,.775]);
  assert.ok(result.profile.pointer.close_ratio > .12);
  assert.ok(result.profile.pointer.release_ratio < .8);
});

test('incomplete pinch and interrupted pinch retry only the current pose', () => {
  const calibration = new QuickCalibration({mode:'tune'});
  hold(calibration,observation(),0,15);
  const baseline=calibration.opened;
  let result=hold(calibration,observation({ratio:.55}),750,21);
  assert.equal(result.phase,'pinch');
  assert.equal(result.progress,0);
  assert.equal(calibration.opened,baseline);
  hold(calibration,observation({ratio:.12}),1800,9);
  calibration.feed(null,2250);
  assert.equal(calibration.opened,baseline);
  result=calibration.feed(observation({ratio:.12}),3000);
  assert.equal(result.progress,0);
  result=hold(calibration,observation({ratio:.12}),3050,15);
  assert.equal(result.phase,'ready');
  assert.equal(result.profile.summary.open.p50,.8);
});

test('reset starts fresh and invalid modes or reversed times are rejected', () => {
  assert.throws(() => new QuickCalibration({mode:'corners'}),RangeError);
  const calibration = new QuickCalibration();
  calibration.feed(observation(),100);
  assert.throws(() => calibration.feed(observation(),99),RangeError);
  assert.throws(() => calibration.feed(observation(),Infinity),RangeError);
  calibration.reset();
  assert.equal(calibration.lastTimestamp,null);
  assert.equal(calibration.opened,null);
  assert.notEqual(calibration.feed(observation(),0).phase,'ready');
});

test('an interruption at the last frame timestamp clears a partially ready window', () => {
  const calibration = new QuickCalibration();
  hold(calibration,observation(),0,15);
  assert.ok(calibration.samples.length > 0);
  assert.notEqual(calibration.result.phase,'ready');
  const stopped = calibration.feed(null,700);
  assert.equal(stopped.progress,0);
  assert.equal(calibration.samples.length,0);
  assert.notEqual(calibration.feed(observation(),750).phase,'ready');
});

test('an exaggerated open pose does not make every click require fully spreading the fingers', () => {
  const calibration = new QuickCalibration({mode:'tune'});
  hold(calibration,observation({ratio:2.4}),0,15);
  const result = hold(calibration,observation({ratio:.1}),750,15);
  assert.equal(result.phase,'ready');
  assert.ok(result.profile.pointer.close_ratio > .1 && result.profile.pointer.close_ratio <= .4);
  assert.ok(result.profile.pointer.release_ratio > result.profile.pointer.close_ratio);
  assert.ok(result.profile.pointer.release_ratio <= .65);
});

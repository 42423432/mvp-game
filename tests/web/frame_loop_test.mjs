import test from 'node:test';
import assert from 'node:assert/strict';
import {createFrameLoop} from '../../frontend/webview/app/frame-loop.js';

test('animation scheduling pauses for hidden pages and reduced motion, then resumes once',()=>{
  const document=new EventTarget();document.hidden=false;
  const frames=new Map();let id=0,count=0,motion=true;
  const environment={document,requestAnimationFrame:callback=>{frames.set(++id,callback);return id;},cancelAnimationFrame:id=>frames.delete(id)};
  const loop=createFrameLoop({environment,active:()=>motion,frame:()=>count++});
  const step=()=>{const [id,callback]=frames.entries().next().value;frames.delete(id);callback(100);};
  loop.refresh();loop.refresh();assert.equal(frames.size,1);
  step();assert.equal(count,1);assert.equal(frames.size,1);
  document.hidden=true;document.dispatchEvent(new Event('visibilitychange'));assert.equal(frames.size,0);
  document.hidden=false;document.dispatchEvent(new Event('visibilitychange'));assert.equal(frames.size,1);
  motion=false;loop.refresh();assert.equal(frames.size,0);
  motion=true;loop.refresh();step();assert.equal(count,2);
  const queued=[...frames.values()][0];loop.destroy();queued(200);
  document.dispatchEvent(new Event('visibilitychange'));loop.refresh();assert.equal(frames.size,0);assert.equal(count,2);
});

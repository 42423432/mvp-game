import test from 'node:test';
import assert from 'node:assert/strict';
import {createRuntime} from '../../frontend/webview/app/runtime.js';
import {watchOtherTabs} from '../../frontend/webview/session.js';

function fixture() {
  const env=new EventTarget(),calls={key:0,audio:0,other:0,store:0,controls:0,camera:0,close:0,reset:0,stop:0,start:0};
  const store={markOtherTab(){calls.other++;},destroy(){calls.store++;}};
  const controls={handleKey(){calls.key++;},destroy(){calls.controls++;},remoteReset(){calls.reset++;}};
  const camera={state:{enabled:true},stop(){this.state.enabled=false;calls.stop++;},start(){this.state.enabled=true;calls.start++;},destroy(){calls.camera++;}};
  const bridge=()=>({close(){calls.close++;}});
  const runtime=createRuntime({store,controls,camera,environment:env,watchTabs:watchOtherTabs,
    gestureBridge:bridge,pointerBridge:bridge,unlockAudio(){calls.audio++;}});
  return {env,calls,runtime};
}
test('application listeners attach once and disposal removes every owned resource',()=>{
  const h=fixture();h.runtime.start();h.runtime.start();
  h.env.dispatchEvent(new Event('keydown'));
  const storage=new Event('storage');Object.defineProperty(storage,'key',{value:'carddepths.run'});h.env.dispatchEvent(storage);
  assert.equal(h.calls.key,1);assert.equal(h.calls.audio,1);assert.equal(h.calls.other,1);
  h.runtime.destroy();h.runtime.destroy();h.runtime.start();
  h.env.dispatchEvent(new Event('keydown'));h.env.dispatchEvent(storage);
  assert.equal(h.calls.key,1);assert.equal(h.calls.other,1);
  assert.deepEqual([h.calls.store,h.calls.controls,h.calls.camera,h.calls.close],[1,1,1,2]);
});
test('back-forward cache releases the camera and safely restarts it without destroying the game',()=>{
  const h=fixture();h.runtime.start();
  for(const name of ['pagehide','pageshow']) {
    const event=new Event(name);Object.defineProperty(event,'persisted',{value:true});h.env.dispatchEvent(event);
  }
  assert.deepEqual([h.calls.stop,h.calls.reset,h.calls.start,h.calls.store],[1,1,1,0]);
  h.env.dispatchEvent(new Event('pagehide'));
  assert.equal(h.calls.store,1);
  const event=new Event('pageshow');Object.defineProperty(event,'persisted',{value:true});h.env.dispatchEvent(event);
  assert.equal(h.calls.start,1);
});

test('a failed resource cleanup cannot leave the store or component tree running',()=>{
  const env=new EventTarget(),released=[];
  const runtime=createRuntime({environment:env,store:{destroy(){released.push('store');}},
    controls:{handleKey(){},destroy(){released.push('controls');}},camera:{destroy(){throw new Error('detector close failed');}},
    watchTabs:()=>()=>{},gestureBridge:()=>null,pointerBridge:()=>null,unlockAudio(){},
    onDispose(){released.push('view');}});
  runtime.start();assert.throws(()=>runtime.destroy(),AggregateError);
  assert.deepEqual(released,['controls','store','view']);
  assert.doesNotThrow(()=>runtime.destroy());
});

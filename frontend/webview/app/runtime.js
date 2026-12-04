import * as audio from '../audio.js';
import { watchOtherTabs } from '../session.js';
import { startGestureBridge } from '../gesture.js';
import { startPointerBridge } from '../pointer.js';

// Every listener and browser resource belongs to one application instance.
export function createRuntime({store,controls,camera,environment=window,watchTabs=watchOtherTabs,
  gestureBridge=startGestureBridge,pointerBridge=startPointerBridge,unlockAudio=audio.unlock,onDispose=()=>{}}) {
  let started=false,destroyed=false,gesture=null,pointer=null,unwatch=null,resumeCamera=false;
  function pagehide(event) {
    if(event.persisted) {resumeCamera=camera.state.enabled;camera.stop();controls.remoteReset();return;}
    destroy();
  }
  function pageshow(event) {
    if(event.persisted&&resumeCamera&&!destroyed) {resumeCamera=false;camera.start();}
  }
  function start() {
    if(started||destroyed)return;
    started=true;
    gesture=gestureBridge(store,controls);pointer=pointerBridge(store,controls);
    unwatch=watchTabs(()=>store.markOtherTab(),environment);
    environment.addEventListener('pointerdown',unlockAudio,{passive:true});
    environment.addEventListener('keydown',unlockAudio);
    environment.addEventListener('keydown',controls.handleKey);
    environment.addEventListener('pagehide',pagehide);
    environment.addEventListener('pageshow',pageshow);
  }
  function destroy() {
    if(destroyed)return;
    destroyed=true;
    environment.removeEventListener('pointerdown',unlockAudio);environment.removeEventListener('keydown',unlockAudio);
    environment.removeEventListener('keydown',controls.handleKey);
    environment.removeEventListener('pagehide',pagehide);environment.removeEventListener('pageshow',pageshow);
    const errors=[];
    for(const release of [()=>unwatch?.(),()=>gesture?.close(),()=>pointer?.close(),()=>camera.destroy(),
      ()=>controls.destroy(),()=>store.destroy?.(),onDispose]) {
      try {release();}catch(error){errors.push(error);}
    }
    if(errors.length)throw new AggregateError(errors,'Application cleanup failed');
  }
  return {start,destroy,isActive:()=>!destroyed};
}

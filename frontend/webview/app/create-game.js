import { createStore } from '../store.js';
import { createControls } from '../controls.js';
import { createCameraGesture } from '../camera_gesture.js';
import { createRuntime } from './runtime.js';
import { AppShell } from './shell.js';

export function createGame({target='#app',store=createStore(),controls=createControls(store),
  camera=createCameraGesture(store,controls),environment=window}={}) {
  const application=Vue.createApp(AppShell,{store:Vue.markRaw(store),camera:Vue.markRaw(camera)});
  let unmounted=false;
  const runtime=createRuntime({store,controls,camera,environment,onDispose(){
    if(!unmounted){unmounted=true;application.unmount();}
  }});
  const vm=application.mount(target);
  runtime.start();
  if(new URLSearchParams(environment.location.search).get('input')==='gesture')Vue.nextTick(()=>{
    if(runtime.isActive())camera.start();
  });
  return {store,controls,camera,application,vm,destroy:runtime.destroy};
}

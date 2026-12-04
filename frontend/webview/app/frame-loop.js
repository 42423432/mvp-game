// One owned RAF; paused pages and reduced motion consume no animation frames.
export function createFrameLoop({frame,active=()=>true,environment=window}) {
  let pending=0,disposed=false;
  const ready=()=>!disposed&&!environment.document.hidden&&active();
  function tick(now) {
    pending=0;
    if(!ready())return;
    frame(now);
    refresh();
  }
  function refresh() {
    if(!ready()) {
      if(pending)environment.cancelAnimationFrame(pending);
      pending=0;
    }else if(!pending)pending=environment.requestAnimationFrame(tick);
  }
  environment.document.addEventListener('visibilitychange',refresh);
  return {refresh,destroy(){
    disposed=true;refresh();environment.document.removeEventListener('visibilitychange',refresh);
  }};
}

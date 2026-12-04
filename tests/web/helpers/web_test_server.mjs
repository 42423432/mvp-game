// Each flow owns an ephemeral, memory-only Python server unless a URL is supplied.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';

const ROOT=fileURLToPath(new URL('../../../',import.meta.url));
const pause=milliseconds=>new Promise(resolve=>setTimeout(resolve,milliseconds));

async function health(base, timeoutMs=15000) {
  const deadline=Date.now()+timeoutMs;
  let reason='not ready';
  while(Date.now()<deadline) {
    try {
      const response=await fetch(new URL('/api/v1/health',base),{signal:AbortSignal.timeout(1000)});
      if(response.ok) {await response.json();return;}
      reason=`HTTP ${response.status}`;
      await response.body?.cancel();
    }catch(error) {reason=error.message;}
    await pause(100);
  }
  throw new Error(`Game server did not become ready at ${base}: ${reason}`);
}

export async function startTestServer({base=process.env.WEB_BASE,
  python=process.env.CARDDEPTHS_PYTHON||'python',timeoutMs=15000}={}) {
  if(base) {
    await health(base,timeoutMs);
    return {base,close:async()=>{}};
  }
  const child=spawn(python,['-u','-m','frontend.web_gui','--port','0','--api-port','0','--store','memory'],
    {cwd:ROOT,windowsHide:true,stdio:['ignore','pipe','pipe']});
  let output='',errors='',closing=null;
  let exited=false;
  child.once('exit',()=>{exited=true;});
  const kill=()=>{if(!exited)child.kill();};
  const interrupt=()=>{kill();process.exit(130);};
  const terminate=()=>{kill();process.exit(143);};
  process.once('exit',kill);
  process.once('SIGINT',interrupt);
  process.once('SIGTERM',terminate);
  async function close() {
    if(closing)return closing;
    closing=(async()=>{
      try {
        if(!exited && child.pid) {
          const ended=once(child,'exit');
          child.kill();
          let timer,force;
          try {
            force=setTimeout(()=>child.kill('SIGKILL'),3000);
            await Promise.race([ended,new Promise((_,reject)=>{
              timer=setTimeout(()=>reject(new Error('Game test server failed to stop')),7000);
            })]);
          }finally {clearTimeout(timer);clearTimeout(force);}
        }
      }finally {
        process.removeListener('exit',kill);
        process.removeListener('SIGINT',interrupt);
        process.removeListener('SIGTERM',terminate);
      }
    })();
    return closing;
  }
  try {
    base=await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>finish(new Error(`Game server startup timed out. ${errors||output}`)),timeoutMs);
      function finish(error,url) {
        clearTimeout(timer);
        child.removeListener('error',onError);
        child.removeListener('exit',onExit);
        error?reject(error):resolve(url);
      }
      const onError=error=>finish(new Error(`Cannot start Python (${python}): ${error.message}`));
      const onExit=code=>finish(new Error(`Game server exited (${code}). ${errors||output}`));
      child.once('error',onError);
      child.once('exit',onExit);
      child.stderr.on('data',chunk=>{errors=(errors+chunk).slice(-16000);});
      child.stdout.on('data',chunk=>{
        output=(output+chunk).slice(-16000);
        const match=/Frontend listening on (http:\/\/127\.0\.0\.1:\d+\/)/.exec(output);
        if(match)finish(null,match[1]);
      });
    });
    await health(base,timeoutMs);
    return {base,close};
  }catch(error) {
    await close();
    throw error;
  }
}

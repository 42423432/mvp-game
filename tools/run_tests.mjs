// No shell commands: paths containing spaces and cleanup work on Windows and Linux.
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { startTestServer } from '../tests/web/helpers/web_test_server.mjs';

const ROOT=fileURLToPath(new URL('../',import.meta.url));
const python=process.env.CARDDEPTHS_PYTHON||'python';
const unitTests=[
  'tests/web/api_test.mjs','tests/web/app_runtime_test.mjs','tests/web/app_shell_test.mjs','tests/web/store_test.mjs','tests/web/frame_loop_test.mjs','tests/web/portrait_test.mjs',
  'tests/web/hand_pointer_test.mjs','tests/web/quick_calibration_test.mjs','tests/web/hand_remote_test.mjs',
  'tests/web/camera_gesture_test.mjs','tests/web/remote_controls_test.mjs','tests/web/fx_test.mjs',
];
const options=new Set(process.argv.slice(2));
if([...options].some(option=>!['--unit','--integration','--python'].includes(option)))
  throw new Error('Usage: node tools/run_tests.mjs [--python] [--unit] [--integration]');
const selected=option=>!options.size||options.has(option);

async function run(command,args,timeoutMs=120000) {
  console.log(`\nRunning ${command} ${args.join(' ')}`);
  await new Promise((resolve,reject)=>{
    const child=spawn(command,args,{cwd:ROOT,windowsHide:true,stdio:'inherit'});
    let force,timedOut=false,settled=false;
    const kill=()=>child.kill();
    const interrupt=()=>{kill();process.exit(130);};
    const terminate=()=>{kill();process.exit(143);};
    process.once('exit',kill);process.once('SIGINT',interrupt);process.once('SIGTERM',terminate);
    const timer=setTimeout(()=>{
      timedOut=true;
      child.kill();
      force=setTimeout(()=>child.kill('SIGKILL'),3000);
    },timeoutMs);
    function done(error) {
      if(settled)return;
      settled=true;
      clearTimeout(timer);
      clearTimeout(force);
      process.removeListener('exit',kill);process.removeListener('SIGINT',interrupt);process.removeListener('SIGTERM',terminate);
      error?reject(error):resolve();
    }
    child.once('error',done);
    child.once('exit',(code,signal)=>done(timedOut ? new Error(`${args[0]} timed out after ${timeoutMs}ms`) :
      code===0?null:new Error(`${args[0]} failed (${signal||code})`)));
  });
}

if(selected('--python'))await run(python,['-m','unittest','discover','-s','tests','-t','.']);
if(selected('--unit'))await run(process.execPath,['--test',...unitTests]);
if(selected('--integration')) {
  await run(process.execPath,['--test','tests/web/web_test_server_test.mjs']);
  // Independent ephemeral servers make these tests safe to run together.
  const results=await Promise.allSettled(['tests/web/web_flow_test.mjs','tests/web/input_flow_test.mjs']
    .map(async file=>{
      const server=await startTestServer({base:null});
      try {await run(process.execPath,[file,server.base]);}
      finally {await server.close();}
    }));
  const failed=results.filter(result=>result.status==='rejected');
  if(failed.length)throw new AggregateError(failed.map(result=>result.reason),'Web integration tests failed');
}

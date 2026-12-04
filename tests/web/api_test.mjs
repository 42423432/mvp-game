import test from 'node:test';
import assert from 'node:assert/strict';
import {createApi,ApiError,commands} from '../../frontend/webview/api.js';

test('transport sends contract commands once and reads structured rejections',async()=>{
  const calls=[];
  const api=createApi({fetch:async(url,options)=>{
    calls.push({url,options});return new Response(JSON.stringify({error:{code:'illegal_move',message:'不能打出此牌'}}),{status:409});
  }});
  await assert.rejects(api.command('one',commands.playCard('c1','e2')),error=>
    error instanceof ApiError&&error.status===409&&error.uncertain===false&&error.message==='不能打出此牌');
  assert.equal(calls.length,1);
  assert.deepEqual(JSON.parse(calls[0].options.body),{type:'PlayCard',payload:{card_uid:'c1',target_id:'e2'}});
});

test('timeout cancels a pending request and marks only POST results as uncertain',async()=>{
  for(const method of ['state','command']) {
    let calls=0;
    const api=createApi({timeoutMs:15,fetch:(_url,{signal})=>new Promise((_,reject)=>{
      calls++;signal.addEventListener('abort',()=>reject(new Error('aborted')),{once:true});
    })});
    await assert.rejects(api[method]('one',commands.endTurn()),error=>error.code==='timeout'&&error.uncertain===(method==='command'));
    assert.equal(calls,1,'Transport must never retry a command');
  }
});

test('broken replies, failed connections and 5xx preserve unknown command outcomes',async()=>{
  for(const fetch of [async()=>{throw new Error('offline');},async()=>new Response('bad',{status:200}),
    async()=>new Response(JSON.stringify({error:{message:'server failed'}}),{status:500})]) {
    const api=createApi({fetch});
    await assert.rejects(api.command('one',commands.endTurn()),error=>error.uncertain===true);
    await assert.rejects(api.state('one'),error=>error.uncertain===false);
  }
});

test('pre-cancelled commands never reach the network; in-flight cancellation is uncertain',async()=>{
  const controller=new AbortController();controller.abort();let calls=0;
  const api=createApi({fetch:async()=>{calls++;return new Response('{}');}});
  await assert.rejects(api.command('one',commands.endTurn(),{signal:controller.signal}),error=>!error.uncertain&&error.code==='cancelled');
  assert.equal(calls,0);
  const live=new AbortController();
  const pending=createApi({fetch:(_url,{signal})=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(new Error('aborted'))))});
  const request=pending.command('one',commands.endTurn(),{signal:live.signal});live.abort();
  await assert.rejects(request,error=>error.uncertain&&error.code==='cancelled');
});

test('an interrupted response body reports timeout rather than invalid JSON',async()=>{
  const api=createApi({timeoutMs:10,fetch:async(_url,{signal})=>({ok:true,status:200,
    json:()=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(new Error('body aborted')),{once:true}))})});
  await assert.rejects(api.command('one',commands.endTurn()),error=>error.code==='timeout'&&error.uncertain);
});

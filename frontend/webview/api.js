// Transport errors distinguish a rejected command from an unknown POST result.
export class ApiError extends Error {
  constructor(message,{status=0,code='transport',uncertain=false}={}) {
    super(message);this.name='ApiError';Object.assign(this,{status,code,uncertain});
  }
}
export function createApi({fetch:transport=(...args)=>globalThis.fetch(...args),base='/api/v1',timeoutMs=15000,
  clock=globalThis}={}) {
  async function request(method,path,body,{signal}={}) {
    if(signal?.aborted)throw new ApiError('请求已取消',{code:'cancelled'});
    const controller=new AbortController();
    const abort=()=>controller.abort(signal.reason);
    if(signal?.aborted)abort();else signal?.addEventListener('abort',abort,{once:true});
    let timedOut=false;
    const timer=clock.setTimeout(()=>{timedOut=true;controller.abort();},timeoutMs);
    try {
      const response=await transport(base+path,{method,headers:body?{'Content-Type':'application/json'}:{},
        body:body?JSON.stringify(body):undefined,signal:controller.signal});
      let payload;
      try {payload=await response.json();}
      catch(error) {if(controller.signal.aborted)throw error;
        throw new ApiError(`后端响应无法解析（HTTP ${response.status}）`,
        {status:response.status,code:'invalid_response',uncertain:method==='POST'});}
      if(!response.ok)throw new ApiError(payload?.error?.message||`HTTP ${response.status}`,
        {status:response.status,code:payload?.error?.code||'http',uncertain:method==='POST'&&response.status>=500});
      return payload;
    }catch(error) {
      if(error instanceof ApiError)throw error;
      throw new ApiError(timedOut?'请求超时，请检查连接后同步牌局':controller.signal.aborted?'请求已取消':'无法连接游戏服务',
        {code:timedOut?'timeout':controller.signal.aborted?'cancelled':'transport',uncertain:method==='POST'});
    }finally {clock.clearTimeout(timer);signal?.removeEventListener('abort',abort);}
  }
  return {
    health:options=>request('GET','/health',null,options),
    create:(mode,seed,level,options)=>request('POST','/sessions',{mode,seed,level},options),
    state:(sessionId,options)=>request('GET',`/sessions/${sessionId}/state`,null,options),
    command:(sessionId,command,options)=>request('POST',`/sessions/${sessionId}/commands`,command,options),
  };
}
export const api=createApi();

export const commands = {
  playCard: (uid, targetId) => ({ type: "PlayCard", payload: { card_uid: uid, target_id: targetId ?? null } }),
  endTurn: () => ({ type: "EndTurn", payload: {} }),
  usePotion: (index, targetId, potionId) => ({
    type: "UsePotion",
    payload: { index, target_id: targetId ?? null, potion_id: potionId ?? null },
  }),
  chooseOption: (index) => ({ type: "ChooseOption", payload: { index } }),
};

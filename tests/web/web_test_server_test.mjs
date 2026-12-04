import test from 'node:test';
import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import { startTestServer } from './helpers/web_test_server.mjs';

test('an owned ephemeral server serves the API and closes idempotently',async()=>{
  const server=await startTestServer({base:null});
  try {
    assert.ok(Number(new URL(server.base).port)>0);
    const response=await fetch(new URL('/api/v1/health',server.base));
    assert.equal(response.status,200);await response.json();
  }finally{await server.close();await server.close();}
  await assert.rejects(fetch(new URL('/api/v1/health',server.base),{signal:AbortSignal.timeout(1000)}));
});

test('an externally supplied URL stays available when the test detaches',async()=>{
  const owner=await startTestServer({base:null});
  try {
    const attached=await startTestServer({base:owner.base});
    await attached.close();
    const response=await fetch(new URL('/api/v1/health',owner.base));
    assert.equal(response.status,200);await response.json();
  }finally{await owner.close();}
});

test('spawn and startup failures do not leave shutdown listeners behind',async()=>{
  const events=['exit','SIGINT','SIGTERM'];
  for(const python of [path.join(os.tmpdir(),`missing-python-${randomUUID()}`),process.execPath]) {
    const counts=events.map(event=>process.listenerCount(event));
    await assert.rejects(startTestServer({base:null,python,timeoutMs:1000}),/Cannot start Python|Game server exited/);
    assert.deepEqual(events.map(event=>process.listenerCount(event)),counts);
  }
});

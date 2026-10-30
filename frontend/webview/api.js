// The only place that talks HTTP. Mirrors frontend/transport/http_transport.py endpoint for endpoint.
const BASE = "/api/v1";

async function request(method, path, body) {
  const response = await fetch(BASE + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  let payload = null;
  try {
    payload = await response.json();
  } catch (err) {
    throw new Error(`后端返回了非 JSON 响应（HTTP ${response.status}）`);
  }
  if (!response.ok) {
    const message = payload && payload.error ? payload.error.message : `HTTP ${response.status}`;
    throw new Error(message);
  }
  return payload;
}

export const api = {
  health: () => request("GET", "/health"),
  create: (mode, seed, level) => request("POST", "/sessions", { mode, seed, level }),
  state: (sessionId) => request("GET", `/sessions/${sessionId}/state`),
  command: (sessionId, command) => request("POST", `/sessions/${sessionId}/commands`, command),
};

export const commands = {
  playCard: (uid, targetId) => ({ type: "PlayCard", payload: { card_uid: uid, target_id: targetId ?? null } }),
  endTurn: () => ({ type: "EndTurn", payload: {} }),
  usePotion: (index, targetId, potionId) => ({
    type: "UsePotion",
    payload: { index, target_id: targetId ?? null, potion_id: potionId ?? null },
  }),
  chooseOption: (index) => ({ type: "ChooseOption", payload: { index } }),
};

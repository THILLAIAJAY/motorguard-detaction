const RENDER_ORIGIN = "https://motorguard-backend-2ikn.onrender.com";
const API_V1 = `${RENDER_ORIGIN}/api/v1`;

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
    },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`HTTP ${response.status}: ${text || response.statusText}`);
  }
  return response.json();
}

export function fetchBackendHealth() {
  return requestJson(`${RENDER_ORIGIN}/health`);
}

export async function fetchMotors() {
  const data = await requestJson(`${API_V1}/motors`);
  return Array.isArray(data) ? data : data?.value || data?.items || data?.motors || [];
}

export async function fetchMotorReadings(motorId, limit = 30) {
  const data = await requestJson(`${API_V1}/motors/${encodeURIComponent(motorId)}/readings?limit=${limit}&order=desc`);
  const list = Array.isArray(data) ? data : data?.readings || data?.items || [];
  return { readings: list };
}

export function fetchSimulationStatus() {
  return requestJson(`${API_V1}/simulation/status`);
}

export function startSimulation(intervalSeconds = 5.0) {
  return requestJson(`${API_V1}/simulation/start`, {
    method: "POST",
    body: JSON.stringify({ interval_seconds: intervalSeconds, emit_immediate_tick: true }),
  });
}

export function stopSimulation() {
  return requestJson(`${API_V1}/simulation/stop`, { method: "POST" });
}

export function injectFault(faultType, motorId = null, severity = 1.0) {
  return requestJson(`${API_V1}/simulation/fault`, {
    method: "POST",
    body: JSON.stringify({ fault_type: faultType, motor_id: motorId, severity }),
  });
}

export function repairMotors(motorId = null) {
  return requestJson(`${API_V1}/simulation/repair`, {
    method: "POST",
    body: JSON.stringify({ motor_id: motorId }),
  });
}
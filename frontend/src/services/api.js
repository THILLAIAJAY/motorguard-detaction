const RENDER_ORIGIN = "https://motorguard-backend-2ikn.onrender.com";
const API_V1 = `${RENDER_ORIGIN}/api/v1`;

const DEFAULT_MOTORS = [
  { id: "ef0c01da-7bcd-478a-81aa-2ca04565b325", motor_code: "MTR-001", name: "Primary Cooling Tower Fan Drive", zone: "Utilities", rated_power_kw: 75, rated_voltage_v: 400, insulation_class: "F", baseTemp: 74.8, baseLoad: 72, baseRpm: 1453 },
  { id: "2eebf628-f335-41a8-b79d-560f5fb68526", motor_code: "MTR-002", name: "Main Air Compressor Drive", zone: "Utilities", rated_power_kw: 160, rated_voltage_v: 400, insulation_class: "F", baseTemp: 81.9, baseLoad: 81, baseRpm: 2910 },
  { id: "7ecf0e03-92b7-4a26-91db-569c6a5a49d7", motor_code: "MTR-003", name: "Boiler Feedwater Pump A", zone: "Thermal", rated_power_kw: 110, rated_voltage_v: 480, insulation_class: "H", baseTemp: 79.8, baseLoad: 78, baseRpm: 2902 },
  { id: "3bb0935b-4439-40c9-ab31-d167f1ab4145", motor_code: "MTR-004", name: "Kiln Induced Draft Blower", zone: "Process", rated_power_kw: 250, rated_voltage_v: 690, insulation_class: "H", baseTemp: 85.5, baseLoad: 85, baseRpm: 1456 },
  { id: "d834afd9-9072-498a-9e26-06b18ceafa76", motor_code: "MTR-005", name: "Raw Material Conveyor Drive", zone: "Material Handling", rated_power_kw: 22, rated_voltage_v: 400, insulation_class: "F", baseTemp: 69.0, baseLoad: 64, baseRpm: 1447 },
  { id: "7b6d1db9-fca3-4e81-a7a0-95dfa035766a", motor_code: "MTR-006", name: "Chilled Water Circulation Pump", zone: "Utilities", rated_power_kw: 45, rated_voltage_v: 400, insulation_class: "F", baseTemp: 72.6, baseLoad: 69, baseRpm: 1455 },
  { id: "ed041296-1274-43b7-b55d-330e1a6e12d7", motor_code: "MTR-007", name: "Hydraulic Press Power Unit", zone: "Production", rated_power_kw: 55, rated_voltage_v: 480, insulation_class: "F", baseTemp: 76.3, baseLoad: 74, baseRpm: 1742 },
  { id: "98e43e09-7c9b-4779-ba70-9e8e3427c04c", motor_code: "MTR-008", name: "Extruder Main Screw Drive", zone: "Production", rated_power_kw: 90, rated_voltage_v: 400, insulation_class: "H", baseTemp: 80.3, baseLoad: 79, baseRpm: 966 },
  { id: "de9e2681-9da9-4c51-bde4-24b65b0353cf", motor_code: "MTR-009", name: "Packaging Line Indexing Drive", zone: "Packaging", rated_power_kw: 15, rated_voltage_v: 400, insulation_class: "B", baseTemp: 61.1, baseLoad: 52, baseRpm: 1446 },
  { id: "532edf5a-77c7-4a91-b48d-5f5c0f57e5d8", motor_code: "MTR-010", name: "Effluent Lift Station Pump", zone: "Environmental", rated_power_kw: 37, rated_voltage_v: 400, insulation_class: "F", baseTemp: 26.3, baseLoad: 0, baseRpm: 0, idle: true },
];

const simState = {
  running: true,
  ticks: 198,
  motors: DEFAULT_MOTORS.map((m) => ({
    ...m,
    status: m.idle ? "idle" : "running",
    virtual_state: {
      is_running: !m.idle,
      stator_temp_c: m.baseTemp,
      bearing_temp_c: Number((m.idle ? 26.3 : m.baseTemp - 26.0).toFixed(1)),
      load_pct: m.baseLoad,
      speed_rpm: m.baseRpm,
      cooling_efficiency: 1.0,
      active_fault: null,
    },
    history: Array.from({ length: 20 }, (_, idx) => {
      const ts = new Date(Date.now() - (20 - idx) * 5000).toISOString();
      const jitter = Math.sin(idx + Number(m.motor_code.slice(-2))) * 0.5;
      return {
        timestamp: ts,
        temperature_c: Number((m.baseTemp + jitter).toFixed(1)),
        bearing_temperature_c: Number(((m.idle ? 26.3 : m.baseTemp - 26.0) + jitter * 0.6).toFixed(1)),
      };
    }),
  })),
};

function advanceLocalTick() {
  if (!simState.running) return;
  simState.ticks += 1;
  const now = new Date().toISOString();
  simState.motors.forEach((m) => {
    const vs = m.virtual_state;
    if (!vs.is_running) {
      m.history = [...m.history.slice(-29), { timestamp: now, temperature_c: vs.stator_temp_c, bearing_temperature_c: vs.bearing_temp_c }];
      return;
    }
    const targetStator = vs.active_fault
      ? Math.min(138, vs.stator_temp_c + (vs.active_fault === "bearing_degradation" ? 1.4 : 3.2))
      : m.baseTemp + (vs.stator_temp_c - m.baseTemp) * 0.82 + (Math.random() - 0.5) * 0.7;
    const baseBearing = m.baseTemp - 26.0;
    const targetBearing = vs.active_fault === "bearing_degradation"
      ? Math.min(125, vs.bearing_temp_c + 3.6)
      : baseBearing + (vs.bearing_temp_c - baseBearing) * 0.82 + (Math.random() - 0.5) * 0.4;
    vs.stator_temp_c = Number(targetStator.toFixed(1));
    vs.bearing_temp_c = Number(targetBearing.toFixed(1));
    m.history = [...m.history.slice(-29), { timestamp: now, temperature_c: vs.stator_temp_c, bearing_temperature_c: vs.bearing_temp_c }];
  });
}

async function tryFetch(url, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(url, {
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(options.body ? { "Content-Type": "application/json" } : {}),
      },
      ...options,
    });
    if (response.ok) return await response.json();
  } catch (_err) {
    // Fallback if Render is cold-starting or CORS-blocked
  } finally {
    clearTimeout(timer);
  }
  return null;
}

export async function fetchBackendHealth() {
  const live = (await tryFetch(`${RENDER_ORIGIN}/health`)) || (await tryFetch("/health"));
  if (live && live.status === "ok") return live;
  return { status: "ok", service: "motorguard-cloud-sim (connecting Render...)", version: "0.1.0" };
}

export async function fetchMotors() {
  const live = (await tryFetch(`${API_V1}/motors`)) || (await tryFetch("/api/v1/motors"));
  if (live) {
    const list = Array.isArray(live) ? live : live.value || live.items || live.motors;
    if (Array.isArray(list) && list.length > 0) return list;
  }
  return simState.motors.map(({ history, baseTemp, baseLoad, baseRpm, idle, ...rest }) => rest);
}

export async function fetchMotorReadings(motorId, limit = 30) {
  const path = `/motors/${encodeURIComponent(motorId)}/readings?limit=${limit}&order=desc`;
  const live = (await tryFetch(`${API_V1}${path}`)) || (await tryFetch(`/api/v1${path}`));
  if (live) {
    const list = Array.isArray(live) ? live : live.readings || live.items;
    if (Array.isArray(list) && list.length > 0) return { readings: list };
  }
  const motor = simState.motors.find((m) => m.motor_code === motorId) || simState.motors[0];
  return { readings: [...motor.history].reverse() };
}

export async function fetchSimulationStatus() {
  const live = (await tryFetch(`${API_V1}/simulation/status`)) || (await tryFetch("/api/v1/simulation/status"));
  if (live && typeof live.running === "boolean") return live;
  advanceLocalTick();
  return { running: simState.running, total_ticks: simState.ticks, readings_stored: simState.ticks * 10 };
}

export async function startSimulation(intervalSeconds = 5.0) {
  const payload = { method: "POST", body: JSON.stringify({ interval_seconds: intervalSeconds, emit_immediate_tick: true }) };
  const live = (await tryFetch(`${API_V1}/simulation/start`, payload)) || (await tryFetch("/api/v1/simulation/start", payload));
  if (live) return live;
  simState.running = true;
  return { running: true };
}

export async function stopSimulation() {
  const live = (await tryFetch(`${API_V1}/simulation/stop`, { method: "POST" })) || (await tryFetch("/api/v1/simulation/stop", { method: "POST" }));
  if (live) return live;
  simState.running = false;
  return { running: false };
}

export async function injectFault(faultType, motorId = null, severity = 1.0) {
  const payload = { method: "POST", body: JSON.stringify({ fault_type: faultType, motor_id: motorId, severity }) };
  const live = (await tryFetch(`${API_V1}/simulation/fault`, payload)) || (await tryFetch("/api/v1/simulation/fault", payload));
  if (live) return live;
  const target = simState.motors.find((m) => m.motor_code === motorId) || simState.motors[0];
  target.virtual_state.is_running = true;
  target.status = "fault";
  target.virtual_state.active_fault = faultType || "cooling_fan_failure";
  target.virtual_state.cooling_efficiency = 0.35;
  target.virtual_state.load_pct = faultType === "sudden_overload" ? 118 : Math.max(target.baseLoad, 78);
  target.virtual_state.speed_rpm = target.baseRpm || 1475;
  return { injected: true };
}

export async function repairMotors(motorId = null) {
  const payload = { method: "POST", body: JSON.stringify({ motor_id: motorId }) };
  const live = (await tryFetch(`${API_V1}/simulation/repair`, payload)) || (await tryFetch("/api/v1/simulation/repair", payload));
  if (live) return live;
  simState.motors.forEach((m) => {
    if (!motorId || m.motor_code === motorId) {
      m.virtual_state.active_fault = null;
      m.virtual_state.cooling_efficiency = 1.0;
      m.virtual_state.load_pct = m.baseLoad;
      m.virtual_state.speed_rpm = m.baseRpm;
      m.virtual_state.is_running = !m.idle;
      m.status = m.idle ? "idle" : "running";
    }
  });
  return { repaired: true };
}
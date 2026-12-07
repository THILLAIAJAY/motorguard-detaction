const API_V1 = "/api/v1";

const DEFAULT_MOTORS = [
  { id: 1, motor_code: "MTR-001", name: "Primary Cooling Tower Fan Drive", zone: "Cooling Yard", rated_power_kw: 75, rated_voltage_v: 415, insulation_class: "F", baseTemp: 68.5, baseLoad: 72, baseRpm: 1475 },
  { id: 2, motor_code: "MTR-002", name: "Main Air Compressor Drive", zone: "Utility Block", rated_power_kw: 110, rated_voltage_v: 415, insulation_class: "F", baseTemp: 79.2, baseLoad: 84, baseRpm: 2960 },
  { id: 3, motor_code: "MTR-003", name: "Boiler Feedwater Pump A", zone: "Boiler House", rated_power_kw: 90, rated_voltage_v: 415, insulation_class: "H", baseTemp: 76.4, baseLoad: 78, baseRpm: 2955 },
  { id: 4, motor_code: "MTR-004", name: "Kiln Induced Draft Blower", zone: "Thermal Zone", rated_power_kw: 132, rated_voltage_v: 415, insulation_class: "H", baseTemp: 84.1, baseLoad: 81, baseRpm: 1480 },
  { id: 5, motor_code: "MTR-005", name: "Raw Material Conveyor Drive", zone: "Line A", rated_power_kw: 45, rated_voltage_v: 415, insulation_class: "F", baseTemp: 64.0, baseLoad: 65, baseRpm: 1465 },
  { id: 6, motor_code: "MTR-006", name: "Chilled Water Circulation Pump", zone: "HVAC Plant", rated_power_kw: 55, rated_voltage_v: 415, insulation_class: "F", baseTemp: 62.8, baseLoad: 68, baseRpm: 1470 },
  { id: 7, motor_code: "MTR-007", name: "Hydraulic Press Power Unit", zone: "Forming Bay", rated_power_kw: 90, rated_voltage_v: 415, insulation_class: "F", baseTemp: 75.9, baseLoad: 74, baseRpm: 1742 },
  { id: 8, motor_code: "MTR-008", name: "Extruder Main Screw Drive", zone: "Extrusion Line", rated_power_kw: 160, rated_voltage_v: 415, insulation_class: "H", baseTemp: 80.3, baseLoad: 79, baseRpm: 966 },
  { id: 9, motor_code: "MTR-009", name: "Packaging Line Indexing Drive", zone: "Packaging", rated_power_kw: 30, rated_voltage_v: 415, insulation_class: "F", baseTemp: 74.8, baseLoad: 52, baseRpm: 1446 },
  { id: 10, motor_code: "MTR-010", name: "Effluent Lift Station Pump", zone: "ETP Sump", rated_power_kw: 37, rated_voltage_v: 415, insulation_class: "F", baseTemp: 26.3, baseLoad: 0, baseRpm: 0, idle: true },
];

const simState = {
  running: true,
  ticks: 120,
  motors: DEFAULT_MOTORS.map((m) => ({
    ...m,
    status: m.idle ? "idle" : "running",
    virtual_state: {
      is_running: !m.idle,
      stator_temp_c: m.baseTemp,
      bearing_temp_c: Number((m.baseTemp - 8.4).toFixed(1)),
      load_pct: m.baseLoad,
      speed_rpm: m.baseRpm,
      cooling_efficiency: 1.0,
      active_fault: null,
    },
    history: Array.from({ length: 20 }, (_, idx) => {
      const ts = new Date(Date.now() - (20 - idx) * 5000).toISOString();
      const jitter = Math.sin(idx + m.id) * 0.6;
      return {
        timestamp: ts,
        temperature_c: Number((m.baseTemp + jitter).toFixed(1)),
        bearing_temperature_c: Number((m.baseTemp - 8.4 + jitter * 0.7).toFixed(1)),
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
      : m.baseTemp + (vs.stator_temp_c - m.baseTemp) * 0.82 + (Math.random() - 0.5) * 0.8;
    const targetBearing = vs.active_fault === "bearing_degradation"
      ? Math.min(125, vs.bearing_temp_c + 3.6)
      : targetStator - 8.2 + (Math.random() - 0.5) * 0.5;
    vs.stator_temp_c = Number(targetStator.toFixed(1));
    vs.bearing_temp_c = Number(targetBearing.toFixed(1));
    m.history = [...m.history.slice(-29), { timestamp: now, temperature_c: vs.stator_temp_c, bearing_temperature_c: vs.bearing_temp_c }];
  });
}

let useCloudSimFallback = false;

async function requestJson(url, options = {}) {
  if (!useCloudSimFallback) {
    try {
      const response = await fetch(url, {
        headers: {
          Accept: "application/json",
          ...(options.body ? { "Content-Type": "application/json" } : {}),
        },
        ...options,
      });
      if (response.ok) return response.json();
      if (response.status === 404) {
        useCloudSimFallback = true;
      } else {
        const text = await response.text();
        throw new Error(`Request failed (${response.status}): ${text}`);
      }
    } catch (err) {
      useCloudSimFallback = true;
    }
  }
  return handleFallback(url, options);
}

function handleFallback(url, options) {
  if (url === "/health") {
    return { status: "ok", service: "motorguard-cloud-sim", version: "0.1.0" };
  }
  if (url.endsWith("/simulation/status")) {
    advanceLocalTick();
    return {
      running: simState.running,
      total_ticks: simState.ticks,
      readings_stored: simState.ticks * 10,
    };
  }
  if (url.endsWith("/motors")) {
    return simState.motors.map(({ history, baseTemp, baseLoad, baseRpm, idle, ...rest }) => rest);
  }
  if (url.includes("/readings")) {
    const code = decodeURIComponent(url.split("/motors/")[1].split("/")[0]);
    const motor = simState.motors.find((m) => m.motor_code === code) || simState.motors[0];
    return { readings: [...motor.history].reverse() };
  }
  if (url.endsWith("/simulation/start")) {
    simState.running = true;
    return { running: true };
  }
  if (url.endsWith("/simulation/stop")) {
    simState.running = false;
    return { running: false };
  }
  if (url.endsWith("/simulation/fault")) {
    const body = JSON.parse(options.body || "{}");
    const target = simState.motors.find((m) => m.motor_code === body.motor_id) || simState.motors[0];
    target.virtual_state.is_running = true;
    target.status = "fault";
    target.virtual_state.active_fault = body.fault_type || "cooling_fan_failure";
    target.virtual_state.cooling_efficiency = 0.35;
    target.virtual_state.load_pct = body.fault_type === "sudden_overload" ? 118 : Math.max(target.baseLoad, 78);
    target.virtual_state.speed_rpm = target.baseRpm || 1475;
    return { injected: true };
  }
  if (url.endsWith("/simulation/repair")) {
    const body = JSON.parse(options.body || "{}");
    simState.motors.forEach((m) => {
      if (!body.motor_id || m.motor_code === body.motor_id) {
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
  return {};
}

export function fetchBackendHealth() {
  return requestJson("/health");
}

export function fetchMotors() {
  return requestJson(`${API_V1}/motors`);
}

export function fetchMotorReadings(motorId, limit = 30) {
  return requestJson(`${API_V1}/motors/${encodeURIComponent(motorId)}/readings?limit=${limit}&order=desc`);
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

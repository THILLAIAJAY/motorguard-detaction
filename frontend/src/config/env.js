export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  wsUrl: import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws/telemetry",
  appTitle: import.meta.env.VITE_APP_TITLE || "MotorGuard AI — Simulation Prototype",
};

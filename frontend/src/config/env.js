export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "",
  wsUrl: import.meta.env.VITE_WS_URL || `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws/telemetry`,
  appTitle: import.meta.env.VITE_APP_TITLE || "MotorGuard AI — Simulation Prototype",
};

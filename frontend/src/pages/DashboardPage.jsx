import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { RefreshCw, Server, Thermometer } from "lucide-react";
import { StatusBadge } from "../components/common/StatusBadge";
import { fetchBackendHealth } from "../services/api";

const KPI_PLACEHOLDERS = [
  { label: "Active Virtual Motors", value: "--", hint: "Pending Virtual Motor Simulator" },
  { label: "Avg Stator Temperature", value: "-- °C", hint: "Awaiting telemetry stream" },
  { label: "Overheat Risk Score", value: "-- %", hint: "Pending ML inference pipeline" },
  { label: "Active Thermal Alerts", value: "--", hint: "Pending alert rules engine" },
];

// Empty structural sample so Recharts renders the chart frame cleanly in Stage 1.
const PLACEHOLDER_SERIES = [
  { tick: "T-4", temp: null },
  { tick: "T-3", temp: null },
  { tick: "T-2", temp: null },
  { tick: "T-1", temp: null },
  { tick: "Now", temp: null },
];

export function DashboardPage() {
  const [health, setHealth] = useState({ state: "checking", data: null, error: null });

  const loadHealth = async () => {
    setHealth({ state: "checking", data: null, error: null });
    try {
      const data = await fetchBackendHealth();
      setHealth({ state: "ok", data, error: null });
    } catch (err) {
      setHealth({ state: "error", data: null, error: err.message });
    }
  };

  useEffect(() => {
    loadHealth();
  }, []);

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-industrial-border bg-industrial-panel p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-lg bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
            <Server className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-100">
              Backend FastAPI Health Status
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              {health.state === "ok" &&
                `Connected to ${health.data.service} v${health.data.version} (${health.data.environment})`}
              {health.state === "checking" && "Checking /health endpoint..."}
              {health.state === "error" &&
                `Backend unreachable (${health.error}). Start FastAPI on port 8000 to verify.`}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {health.state === "ok" && <StatusBadge label="API Online" variant="ok" />}
          {health.state === "checking" && <StatusBadge label="Checking" variant="warn" />}
          {health.state === "error" && <StatusBadge label="API Offline" variant="error" />}

          <button
            type="button"
            onClick={loadHealth}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {KPI_PLACEHOLDERS.map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-xl border border-industrial-border bg-industrial-panel p-4"
          >
            <div className="text-xs font-medium text-slate-400">{kpi.label}</div>
            <div className="text-2xl font-bold text-slate-200 mt-2">{kpi.value}</div>
            <div className="text-[11px] text-slate-500 mt-1">{kpi.hint}</div>
          </div>
        ))}
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-industrial-border bg-industrial-panel p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Thermometer className="h-4 w-4 text-cyan-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Real-Time Motor Temperature Telemetry
              </h3>
            </div>
            <StatusBadge label="Awaiting Stage 2 Simulator" variant="neutral" />
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={PLACEHOLDER_SERIES}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                <XAxis dataKey="tick" stroke="#64748b" fontSize={12} />
                <YAxis domain={[20, 140]} stroke="#64748b" fontSize={12} unit="°C" />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="temp"
                  stroke="#22d3ee"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-industrial-border bg-industrial-panel p-5 flex flex-col justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Prevention &amp; Alert Feed
            </h3>
            <p className="text-xs text-slate-400 mt-2 leading-relaxed">
              No telemetry or thermal rules are active in Stage 1. Once the Virtual
              Motor Simulator and PostgreSQL models are confirmed in Stage 2, live
              overheating warnings and interlock actions will stream here.
            </p>
          </div>

          <div className="mt-6 rounded-lg border border-dashed border-slate-700 p-4 text-center text-xs text-slate-500">
            Alert stream placeholder (WebSocket reserved)
          </div>
        </div>
      </section>
    </div>
  );
}

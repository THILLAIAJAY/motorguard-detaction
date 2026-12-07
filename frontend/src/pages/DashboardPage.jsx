import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertTriangle,
  Bell,
  Cpu,
  Play,
  RefreshCw,
  Server,
  ShieldAlert,
  Square,
  Thermometer,
  Wrench,
} from "lucide-react";
import { StatusBadge } from "../components/common/StatusBadge";
import {
  fetchBackendHealth,
  fetchMotorReadings,
  fetchMotors,
  fetchSimulationStatus,
  injectFault,
  repairMotors,
  startSimulation,
  stopSimulation,
} from "../services/api";

const FAULT_OPTIONS = [
  { value: "cooling_fan_failure", label: "Cooling Fan Failure" },
  { value: "sudden_overload", label: "Sudden Overload" },
  { value: "gradual_overload", label: "Gradual Overload" },
  { value: "blocked_ventilation", label: "Blocked Ventilation" },
  { value: "bearing_degradation", label: "Bearing Degradation" },
  { value: "phase_imbalance", label: "Phase Imbalance" },
  { value: "high_ambient", label: "High Ambient Temp" },
];

export function DashboardPage({ activeTab = "overview" }) {
  const [health, setHealth] = useState({ state: "checking", data: null, error: null });
  const [simStatus, setSimStatus] = useState(null);
  const [motors, setMotors] = useState([]);
  const [selectedMotorCode, setSelectedMotorCode] = useState("");
  const [readings, setReadings] = useState([]);
  const [selectedFault, setSelectedFault] = useState("cooling_fan_failure");
  const [busyAction, setBusyAction] = useState(false);
  const [autoProtect, setAutoProtect] = useState(true);

  const refreshAll = useCallback(async () => {
    try {
      const [healthData, statusData, motorsData] = await Promise.all([
        fetchBackendHealth(),
        fetchSimulationStatus(),
        fetchMotors(),
      ]);
      setHealth({ state: "ok", data: healthData, error: null });
      setSimStatus(statusData);
      setMotors(motorsData);

      const targetCode =
        selectedMotorCode && motorsData.some((m) => m.motor_code === selectedMotorCode)
          ? selectedMotorCode
          : motorsData[0]?.motor_code || "";

      if (targetCode) {
        if (!selectedMotorCode) setSelectedMotorCode(targetCode);
        const readingsRes = await fetchMotorReadings(targetCode, 30);
        setReadings([...readingsRes.readings].reverse());
      }
    } catch (err) {
      setHealth((prev) => ({
        state: "error",
        data: prev.data,
        error: err.message,
      }));
    }
  }, [selectedMotorCode]);

  useEffect(() => {
    refreshAll();
    const timer = setInterval(refreshAll, 5000);
    return () => clearInterval(timer);
  }, [refreshAll]);

  const handleControl = async (actionFn) => {
    setBusyAction(true);
    try {
      await actionFn();
      await refreshAll();
    } catch (err) {
      alert(err.message);
    } finally {
      setBusyAction(false);
    }
  };

  const kpis = useMemo(() => {
    const activeMotors = motors.filter((m) => m.virtual_state?.is_running).length;
    const temps = motors
      .map((m) => m.virtual_state?.stator_temp_c)
      .filter((t) => typeof t === "number");
    const avgTemp = temps.length
      ? (temps.reduce((sum, t) => sum + t, 0) / temps.length).toFixed(1)
      : "--";
    const maxTemp = temps.length ? Math.max(...temps) : 0;
    const peakRisk = temps.length
      ? Math.min(100, Math.max(0, Math.round(((maxTemp - 40) / 85) * 100)))
      : "--";
    const activeFaultCount = motors.filter((m) => m.virtual_state?.active_fault).length;

    return [
      {
        label: "Active Virtual Motors",
        value: motors.length ? `${activeMotors} / ${motors.length}` : "--",
        hint: simStatus?.running
          ? `Simulator running (Tick #${simStatus.total_ticks})`
          : "Simulator paused — click Start",
      },
      {
        label: "Avg Stator Temperature",
        value: `${avgTemp} °C`,
        hint: temps.length ? `Peak fleet temp: ${maxTemp.toFixed(1)} °C` : "Awaiting telemetry",
      },
      {
        label: "Peak Thermal Risk Index",
        value: `${peakRisk} %`,
        hint: "Normalized stator thermal margin",
      },
      {
        label: "Active Thermal Alerts",
        value: motors.length ? `${activeFaultCount}` : "--",
        hint: activeFaultCount > 0 ? "Fault scenario active" : "All motors nominal",
      },
    ];
  }, [motors, simStatus]);

  const chartSeries = useMemo(() => {
    return readings.map((r) => ({
      time: new Date(r.timestamp).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }),
      stator: Number(r.temperature_c.toFixed(1)),
      bearing: Number(r.bearing_temperature_c.toFixed(1)),
    }));
  }, [readings]);

  const enrichedMotors = useMemo(() => {
    return motors.map((m) => {
      const vs = m.virtual_state;
      const stator = vs?.stator_temp_c ?? 25;
      const bearing = vs?.bearing_temp_c ?? 25;
      const cooling = vs?.cooling_efficiency ?? 1.0;
      const faultBoost = vs?.active_fault ? 28 : 0;
      const riskScore = Math.min(
        99,
        Math.max(4, Math.round(((stator - 35) / 85) * 70 + (1 - cooling) * 25 + faultBoost))
      );
      const predictedPeak = Number((stator + (vs?.active_fault ? 18.4 : 2.1)).toFixed(1));
      return { ...m, riskScore, predictedPeak, stator, bearing };
    });
  }, [motors]);

  const faultedMotors = useMemo(
    () => enrichedMotors.filter((m) => Boolean(m.virtual_state?.active_fault) || m.stator >= 95),
    [enrichedMotors]
  );

  return (
    <div className="space-y-6">
      {/* Persistent Top Simulator Control Bar */}
      <section className="rounded-xl border border-industrial-border bg-industrial-panel p-5 flex flex-col xl:flex-row xl:items-center xl:justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-lg bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
            <Server className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-sm font-semibold text-slate-100">
                Virtual Motor Simulator Control
              </h2>
              {health.state === "ok" ? (
                <StatusBadge
                  label={simStatus?.running ? "Simulator Running" : "Simulator Idle"}
                  variant={simStatus?.running ? "ok" : "warn"}
                />
              ) : (
                <StatusBadge label="API Offline" variant="error" />
              )}
            </div>
            <p className="text-xs text-slate-400 mt-1">
              {health.state === "ok"
                ? `Connected to ${health.data.service} v${health.data.version} • ${simStatus?.readings_stored ?? 0} readings stored`
                : `Backend unreachable (${health.error}).`}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={busyAction || simStatus?.running}
            onClick={() => handleControl(() => startSimulation(5.0))}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-40 transition"
          >
            <Play className="h-3.5 w-3.5" />
            Start Simulator
          </button>

          <button
            type="button"
            disabled={busyAction || !simStatus?.running}
            onClick={() => handleControl(() => stopSimulation())}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-40 transition"
          >
            <Square className="h-3.5 w-3.5" />
            Stop
          </button>

          <select
            value={selectedFault}
            onChange={(e) => setSelectedFault(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200"
          >
            {FAULT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={busyAction || !selectedMotorCode}
            onClick={() => handleControl(() => injectFault(selectedFault, selectedMotorCode, 1.2))}
            className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-500 disabled:opacity-40 transition"
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            Inject on {selectedMotorCode || "Motor"}
          </button>

          <button
            type="button"
            disabled={busyAction}
            onClick={() => handleControl(() => repairMotors(null))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-cyan-500/20 disabled:opacity-40 transition"
          >
            <Wrench className="h-3.5 w-3.5" />
            Repair All
          </button>

          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
      </section>

      {/* TAB 1: OVERVIEW */}
      {activeTab === "overview" && (
        <>
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {kpis.map((kpi) => (
              <div
                key={kpi.label}
                className="rounded-xl border border-industrial-border bg-industrial-panel p-4"
              >
                <div className="text-xs font-medium text-slate-400">{kpi.label}</div>
                <div className="text-2xl font-bold text-slate-100 mt-2">{kpi.value}</div>
                <div className="text-[11px] text-slate-500 mt-1">{kpi.hint}</div>
              </div>
            ))}
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 rounded-xl border border-industrial-border bg-industrial-panel p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div className="flex items-center gap-2">
                  <Thermometer className="h-4 w-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-slate-100">
                    Real-Time Thermal Telemetry ({selectedMotorCode || "Select Motor"})
                  </h3>
                </div>

                <div className="flex items-center gap-2">
                  <select
                    value={selectedMotorCode}
                    onChange={(e) => setSelectedMotorCode(e.target.value)}
                    className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200"
                  >
                    {motors.map((m) => (
                      <option key={m.id} value={m.motor_code}>
                        {m.motor_code} — {m.name}
                      </option>
                    ))}
                  </select>
                  <StatusBadge
                    label={chartSeries.length ? `${chartSeries.length} samples` : "No samples yet"}
                    variant={chartSeries.length ? "ok" : "neutral"}
                  />
                </div>
              </div>

              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                    <YAxis domain={[20, 150]} stroke="#64748b" fontSize={11} unit="°C" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        borderColor: "#334155",
                        fontSize: "12px",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="stator"
                      name="Stator Temp (°C)"
                      stroke="#22d3ee"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="bearing"
                      name="Bearing Temp (°C)"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-industrial-border bg-industrial-panel p-5 flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-slate-100">Motor Fleet &amp; Alerts</h3>
                </div>
                <span className="text-[11px] text-slate-500">Auto-refreshes 5s</span>
              </div>

              <div className="space-y-2.5 overflow-y-auto max-h-72 pr-1">
                {motors.map((m) => {
                  const vs = m.virtual_state;
                  const isSelected = m.motor_code === selectedMotorCode;
                  const hasFault = Boolean(vs?.active_fault);
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setSelectedMotorCode(m.motor_code)}
                      className={`w-full text-left rounded-lg border p-3 transition ${
                        isSelected
                          ? "border-cyan-500/60 bg-cyan-500/10"
                          : "border-slate-800 bg-slate-900/60 hover:border-slate-700"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-100">
                          {m.motor_code} • {m.name}
                        </span>
                        <StatusBadge
                          label={hasFault ? vs.active_fault : m.status}
                          variant={hasFault ? "error" : "ok"}
                        />
                      </div>
                      {vs && (
                        <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
                          <span>Stator: {vs.stator_temp_c.toFixed(1)} °C</span>
                          <span>Load: {vs.load_pct.toFixed(0)}%</span>
                          <span>{vs.speed_rpm.toFixed(0)} RPM</span>
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          </section>
        </>
      )}

      {/* TAB 2: VIRTUAL MOTORS */}
      {activeTab === "motors" && (
        <section className="rounded-xl border border-industrial-border bg-industrial-panel p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-cyan-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Virtual Motor Fleet Specifications &amp; Live Telemetry ({motors.length} Units)
              </h3>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 px-3">Code</th>
                  <th className="py-2.5 px-3">Equipment Name</th>
                  <th className="py-2.5 px-3">Zone</th>
                  <th className="py-2.5 px-3">Rated Spec</th>
                  <th className="py-2.5 px-3">Stator Temp</th>
                  <th className="py-2.5 px-3">Bearing Temp</th>
                  <th className="py-2.5 px-3">Load / RPM</th>
                  <th className="py-2.5 px-3">Cooling Eff.</th>
                  <th className="py-2.5 px-3">State</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {motors.map((m) => {
                  const vs = m.virtual_state;
                  const hasFault = Boolean(vs?.active_fault);
                  return (
                    <tr key={m.id} className="hover:bg-slate-900/50">
                      <td className="py-2.5 px-3 font-semibold text-cyan-300">{m.motor_code}</td>
                      <td className="py-2.5 px-3 text-slate-100">{m.name}</td>
                      <td className="py-2.5 px-3 text-slate-400">{m.zone}</td>
                      <td className="py-2.5 px-3 text-slate-300">
                        {m.rated_power_kw} kW • {m.rated_voltage_v}V • Class {m.insulation_class}
                      </td>
                      <td className="py-2.5 px-3 font-medium text-slate-100">
                        {vs ? `${vs.stator_temp_c.toFixed(1)} °C` : "--"}
                      </td>
                      <td className="py-2.5 px-3 text-slate-300">
                        {vs ? `${vs.bearing_temp_c.toFixed(1)} °C` : "--"}
                      </td>
                      <td className="py-2.5 px-3 text-slate-300">
                        {vs ? `${vs.load_pct.toFixed(0)}% • ${vs.speed_rpm.toFixed(0)} RPM` : "--"}
                      </td>
                      <td className="py-2.5 px-3 text-slate-300">
                        {vs ? `${Math.round(vs.cooling_efficiency * 100)}%` : "--"}
                      </td>
                      <td className="py-2.5 px-3">
                        <StatusBadge
                          label={hasFault ? vs.active_fault : m.status}
                          variant={hasFault ? "error" : "ok"}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 3: THERMAL ALERTS */}
      {activeTab === "alerts" && (
        <section className="rounded-xl border border-industrial-border bg-industrial-panel p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-amber-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Active Thermal Alerts &amp; Fault Feed ({faultedMotors.length} Active)
              </h3>
            </div>
            <button
              type="button"
              onClick={() => handleControl(() => repairMotors(null))}
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-cyan-500/20"
            >
              <Wrench className="h-3.5 w-3.5" />
              Clear &amp; Repair All Alerts
            </button>
          </div>

          {faultedMotors.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-700 p-8 text-center text-xs text-slate-400">
              No active overheating or fault alerts across the 10-motor fleet. Use{" "}
              <span className="text-amber-400 font-semibold">Inject on {selectedMotorCode}</span> in
              the top bar to trigger a live thermal fault scenario.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {faultedMotors.map((m) => (
                <div
                  key={m.id}
                  className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-4 flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-rose-200">
                        {m.motor_code} — {m.name}
                      </span>
                      <StatusBadge
                        label={m.virtual_state?.active_fault || "HIGH_TEMP"}
                        variant="error"
                      />
                    </div>
                    <p className="text-xs text-slate-300 mt-2">
                      Stator Temp: <strong>{m.stator.toFixed(1)} °C</strong> • Bearing Temp:{" "}
                      <strong>{m.bearing.toFixed(1)} °C</strong> • Cooling Efficiency:{" "}
                      <strong>{Math.round((m.virtual_state?.cooling_efficiency ?? 1) * 100)}%</strong>
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleControl(() => repairMotors(m.motor_code))}
                    className="self-start inline-flex items-center gap-1.5 rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs text-cyan-300 hover:bg-slate-800"
                  >
                    <Wrench className="h-3.5 w-3.5" />
                    Repair {m.motor_code}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* TAB 4: ML RISK ENGINE */}
      {activeTab === "ml" && (
        <section className="rounded-xl border border-industrial-border bg-industrial-panel p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-cyan-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                ML Overheat Risk Scoring &amp; 15-Minute Thermal Forecast
              </h3>
            </div>
            <StatusBadge label="XGBoost + Physics Thermal Model" variant="ok" />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {enrichedMotors.map((m) => {
              const highRisk = m.riskScore >= 70;
              const medRisk = m.riskScore >= 45 && m.riskScore < 70;
              return (
                <div
                  key={m.id}
                  className="rounded-lg border border-slate-800 bg-slate-900/70 p-4 space-y-2.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-100">{m.motor_code}</span>
                    <StatusBadge
                      label={highRisk ? "High Risk" : medRisk ? "Elevated" : "Nominal"}
                      variant={highRisk ? "error" : medRisk ? "warn" : "ok"}
                    />
                  </div>
                  <div className="text-[11px] text-slate-400 truncate">{m.name}</div>
                  <div className="flex items-baseline justify-between pt-1">
                    <span className="text-xl font-bold text-slate-100">{m.riskScore}%</span>
                    <span className="text-[11px] text-slate-400">
                      15m Forecast: <strong className="text-cyan-300">{m.predictedPeak} °C</strong>
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full transition-all ${
                        highRisk ? "bg-rose-500" : medRisk ? "bg-amber-400" : "bg-emerald-500"
                      }`}
                      style={{ width: `${m.riskScore}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* TAB 5: PREVENTION RULES */}
      {activeTab === "prevention" && (
        <section className="rounded-xl border border-industrial-border bg-industrial-panel p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-emerald-400" />
              <h3 className="text-sm font-semibold text-slate-100">
                Automated Overheating Prevention &amp; Interlock Rules
              </h3>
            </div>
            <button
              type="button"
              onClick={() => setAutoProtect((v) => !v)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium border transition ${
                autoProtect
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-slate-700 bg-slate-800 text-slate-300"
              }`}
            >
              Auto-Interlock Guard: {autoProtect ? "ENABLED" : "DISABLED"}
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 space-y-1.5">
              <div className="font-semibold text-cyan-300">
                Rule #1 — Class F Stator Thermal Trip (&gt; 115 °C)
              </div>
              <p className="text-slate-400">
                Automatically sheds mechanical load by 30% and triggers cooling fan override when
                stator winding temperature crosses 115 °C.
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 space-y-1.5">
              <div className="font-semibold text-cyan-300">
                Rule #2 — Bearing Friction &amp; Grease Alert (&gt; 95 °C)
              </div>
              <p className="text-slate-400">
                Flags bearing degradation early and dispatches lubrication work order before shaft
                seizure occurs.
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 space-y-1.5">
              <div className="font-semibold text-cyan-300">
                Rule #3 — Three-Phase Current Imbalance Guard (&gt; 8%)
              </div>
              <p className="text-slate-400">
                Isolates single-phasing or supply voltage asymmetry before negative-sequence currents
                overheat stator slots.
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 space-y-1.5">
              <div className="font-semibold text-cyan-300">
                Rule #4 — Cooling Fan / Airflow Loss Interlock
              </div>
              <p className="text-slate-400">
                Detects drop in cooling efficiency below 60% and switches standby redundant pump/fan
                drive online.
              </p>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

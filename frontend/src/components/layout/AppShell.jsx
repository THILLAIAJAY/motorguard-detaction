import { Activity, Bell, Cpu, Gauge, ShieldAlert } from "lucide-react";
import { env } from "../../config/env";
import { StatusBadge } from "../common/StatusBadge";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: Gauge, active: true },
  { id: "motors", label: "Virtual Motors", icon: Cpu, active: false },
  { id: "alerts", label: "Thermal Alerts", icon: Bell, active: false },
  { id: "ml", label: "ML Risk Engine", icon: Activity, active: false },
  { id: "prevention", label: "Prevention Rules", icon: ShieldAlert, active: false },
];

export function AppShell({ children }) {
  return (
    <div className="min-h-screen bg-industrial-bg text-slate-100 flex">
      <aside className="hidden md:flex md:w-64 md:flex-col border-r border-industrial-border bg-industrial-panel">
        <div className="px-5 py-4 border-b border-industrial-border">
          <div className="text-sm font-semibold tracking-wide text-cyan-400 uppercase">
            MotorGuard AI
          </div>
          <div className="text-xs text-slate-400 mt-0.5">
            Software Simulation Prototype
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.id}
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${
                  item.active
                    ? "bg-cyan-500/10 text-cyan-300 border border-cyan-500/20"
                    : "text-slate-400 opacity-70"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {!item.active && (
                  <span className="text-[10px] uppercase tracking-wider text-slate-500">
                    Soon
                  </span>
                )}
              </div>
            );
          })}
        </nav>

        <div className="p-4 border-t border-industrial-border text-xs text-slate-400">
          <div>Mode: Software-Only Simulator</div>
          <div className="mt-1 text-slate-500">Stage 1 Foundation</div>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-industrial-border bg-industrial-panel/80 backdrop-blur px-6 flex items-center justify-between">
          <h1 className="text-sm sm:text-base font-semibold text-slate-100 truncate">
            {env.appTitle}
          </h1>
          <div className="flex items-center gap-3">
            <StatusBadge label="Simulation: Pending Stage 2" variant="warn" />
            <StatusBadge label="Role: Guest (Auth Stage 3)" variant="neutral" />
          </div>
        </header>

        <main className="flex-1 p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}

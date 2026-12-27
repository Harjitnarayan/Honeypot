import {
  Activity,
  Briefcase,
  CheckSquare,
  FileText,
  GitCompare,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  OctagonAlert,
  PlugZap,
  ShieldCheck,
  UserSearch,
  Wifi,
  WifiOff,
} from "lucide-react";
import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import type { User } from "../types";

interface LayoutProps {
  user: User;
  wsConnected: boolean;
  killSwitchActive: boolean;
  onToggleKillSwitch: () => void;
  onLogout: () => void;
  children: ReactNode;
}

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/cases", label: "Cases", icon: Briefcase },
  { to: "/approvals", label: "Approvals", icon: CheckSquare },
  { to: "/connectors", label: "Connectors", icon: PlugZap },
  { to: "/audit", label: "Audit Log", icon: ShieldCheck },
  { to: "/conversations", label: "Conversations", icon: MessageSquare, tag: "P2" },
  { to: "/correlations", label: "Correlations", icon: GitCompare, tag: "P4" },
  { to: "/profiles", label: "Profiles", icon: UserSearch, tag: "P6" },
  { to: "/exports", label: "Exports", icon: FileText, tag: "P6" },
];

export function Layout({
  user,
  wsConnected,
  killSwitchActive,
  onToggleKillSwitch,
  onLogout,
  children,
}: LayoutProps) {
  return (
    <div className="min-h-screen flex bg-white text-ink">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 bg-navy text-white flex flex-col justify-between p-4">
        <div>
          <div className="flex items-center gap-3 px-2 py-3 mb-6">
            <div className="h-9 w-9 rounded-full bg-brand-gradient flex items-center justify-center shrink-0">
              <Activity className="h-5 w-5 text-white" />
            </div>
            <div className="leading-tight">
              <p className="text-sm font-bold tracking-tight">TN Police</p>
              <p className="text-xs text-white/75">Honeypot Command</p>
            </div>
          </div>

          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-full px-4 py-2.5 text-sm font-medium transition ${
                      isActive
                        ? "bg-royal text-white"
                        : "text-white/80 hover:bg-white/10 hover:text-white"
                    }`
                  }
                >
                  <span className="flex items-center gap-3">
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </span>
                  {item.tag && (
                    <span className="font-mono text-[10px] rounded-full bg-white/15 px-2 py-0.5 text-white/90">
                      {item.tag}
                    </span>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-white/15 pt-4 px-2 space-y-3">
          <div>
            <p className="text-xs font-semibold truncate">{user.full_name}</p>
            <p className="font-mono text-[11px] text-white/70 truncate">{user.role.toUpperCase()}</p>
          </div>
          <button
            type="button"
            onClick={onLogout}
            className="w-full flex items-center justify-center gap-2 rounded-full border border-white/25 px-4 py-2 text-xs font-semibold text-white hover:bg-white/10 transition"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-ink/10 bg-white px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="font-mono text-xs rounded-full bg-navy text-white px-3 py-1">
              PHASE 1 FOUNDATION
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold border ${
                wsConnected
                  ? "border-royal text-royal bg-white"
                  : "border-ink/25 text-ink/70 bg-white"
              }`}
            >
              {wsConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              {wsConnected ? "Live WS Connected" : "WS Disconnected"}
            </span>
          </div>

          <button
            type="button"
            onClick={onToggleKillSwitch}
            className={`inline-flex items-center gap-2 rounded-full px-5 py-2 text-xs font-bold uppercase tracking-wider transition ${
              killSwitchActive
                ? "bg-danger text-white ring-4 ring-danger/25"
                : "bg-danger text-white hover:opacity-90"
            }`}
          >
            <OctagonAlert className="h-4 w-4" />
            {killSwitchActive ? "Kill Switch ENGAGED — Release" : "Global Kill Switch"}
          </button>
        </header>

        {killSwitchActive && (
          <div className="bg-danger text-white px-6 py-2.5 text-sm font-semibold flex items-center gap-2">
            <OctagonAlert className="h-4 w-4 shrink-0" />
            All automated agent engagement is halted globally. Queued outbound replies are blocked.
          </div>
        )}

        <main className="flex-1 p-6 overflow-y-auto bg-white">{children}</main>
      </div>
    </div>
  );
}

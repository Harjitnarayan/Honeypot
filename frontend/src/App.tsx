import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api, getStoredToken, setStoredToken } from "./api/client";
import { useLiveEvents } from "./api/useLiveEvents";
import { Layout } from "./components/Layout";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { AuditLogPage } from "./pages/AuditLogPage";
import { CasesPage } from "./pages/CasesPage";
import { ConnectorsPage } from "./pages/ConnectorsPage";
import { ConversationsPage } from "./pages/ConversationsPage";
import { CorrelationsPage } from "./pages/CorrelationsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ExportsPage } from "./pages/ExportsPage";
import { LoginPage } from "./pages/LoginPage";
import { ProfilesPage } from "./pages/ProfilesPage";
import type {
  Approval,
  AuditEntry,
  AuditVerifyResult,
  CaseItem,
  ConnectorInfo,
  User,
} from "./types";

function AuthenticatedApp({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [connectors, setConnectors] = useState<ConnectorInfo[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [auditVerify, setAuditVerify] = useState<AuditVerifyResult | null>(null);
  const [killSwitch, setKillSwitch] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      const [c, p, conn, ctrl] = await Promise.all([
        api.listCases(),
        api.listPendingApprovals(),
        api.listConnectors(),
        api.getControlStatus(),
      ]);
      setCases(c);
      setApprovals(p);
      setConnectors(conn);
      setKillSwitch(ctrl.global_kill_switch);

      if (user.role === "admin" || user.role === "investigator" || user.role === "auditor") {
        const [logs, verify] = await Promise.all([api.listAuditLogs(100), api.verifyAuditChain()]);
        setAuditLogs(logs);
        setAuditVerify(verify);
      }
    } catch {
      // Keep UI responsive; errors surface on direct actions
    }
  }, [user.role]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleWsEvent = useCallback(() => {
    void loadAll();
  }, [loadAll]);

  const { connected } = useLiveEvents(handleWsEvent);

  async function handleToggleKillSwitch() {
    const next = !killSwitch;
    try {
      const res = await api.toggleKillSwitch(
        next,
        next ? "Operator engaged global kill switch from header" : "Operator released global kill switch"
      );
      setKillSwitch(res.global_kill_switch);
      await loadAll();
    } catch {
      // role may be restricted
    }
  }

  return (
    <Layout
      user={user}
      wsConnected={connected}
      killSwitchActive={killSwitch}
      onToggleKillSwitch={handleToggleKillSwitch}
      onLogout={onLogout}
    >
      <Routes>
        <Route
          path="/"
          element={
            <DashboardPage
              cases={cases}
              pendingApprovals={approvals}
              connectors={connectors}
              auditVerify={auditVerify}
            />
          }
        />
        <Route
          path="/cases"
          element={<CasesPage user={user} cases={cases} onRefresh={loadAll} />}
        />
        <Route
          path="/approvals"
          element={<ApprovalsPage user={user} approvals={approvals} onRefresh={loadAll} />}
        />
        <Route path="/connectors" element={<ConnectorsPage connectors={connectors} />} />
        <Route
          path="/audit"
          element={
            <AuditLogPage
              user={user}
              logs={auditLogs}
              verify={auditVerify}
              onVerify={() => void loadAll()}
            />
          }
        />
        <Route path="/conversations" element={<ConversationsPage />} />
        <Route path="/correlations" element={<CorrelationsPage user={user} />} />
        <Route path="/profiles" element={<ProfilesPage cases={cases} />} />
        <Route path="/exports" element={<ExportsPage cases={cases} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(true);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setBooting(false));
  }, []);

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-white text-ink">
        <p className="font-mono text-sm">Loading Honeypot Command...</p>
      </div>
    );
  }

  return (
    <BrowserRouter>
      {user ? (
        <AuthenticatedApp
          user={user}
          onLogout={() => {
            setStoredToken(null);
            setUser(null);
          }}
        />
      ) : (
        <LoginPage onSuccess={(u) => setUser(u)} />
      )}
    </BrowserRouter>
  );
}

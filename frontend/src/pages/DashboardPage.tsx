import { ArrowRight, CheckSquare, PlugZap, ShieldCheck, Briefcase } from "lucide-react";
import { Link } from "react-router-dom";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";
import type { Approval, AuditVerifyResult, CaseItem, ConnectorInfo } from "../types";

interface DashboardPageProps {
  cases: CaseItem[];
  pendingApprovals: Approval[];
  connectors: ConnectorInfo[];
  auditVerify: AuditVerifyResult | null;
}

export function DashboardPage({
  cases,
  pendingApprovals,
  connectors,
  auditVerify,
}: DashboardPageProps) {
  const activeCases = cases.filter((c) => c.status === "active").length;
  const restrictedCount = connectors.filter((c) => c.status === "restricted").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Command Overview</h1>
          <p className="text-sm text-ink/70 mt-1">
            Approval-gated engagement control, evidence integrity, and honest connector telemetry.
          </p>
        </div>
        <Link
          to="/cases"
          className="inline-flex items-center gap-2 rounded-full bg-lime text-ink px-5 py-2.5 text-sm font-bold hover:opacity-90 transition"
        >
          New Case
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      {/* KPI Pills */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <PillCard>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-ink/60">Total Cases</span>
            <Briefcase className="h-4 w-4 text-royal" />
          </div>
          <p className="text-3xl font-bold mt-2">{cases.length}</p>
          <p className="text-xs text-ink/60 mt-1">{activeCases} active</p>
        </PillCard>

        <PillCard tone="navy">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-white/70">Pending Approvals</span>
            <CheckSquare className="h-4 w-4 text-lime" />
          </div>
          <p className="text-3xl font-bold mt-2">{pendingApprovals.length}</p>
          <p className="text-xs text-white/75 mt-1">Required before engagement</p>
        </PillCard>

        <PillCard>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-ink/60">Connectors</span>
            <PlugZap className="h-4 w-4 text-royal" />
          </div>
          <p className="text-3xl font-bold mt-2">{connectors.length}</p>
          <p className="text-xs text-ink/60 mt-1">{restrictedCount} restricted by platform API</p>
        </PillCard>

        <PillCard>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-ink/60">Audit Chain</span>
            <ShieldCheck className="h-4 w-4 text-royal" />
          </div>
          <div className="mt-2">
            {auditVerify ? (
              <StatusBadge status={auditVerify.valid ? "approved" : "error"} />
            ) : (
              <StatusBadge status="pending" />
            )}
          </div>
          <p className="text-xs text-ink/60 mt-2">
            {auditVerify ? `${auditVerify.total_entries} hash-chained entries` : "Awaiting check"}
          </p>
        </PillCard>
      </div>

      {/* Recent Cases + Connector Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <PillCard>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold">Recent Cases</h2>
            <Link to="/cases" className="text-xs font-semibold text-royal hover:underline">
              View all
            </Link>
          </div>
          {cases.length === 0 ? (
            <p className="text-sm text-ink/60 py-6 text-center">
              No cases yet. Create a case to request engagement approval.
            </p>
          ) : (
            <div className="space-y-3">
              {cases.slice(0, 5).map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between gap-3 rounded-2xl border border-ink/10 px-4 py-3"
                >
                  <div className="min-w-0">
                    <MonoText className="text-ink/60">{c.case_number}</MonoText>
                    <p className="text-sm font-semibold truncate">{c.title}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <StatusBadge status={c.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </PillCard>

        <PillCard>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold">Connector Readiness</h2>
            <Link to="/connectors" className="text-xs font-semibold text-royal hover:underline">
              Details
            </Link>
          </div>
          <div className="space-y-3">
            {connectors.map((conn) => (
              <div
                key={conn.platform}
                className="flex items-center justify-between gap-3 rounded-2xl border border-ink/10 px-4 py-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-semibold">{conn.display_name}</p>
                  <MonoText className="text-ink/60">Phase {conn.phase}</MonoText>
                </div>
                <StatusBadge status={conn.status} />
              </div>
            ))}
          </div>
        </PillCard>
      </div>
    </div>
  );
}

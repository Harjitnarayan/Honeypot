import { RefreshCw, ShieldCheck } from "lucide-react";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";
import type { AuditEntry, AuditVerifyResult, User } from "../types";

interface AuditLogPageProps {
  user: User;
  logs: AuditEntry[];
  verify: AuditVerifyResult | null;
  onVerify: () => void;
}

export function AuditLogPage({ user, logs, verify, onVerify }: AuditLogPageProps) {
  const canView = user.role === "admin" || user.role === "investigator" || user.role === "auditor";

  if (!canView) {
    return (
      <PillCard>
        <p className="text-sm font-semibold">
          Access restricted: Audit logs require admin, investigator, or auditor role.
        </p>
      </PillCard>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Hash-Chained Audit Log</h1>
          <p className="text-sm text-ink/70 mt-1">
            Append-only log protected by PostgreSQL triggers and SHA-256 chain verification.
          </p>
        </div>
        <button
          type="button"
          onClick={onVerify}
          className="inline-flex items-center gap-2 rounded-full bg-royal text-white px-5 py-2.5 text-sm font-semibold hover:opacity-90"
        >
          <RefreshCw className="h-4 w-4" />
          Verify Chain Integrity
        </button>
      </div>

      {verify && (
        <PillCard tone={verify.valid ? "navy" : "ink"}>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <ShieldCheck className={`h-6 w-6 ${verify.valid ? "text-lime" : "text-danger"}`} />
              <div>
                <p className="text-sm font-bold">
                  {verify.valid ? "Audit Chain Intact" : "TAMPERING DETECTED"}
                </p>
                <p className="text-xs text-white/75">
                  {verify.valid
                    ? `All ${verify.total_entries} entries verified from genesis hash.`
                    : `Broken at entry #${verify.broken_at_id}: ${verify.reason}`}
                </p>
              </div>
            </div>
            <StatusBadge status={verify.valid ? "approved" : "error"} />
          </div>
        </PillCard>
      )}

      <PillCard className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-ink/15 text-xs uppercase text-ink/60">
              <th className="py-2 pr-4">ID</th>
              <th className="py-2 pr-4">Timestamp</th>
              <th className="py-2 pr-4">Action</th>
              <th className="py-2 pr-4">Actor Role</th>
              <th className="py-2 pr-4">Entity</th>
              <th className="py-2">Entry Hash</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink/10 text-sm">
            {logs.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-ink/60">
                  No audit entries recorded yet.
                </td>
              </tr>
            ) : (
              logs.map((row) => (
                <tr key={row.id}>
                  <td className="py-3 pr-4">
                    <MonoText>#{row.id}</MonoText>
                  </td>
                  <td className="py-3 pr-4 whitespace-nowrap">
                    <MonoText>{new Date(row.timestamp).toISOString()}</MonoText>
                  </td>
                  <td className="py-3 pr-4 font-semibold">{row.action}</td>
                  <td className="py-3 pr-4">
                    <MonoText>{row.actor_role}</MonoText>
                  </td>
                  <td className="py-3 pr-4">
                    <MonoText>
                      {row.entity_type}:{row.entity_id.slice(0, 12)}
                    </MonoText>
                  </td>
                  <td className="py-3">
                    <MonoText className="text-ink/70">{row.entry_hash.slice(0, 18)}...</MonoText>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </PillCard>
    </div>
  );
}

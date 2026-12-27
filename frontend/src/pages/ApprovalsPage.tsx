import { CheckCircle2, XCircle } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";
import type { Approval, User } from "../types";

interface ApprovalsPageProps {
  user: User;
  approvals: Approval[];
  onRefresh: () => void;
}

export function ApprovalsPage({ user, approvals, onRefresh }: ApprovalsPageProps) {
  const canDecide = user.role === "admin" || user.role === "investigator";
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  async function decide(
    approval: Approval,
    decision: "approved" | "rejected" | "revoked"
  ) {
    setError("");
    try {
      await api.decideApproval(approval.case_id, approval.id, {
        decision,
        decision_notes: notes[approval.id] || "",
      });
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record decision");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Engagement Approvals</h1>
        <p className="text-sm text-ink/70 mt-1">
          Safety rule: no honeypot engagement can enter Auto mode without investigator approval of
          accounts, objective, and scope.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl bg-danger text-white px-4 py-3 text-sm font-semibold">
          {error}
        </div>
      )}

      {approvals.length === 0 ? (
        <PillCard>
          <p className="text-sm text-ink/60 text-center py-8">
            No pending engagement approvals right now.
          </p>
        </PillCard>
      ) : (
        <div className="space-y-4">
          {approvals.map((a) => (
            <PillCard key={a.id}>
              <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <StatusBadge status={a.status} />
                    <MonoText className="text-ink/60">ID: {a.id}</MonoText>
                  </div>
                  <p className="text-sm font-bold mt-2">Objective</p>
                  <p className="text-sm text-ink/80">{a.objective}</p>
                  <p className="text-sm font-bold mt-3">Scope Summary</p>
                  <p className="text-sm text-ink/80">{a.scope_summary}</p>
                </div>
                <MonoText className="text-ink/60">{new Date(a.created_at).toISOString()}</MonoText>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
                <div className="rounded-2xl border border-ink/10 p-3">
                  <p className="text-xs font-semibold uppercase text-ink/60">Approved Accounts</p>
                  <MonoText className="block mt-1">
                    {a.approved_account_ids.join(", ") || "None"}
                  </MonoText>
                </div>
                <div className="rounded-2xl border border-ink/10 p-3">
                  <p className="text-xs font-semibold uppercase text-ink/60">Target Identifiers</p>
                  <MonoText className="block mt-1">
                    {a.approved_target_identifiers.join(", ") || "None specified"}
                  </MonoText>
                </div>
              </div>

              {canDecide && (
                <div className="flex flex-wrap items-center gap-3 pt-3 border-t border-ink/10">
                  <input
                    value={notes[a.id] || ""}
                    onChange={(e) => setNotes((prev) => ({ ...prev, [a.id]: e.target.value }))}
                    placeholder="Decision rationale / conditions..."
                    className="flex-1 min-w-[220px] rounded-full border border-ink/25 px-4 py-2 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => decide(a, "approved")}
                    className="inline-flex items-center gap-1.5 rounded-full bg-royal text-white px-5 py-2 text-xs font-bold hover:opacity-90"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Approve Scope
                  </button>
                  <button
                    type="button"
                    onClick={() => decide(a, "rejected")}
                    className="inline-flex items-center gap-1.5 rounded-full bg-danger text-white px-5 py-2 text-xs font-bold hover:opacity-90"
                  >
                    <XCircle className="h-4 w-4" />
                    Reject
                  </button>
                </div>
              )}
            </PillCard>
          ))}
        </div>
      )}
    </div>
  );
}

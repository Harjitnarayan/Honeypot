import { PauseCircle, PlayCircle, Plus, Send, ShieldAlert, UserCheck } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api } from "../api/client";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";
import type { CaseItem, User } from "../types";

interface CasesPageProps {
  user: User;
  cases: CaseItem[];
  onRefresh: () => void;
}

export function CasesPage({ user, cases, onRefresh }: CasesPageProps) {
  const canManage = user.role === "admin" || user.role === "investigator";
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [fraudCategory, setFraudCategory] = useState("upi_fraud");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Approval request inline form state
  const [activeApprovalCaseId, setActiveApprovalCaseId] = useState<string | null>(null);
  const [objective, setObjective] = useState("");
  const [scopeSummary, setScopeSummary] = useState("");
  const [accountIds, setAccountIds] = useState("tg_test_bot_01");
  const [targets, setTargets] = useState("");

  async function handleCreateCase(e: FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      await api.createCase({ title, description, fraud_category: fraudCategory });
      setTitle("");
      setDescription("");
      setNotice("Case created in draft mode. Request investigator approval before any engagement.");
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create case");
    }
  }

  async function handleRequestApproval(e: FormEvent, caseId: string) {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      await api.requestApproval(caseId, {
        objective,
        scope_summary: scopeSummary,
        approved_account_ids: accountIds
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        approved_target_identifiers: targets
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setActiveApprovalCaseId(null);
      setObjective("");
      setScopeSummary("");
      setTargets("");
      setNotice("Engagement approval submitted and logged to audit chain.");
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit approval");
    }
  }

  async function handleModeChange(
    caseId: string,
    mode: "auto" | "paused" | "human_takeover" | "killed"
  ) {
    setError("");
    setNotice("");
    try {
      await api.setCaseMode(caseId, mode, `Operator switched mode to ${mode}`);
      setNotice(`Case mode updated to ${mode}.`);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Mode update blocked");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Cases & Control</h1>
        <p className="text-sm text-ink/70 mt-1">
          Create cases, submit scope approvals, and enforce instant pause, takeover, or kill controls.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl bg-danger text-white px-4 py-3 text-sm font-semibold">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-2xl bg-lime text-ink px-4 py-3 text-sm font-semibold">
          {notice}
        </div>
      )}

      {canManage && (
        <PillCard>
          <h2 className="text-lg font-bold mb-4 flex items-center gap-2">
            <Plus className="h-5 w-5 text-royal" />
            Create New Case
          </h2>
          <form onSubmit={handleCreateCase} className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Case title (e.g. Fake UPI Store Probe)"
              className="rounded-full border border-ink/25 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-royal"
            />
            <select
              value={fraudCategory}
              onChange={(e) => setFraudCategory(e.target.value)}
              className="rounded-full border border-ink/25 px-4 py-2.5 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-royal"
            >
              <option value="upi_fraud">UPI Fraud</option>
              <option value="fake_marketplace">Fake Marketplace</option>
              <option value="job_scam">Job / Task Scam</option>
              <option value="crypto_scam">Crypto Investment Scam</option>
              <option value="impersonation">Impersonation</option>
              <option value="unclassified">Unclassified</option>
            </select>
            <button
              type="submit"
              className="rounded-full bg-royal text-white font-semibold text-sm px-6 py-2.5 hover:opacity-90 transition"
            >
              Create Case
            </button>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Brief case summary and consenting test context..."
              rows={2}
              className="md:col-span-3 rounded-2xl border border-ink/25 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-royal"
            />
          </form>
        </PillCard>
      )}

      <div className="space-y-4">
        {cases.length === 0 ? (
          <PillCard>
            <p className="text-sm text-ink/60 text-center py-6">No cases created yet.</p>
          </PillCard>
        ) : (
          cases.map((c) => (
            <PillCard key={c.id}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <MonoText className="rounded-full bg-navy text-white px-2.5 py-0.5">
                      {c.case_number}
                    </MonoText>
                    <StatusBadge status={c.status} />
                    <StatusBadge status={c.control_mode} />
                  </div>
                  <h3 className="text-lg font-bold pt-1">{c.title}</h3>
                  <p className="text-sm text-ink/75">{c.description || "No description provided."}</p>
                  <MonoText className="text-ink/55 block">
                    Category: {c.fraud_category} · Created: {new Date(c.created_at).toISOString()}
                  </MonoText>
                </div>

                {canManage && (
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setActiveApprovalCaseId(activeApprovalCaseId === c.id ? null : c.id)
                      }
                      className="inline-flex items-center gap-1.5 rounded-full bg-lime text-ink px-4 py-2 text-xs font-bold hover:opacity-90"
                    >
                      <Send className="h-3.5 w-3.5" />
                      Request Approval
                    </button>
                    <button
                      type="button"
                      onClick={() => handleModeChange(c.id, "auto")}
                      className="inline-flex items-center gap-1.5 rounded-full bg-royal text-white px-3.5 py-2 text-xs font-semibold hover:opacity-90"
                    >
                      <PlayCircle className="h-3.5 w-3.5" />
                      Auto
                    </button>
                    <button
                      type="button"
                      onClick={() => handleModeChange(c.id, "paused")}
                      className="inline-flex items-center gap-1.5 rounded-full border border-navy text-navy px-3.5 py-2 text-xs font-semibold hover:bg-navy/5"
                    >
                      <PauseCircle className="h-3.5 w-3.5" />
                      Pause
                    </button>
                    <button
                      type="button"
                      onClick={() => handleModeChange(c.id, "human_takeover")}
                      className="inline-flex items-center gap-1.5 rounded-full bg-navy text-white px-3.5 py-2 text-xs font-semibold hover:opacity-90"
                    >
                      <UserCheck className="h-3.5 w-3.5" />
                      Takeover
                    </button>
                    <button
                      type="button"
                      onClick={() => handleModeChange(c.id, "killed")}
                      className="inline-flex items-center gap-1.5 rounded-full bg-danger text-white px-3.5 py-2 text-xs font-semibold hover:opacity-90"
                    >
                      <ShieldAlert className="h-3.5 w-3.5" />
                      Kill
                    </button>
                  </div>
                )}
              </div>

              {activeApprovalCaseId === c.id && (
                <form
                  onSubmit={(e) => handleRequestApproval(e, c.id)}
                  className="mt-5 pt-5 border-t border-ink/10 grid grid-cols-1 md:grid-cols-2 gap-3"
                >
                  <input
                    required
                    minLength={10}
                    value={objective}
                    onChange={(e) => setObjective(e.target.value)}
                    placeholder="Engagement objective (min 10 chars)"
                    className="rounded-full border border-ink/25 px-4 py-2 text-sm"
                  />
                  <input
                    required
                    minLength={10}
                    value={scopeSummary}
                    onChange={(e) => setScopeSummary(e.target.value)}
                    placeholder="Scope & safety limits (min 10 chars)"
                    className="rounded-full border border-ink/25 px-4 py-2 text-sm"
                  />
                  <input
                    required
                    value={accountIds}
                    onChange={(e) => setAccountIds(e.target.value)}
                    placeholder="Approved account IDs (comma separated)"
                    className="rounded-full border border-ink/25 px-4 py-2 text-sm font-mono"
                  />
                  <input
                    value={targets}
                    onChange={(e) => setTargets(e.target.value)}
                    placeholder="Approved test target handles/numbers (comma separated)"
                    className="rounded-full border border-ink/25 px-4 py-2 text-sm font-mono"
                  />
                  <div className="md:col-span-2 flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setActiveApprovalCaseId(null)}
                      className="rounded-full border border-ink/25 px-4 py-2 text-xs font-semibold"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="rounded-full bg-royal text-white px-5 py-2 text-xs font-semibold"
                    >
                      Submit Approval Request
                    </button>
                  </div>
                </form>
              )}
            </PillCard>
          ))
        )}
      </div>
    </div>
  );
}

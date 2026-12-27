import { CheckCircle2, GitCompare, RefreshCw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";
import type { User } from "../types";

export function CorrelationsPage({ user }: { user: User }) {
  const canDecide = user.role === "admin" || user.role === "investigator";
  const [indicators, setIndicators] = useState<any[]>([]);
  const [matches, setMatches] = useState<any[]>([]);
  const [links, setLinks] = useState<any[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [inds, m, l] = await Promise.all([
        api.listIndicators(),
        api.listMatches(),
        api.listLinkCandidates(),
      ]);
      setIndicators(inds);
      setMatches(m);
      setLinks(l);
    } catch {
      // backend may be offline
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleScan() {
    setError("");
    setNotice("");
    try {
      const res = await api.runCorrelationScan();
      setNotice(
        `Scan complete: ${res.exact_matches} exact, ${res.fuzzy_matches} fuzzy matches, ${res.new_link_candidates} new link candidates.`
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scan failed");
    }
  }

  async function handleDecision(linkId: string, decision: "approved" | "rejected") {
    setError("");
    try {
      await api.decideAccountLink(linkId, decision, `Investigator marked ${decision}`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Indicators & Correlations</h1>
          <p className="text-sm text-ink/70 mt-1">
            Every indicator links to its append-only source message. Exact and fuzzy matches are
            separated and identities are never auto-merged.
          </p>
        </div>
        <button
          type="button"
          onClick={handleScan}
          className="inline-flex items-center gap-2 rounded-full bg-royal text-white px-5 py-2.5 text-sm font-semibold hover:opacity-90"
        >
          <RefreshCw className="h-4 w-4" />
          Run Correlation Scan
        </button>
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

      {/* Account Link Candidates */}
      <PillCard className="space-y-4">
        <h2 className="text-lg font-bold flex items-center gap-2">
          <GitCompare className="h-5 w-5 text-royal" />
          Account Link Candidates (Manual Review Required)
        </h2>
        {links.length === 0 ? (
          <p className="text-sm text-ink/60 py-4 text-center">No proposed account links yet.</p>
        ) : (
          links.map((lk) => (
            <div
              key={lk.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-ink/15 px-4 py-3"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <StatusBadge status={lk.status} />
                  <MonoText className="text-ink/60">
                    {lk.match_basis?.length || 0} matching indicator(s)
                  </MonoText>
                </div>
                <MonoText className="block text-ink/80">
                  convA={lk.conversation_a_id.slice(0, 8)} ↔ convB={lk.conversation_b_id.slice(0, 8)}
                </MonoText>
              </div>
              {canDecide && lk.status === "pending" && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => handleDecision(lk.id, "approved")}
                    className="inline-flex items-center gap-1.5 rounded-full bg-royal text-white px-4 py-1.5 text-xs font-bold"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Approve Link
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDecision(lk.id, "rejected")}
                    className="inline-flex items-center gap-1.5 rounded-full bg-danger text-white px-4 py-1.5 text-xs font-bold"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    Reject
                  </button>
                </div>
              )}
            </div>
          ))
        )}
      </PillCard>

      {/* Exact vs Fuzzy Matches */}
      <PillCard className="space-y-3 overflow-x-auto">
        <h2 className="text-lg font-bold">Correlation Matches (Exact vs Fuzzy)</h2>
        {matches.length === 0 ? (
          <p className="text-sm text-ink/60 py-4 text-center">No matches detected yet.</p>
        ) : (
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-ink/15 text-xs uppercase text-ink/60">
                <th className="py-2 pr-4">Match Type</th>
                <th className="py-2 pr-4">Indicator Type</th>
                <th className="py-2 pr-4">Score</th>
                <th className="py-2 pr-4">Scope</th>
                <th className="py-2">Rationale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink/10">
              {matches.map((m) => (
                <tr key={m.id}>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`inline-flex rounded-full px-3 py-0.5 text-xs font-bold ${
                        m.match_type === "exact"
                          ? "bg-lime text-ink"
                          : "bg-navy text-white"
                      }`}
                    >
                      {m.match_type.toUpperCase()}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4">
                    <MonoText>{m.indicator_type}</MonoText>
                  </td>
                  <td className="py-2.5 pr-4">
                    <MonoText>{Number(m.similarity_score).toFixed(2)}</MonoText>
                  </td>
                  <td className="py-2.5 pr-4">
                    <MonoText>
                      {m.cross_platform ? "cross-platform" : "same-platform"} ·{" "}
                      {m.cross_case ? "cross-case" : "same-case"}
                    </MonoText>
                  </td>
                  <td className="py-2.5 text-ink/80">{m.rationale}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </PillCard>

      {/* Extracted Indicators */}
      <PillCard className="space-y-3 overflow-x-auto">
        <h2 className="text-lg font-bold">Extracted Indicators</h2>
        {indicators.length === 0 ? (
          <p className="text-sm text-ink/60 py-4 text-center">No extracted indicators yet.</p>
        ) : (
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-ink/15 text-xs uppercase text-ink/60">
                <th className="py-2 pr-4">Type</th>
                <th className="py-2 pr-4">Value</th>
                <th className="py-2 pr-4">Tag</th>
                <th className="py-2 pr-4">Method</th>
                <th className="py-2">Source Message ID</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink/10">
              {indicators.map((i) => (
                <tr key={i.id}>
                  <td className="py-2.5 pr-4">
                    <MonoText>{i.indicator_type}</MonoText>
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs">{i.normalized_value}</td>
                  <td className="py-2.5 pr-4">
                    <span className="rounded-full border border-ink/25 px-2.5 py-0.5 text-xs font-semibold">
                      {i.evidence_tag}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4">
                    <MonoText>{i.extraction_method}</MonoText>
                  </td>
                  <td className="py-2.5">
                    <MonoText className="text-ink/65">{i.evidence_message_id.slice(0, 13)}...</MonoText>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </PillCard>
    </div>
  );
}

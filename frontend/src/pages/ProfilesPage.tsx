import { Sparkles, UserSearch } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { MonoText, PillCard } from "../components/PillCard";
import type { CaseItem } from "../types";

export function ProfilesPage({ cases }: { cases: CaseItem[] }) {
  const [profiles, setProfiles] = useState<any[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [error, setError] = useState("");

  const loadProfiles = useCallback(async () => {
    try {
      setProfiles(await api.listProfiles());
    } catch {
      // backend may be offline
    }
  }, []);

  useEffect(() => {
    void loadProfiles();
    if (!selectedCaseId && cases.length > 0) setSelectedCaseId(cases[0].id);
  }, [loadProfiles, cases, selectedCaseId]);

  async function handleGenerate() {
    if (!selectedCaseId) return;
    setError("");
    try {
      await api.generateProfile(selectedCaseId);
      await loadProfiles();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate profile");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Evidence-Linked Profiles</h1>
          <p className="text-sm text-ink/70 mt-1">
            Structured suspect summaries referencing only verified indicators and approved links.
          </p>
        </div>
        <div className="flex gap-2">
          <select
            value={selectedCaseId}
            onChange={(e) => setSelectedCaseId(e.target.value)}
            className="rounded-full border border-ink/25 bg-white px-4 py-2 text-sm"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.case_number} — {c.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleGenerate}
            disabled={!selectedCaseId}
            className="inline-flex items-center gap-2 rounded-full bg-lime text-ink px-5 py-2 text-sm font-bold disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            Generate Profile
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl bg-danger text-white px-4 py-3 text-sm font-semibold">
          {error}
        </div>
      )}

      {profiles.length === 0 ? (
        <PillCard>
          <p className="text-sm text-ink/60 py-8 text-center">No profiles generated yet.</p>
        </PillCard>
      ) : (
        <div className="space-y-4">
          {profiles.map((p) => (
            <PillCard key={p.id} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold flex items-center gap-2">
                  <UserSearch className="h-5 w-5 text-royal" />
                  {p.profile_label}
                </h2>
                <MonoText className="rounded-full bg-navy text-white px-3 py-1">
                  {p.fraud_category} · {p.generation_mode}
                </MonoText>
              </div>
              <p className="text-sm text-ink/85">{p.summary}</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
                <div className="rounded-2xl border border-ink/10 p-3">
                  <p className="text-xs font-bold uppercase text-ink/60 mb-1">Contradictions</p>
                  {p.contradictions?.length ? (
                    <ul className="list-disc pl-4 text-xs space-y-1">
                      {p.contradictions.map((c: string) => (
                        <li key={c}>{c}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-ink/60">None detected yet.</p>
                  )}
                </div>
                <div className="rounded-2xl border border-ink/10 p-3">
                  <p className="text-xs font-bold uppercase text-ink/60 mb-1">Open Questions</p>
                  <ul className="list-disc pl-4 text-xs space-y-1">
                    {(p.open_questions || []).map((q: string) => (
                      <li key={q}>{q}</li>
                    ))}
                  </ul>
                </div>
              </div>
              <MonoText className="block text-ink/60">
                Evidence refs: {p.evidence_refs?.length || 0} indicator(s) · Generated:{" "}
                {new Date(p.created_at).toISOString()}
              </MonoText>
            </PillCard>
          ))}
        </div>
      )}
    </div>
  );
}

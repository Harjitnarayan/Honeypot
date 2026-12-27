import { Download, FileText } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, getStoredToken } from "../api/client";
import { MonoText, PillCard } from "../components/PillCard";
import type { CaseItem } from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export function ExportsPage({ cases }: { cases: CaseItem[] }) {
  const [exportsList, setExportsList] = useState<any[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadExports = useCallback(async () => {
    try {
      setExportsList(await api.listExports());
    } catch {
      // backend may be offline
    }
  }, []);

  useEffect(() => {
    void loadExports();
    if (!selectedCaseId && cases.length > 0) setSelectedCaseId(cases[0].id);
  }, [loadExports, cases, selectedCaseId]);

  async function downloadExport(fmt: "pdf" | "csv" | "xlsx") {
    if (!selectedCaseId) return;
    setError("");
    setNotice("");
    try {
      const token = getStoredToken();
      const res = await fetch(`${API_BASE}/api/exports/${selectedCaseId}?fmt=${fmt}`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(`Export failed (${res.status})`);
      const hash = res.headers.get("X-Export-SHA256") || "";
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `case_export.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
      setNotice(`Exported ${fmt.toUpperCase()} — SHA-256: ${hash}`);
      await loadExports();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Evidence Exports</h1>
        <p className="text-sm text-ink/70 mt-1">
          Every PDF, CSV, and XLSX export is timestamped, SHA-256 hashed, and logged to the audit
          chain.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl bg-danger text-white px-4 py-3 text-sm font-semibold">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-2xl bg-lime text-ink px-4 py-3 text-xs font-mono font-bold break-all">
          {notice}
        </div>
      )}

      <PillCard className="flex flex-wrap items-center gap-3">
        <select
          value={selectedCaseId}
          onChange={(e) => setSelectedCaseId(e.target.value)}
          className="flex-1 min-w-[240px] rounded-full border border-ink/25 bg-white px-4 py-2.5 text-sm"
        >
          {cases.map((c) => (
            <option key={c.id} value={c.id}>
              {c.case_number} — {c.title}
            </option>
          ))}
        </select>
        {(["pdf", "csv", "xlsx"] as const).map((fmt) => (
          <button
            key={fmt}
            type="button"
            disabled={!selectedCaseId}
            onClick={() => void downloadExport(fmt)}
            className="inline-flex items-center gap-1.5 rounded-full bg-royal text-white px-5 py-2.5 text-xs font-bold uppercase disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" />
            Export {fmt}
          </button>
        ))}
      </PillCard>

      <PillCard className="space-y-3 overflow-x-auto">
        <h2 className="text-lg font-bold flex items-center gap-2">
          <FileText className="h-5 w-5 text-royal" />
          Export History & SHA-256 Hashes
        </h2>
        {exportsList.length === 0 ? (
          <p className="text-sm text-ink/60 py-6 text-center">No exports generated yet.</p>
        ) : (
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-ink/15 text-xs uppercase text-ink/60">
                <th className="py-2 pr-4">Timestamp</th>
                <th className="py-2 pr-4">Format</th>
                <th className="py-2 pr-4">Filename</th>
                <th className="py-2">SHA-256</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink/10">
              {exportsList.map((row) => (
                <tr key={row.id}>
                  <td className="py-2.5 pr-4 whitespace-nowrap">
                    <MonoText>{new Date(row.created_at).toISOString()}</MonoText>
                  </td>
                  <td className="py-2.5 pr-4 uppercase font-bold text-xs">{row.format}</td>
                  <td className="py-2.5 pr-4">
                    <MonoText>{row.filename}</MonoText>
                  </td>
                  <td className="py-2.5">
                    <MonoText className="text-ink/75">{row.sha256_hash}</MonoText>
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

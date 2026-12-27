import { AlertCircle } from "lucide-react";
import { MonoText, PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";
import type { ConnectorInfo } from "../types";

export function ConnectorsPage({ connectors }: { connectors: ConnectorInfo[] }) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Platform Connectors</h1>
        <p className="text-sm text-ink/70 mt-1">
          Honest status registry. Integrations never simulate live access — anything awaiting
          credentials, build phase, or platform approval is marked clearly.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {connectors.map((c) => (
          <PillCard key={c.platform}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold">{c.display_name}</h2>
                <MonoText className="text-ink/60">
                  platform={c.platform} · phase={c.phase} ·{" "}
                  {c.is_configured ? "credentials detected" : "no credentials"}
                </MonoText>
              </div>
              <StatusBadge status={c.status} />
            </div>

            <p className="text-sm text-ink/80 mt-3">{c.status_reason}</p>

            {c.is_simulator && (
              <div className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-lime text-ink px-3 py-1 text-xs font-bold">
                <AlertCircle className="h-3.5 w-3.5" />
                SIMULATOR ONLY
              </div>
            )}

            <div className="mt-4 pt-3 border-t border-ink/10">
              <p className="text-xs font-semibold uppercase text-ink/60 mb-2">
                Known Restrictions
              </p>
              <ul className="space-y-1 text-xs text-ink/75 list-disc pl-4">
                {c.restrictions.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </div>
          </PillCard>
        ))}
      </div>
    </div>
  );
}

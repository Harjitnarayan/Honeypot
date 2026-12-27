import { Clock } from "lucide-react";
import { PillCard } from "../components/PillCard";
import { StatusBadge } from "../components/StatusBadge";

interface UpcomingPhasePageProps {
  title: string;
  phase: number;
  summary: string;
}

export function UpcomingPhasePage({ title, phase, summary }: UpcomingPhasePageProps) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      </div>
      <PillCard>
        <div className="flex items-start gap-4">
          <div className="h-10 w-10 rounded-full bg-navy text-white flex items-center justify-center shrink-0">
            <Clock className="h-5 w-5" />
          </div>
          <div className="space-y-2">
            <StatusBadge status="pending_approval" />
            <h2 className="text-lg font-bold">Scheduled for Phase {phase}</h2>
            <p className="text-sm text-ink/75">{summary}</p>
          </div>
        </div>
      </PillCard>
    </div>
  );
}

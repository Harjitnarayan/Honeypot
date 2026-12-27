import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Lock,
  PauseCircle,
  Radio,
  ShieldAlert,
  UserCheck,
  XCircle,
} from "lucide-react";

interface StatusBadgeProps {
  status: string;
}

const STATUS_MAP: Record<
  string,
  { label: string; className: string; Icon: typeof CheckCircle2 }
> = {
  live: {
    label: "Live",
    className: "bg-royal text-white border border-royal",
    Icon: Radio,
  },
  active: {
    label: "Active",
    className: "bg-royal text-white border border-royal",
    Icon: CheckCircle2,
  },
  auto: {
    label: "Auto",
    className: "bg-royal text-white border border-royal",
    Icon: Radio,
  },
  approved: {
    label: "Approved",
    className: "bg-royal text-white border border-royal",
    Icon: CheckCircle2,
  },
  pending: {
    label: "Pending",
    className: "bg-lime text-ink border border-ink/20",
    Icon: Clock,
  },
  pending_approval: {
    label: "Pending Approval",
    className: "bg-lime text-ink border border-ink/20",
    Icon: Clock,
  },
  restricted: {
    label: "Restricted",
    className: "bg-navy text-white border border-navy",
    Icon: Lock,
  },
  paused: {
    label: "Paused",
    className: "bg-white text-navy border border-navy/40",
    Icon: PauseCircle,
  },
  human_takeover: {
    label: "Human Takeover",
    className: "bg-navy text-white border border-navy",
    Icon: UserCheck,
  },
  draft: {
    label: "Draft",
    className: "bg-white text-ink border border-ink/25",
    Icon: Clock,
  },
  closed: {
    label: "Closed",
    className: "bg-ink text-white border border-ink",
    Icon: CheckCircle2,
  },
  rejected: {
    label: "Rejected",
    className: "bg-danger text-white border border-danger",
    Icon: XCircle,
  },
  revoked: {
    label: "Revoked",
    className: "bg-danger text-white border border-danger",
    Icon: ShieldAlert,
  },
  error: {
    label: "Error",
    className: "bg-danger text-white border border-danger",
    Icon: AlertTriangle,
  },
  killed: {
    label: "Killed",
    className: "bg-danger text-white border border-danger",
    Icon: ShieldAlert,
  },
  disconnected: {
    label: "Disconnected",
    className: "bg-white text-ink border border-ink/30",
    Icon: XCircle,
  },
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const key = status.toLowerCase();
  const cfg = STATUS_MAP[key] ?? {
    label: status,
    className: "bg-white text-ink border border-ink/30",
    Icon: AlertTriangle,
  };
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold tracking-wide whitespace-nowrap ${cfg.className}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}

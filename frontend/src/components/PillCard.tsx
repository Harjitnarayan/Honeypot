import type { ReactNode } from "react";

interface PillCardProps {
  children: ReactNode;
  className?: string;
  tone?: "light" | "navy" | "ink";
}

export function PillCard({ children, className = "", tone = "light" }: PillCardProps) {
  const toneClass =
    tone === "navy"
      ? "bg-navy text-white border border-navy"
      : tone === "ink"
        ? "bg-ink text-white border border-ink"
        : "bg-white text-ink border border-ink/15";

  return (
    <div className={`rounded-3xl p-6 shadow-sm ${toneClass} ${className}`}>
      {children}
    </div>
  );
}

export function MonoText({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`font-mono text-xs tracking-tight ${className}`}>{children}</span>;
}

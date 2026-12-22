import clsx from "clsx";
import type { Severity } from "../lib/types";

export const SEVERITIES: Severity[] = ["high", "medium", "low"];
export const SEVERITY_LABEL: Record<Severity, string> = { high: "High", medium: "Medium", low: "Low" };
const SEVERITY_TEXT: Record<Severity, string> = { high: "text-high", medium: "text-medium", low: "text-low" };
export const SEVERITY_BG: Record<Severity, string> = { high: "bg-high", medium: "bg-medium", low: "bg-low" };

/** Filled, half and empty circles so severity does not rely on colour alone. */
export function SeverityIcon({ severity }: { severity: Severity }) {
  return (
    <svg viewBox="0 0 12 12" aria-hidden="true" className={clsx("size-3 shrink-0", SEVERITY_TEXT[severity])}>
      <circle cx="6" cy="6" r="4.75" fill={severity === "high" ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.5" />
      {severity === "medium" && <path d="M6 1.25a4.75 4.75 0 0 1 0 9.5z" fill="currentColor" />}
    </svg>
  );
}

export function SeverityTag({ severity }: { severity: Severity }) {
  return (
    <span className={clsx("inline-flex items-center gap-1.5 text-sm font-semibold", SEVERITY_TEXT[severity])}>
      <SeverityIcon severity={severity} />
      {SEVERITY_LABEL[severity]}
    </span>
  );
}

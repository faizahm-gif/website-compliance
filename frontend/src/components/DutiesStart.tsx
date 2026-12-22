import { DUTIES_START, formatDate } from "../lib/laws";

/** Says that the duties aren't in force yet. Shows nothing once they are. */
export default function DutiesStart() {
  if (Date.now() >= Date.parse(`${DUTIES_START}T00:00:00+05:30`)) return null;
  return (
    <p className="max-w-[62ch] border-l-2 border-ink/70 pl-4 text-[0.98rem] leading-relaxed text-ink-soft">
      The duties checked here start on <strong className="font-semibold text-ink">{formatDate(DUTIES_START)}</strong>.
      Until then, potential issues are gaps to close before that date.
    </p>
  );
}

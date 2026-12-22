import { useEffect, useState } from "react";

const START_DELAY = 600;
// Uneven gaps between keystrokes, so it reads as a person typing.
const KEY_DELAYS = [130, 95, 150, 110, 210, 100, 140, 90, 240, 120];

/**
 * Types `text` once over an empty input, then leaves it as the placeholder.
 * Must follow a `peer` input inside a relative wrapper; it hides while that input has focus.
 */
export default function TypedPlaceholder({ text }: { text: string }) {
  const [count, setCount] = useState(() =>
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ? text.length : 0,
  );

  useEffect(() => {
    if (count >= text.length) return;
    const delay = count === 0 ? START_DELAY : KEY_DELAYS[(count - 1) % KEY_DELAYS.length];
    const timer = window.setTimeout(() => setCount(count + 1), delay);
    return () => window.clearTimeout(timer);
  }, [count, text]);

  return (
    <span
      aria-hidden="true"
      className="pointer-events-none absolute top-0 left-0 whitespace-pre text-ink/25 peer-focus:hidden"
    >
      {text.slice(0, count)}
      <span className="typing-caret" data-done={count >= text.length || undefined} />
    </span>
  );
}

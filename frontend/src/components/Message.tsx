import type { ReactNode } from "react";

/** A page that has only something to say: loading, an error, or nothing here. */
export default function Message({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div role="status" className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
      <h1 className="text-[2rem] font-bold tracking-[-0.02em]">{title}</h1>
      {children && <div className="mt-2 max-w-[60ch] text-ink-soft">{children}</div>}
    </div>
  );
}

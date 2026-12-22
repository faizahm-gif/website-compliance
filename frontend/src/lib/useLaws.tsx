import { createContext, use, useEffect, useMemo, useState, type ReactNode } from "react";
import { fetchLaws } from "./api";
import { LAW_NAME } from "./laws";
import type { Clause, Law } from "./types";

interface Laws {
  status: "loading" | "ready" | "failed";
  laws: Law[];
  clause: (id: string) => Clause | undefined;
  /** How a clause is cited, such as "DPDP Act 2023, s. 6(4)". Its ID until the laws have loaded. */
  cite: (clauseId: string) => string;
}

const LawsContext = createContext<Laws | null>(null);

/** Loads the stored law texts once for the whole app. */
export function LawsProvider({ children }: { children: ReactNode }) {
  const [laws, setLaws] = useState<Law[]>([]);
  const [status, setStatus] = useState<Laws["status"]>("loading");

  useEffect(() => {
    fetchLaws().then(
      (loaded) => {
        setLaws(loaded);
        setStatus("ready");
      },
      () => setStatus("failed"),
    );
  }, []);

  const value = useMemo<Laws>(() => {
    const clauses = new Map(laws.flatMap((law) => law.clauses).map((c) => [c.id, c]));
    return {
      status,
      laws,
      clause: (id) => clauses.get(id),
      cite: (id) => {
        const clause = clauses.get(id);
        return clause ? `${LAW_NAME[clause.lawId]}, ${clause.ref}` : id;
      },
    };
  }, [laws, status]);

  return <LawsContext value={value}>{children}</LawsContext>;
}

export function useLaws(): Laws {
  const laws = use(LawsContext);
  if (!laws) throw new Error("useLaws needs a LawsProvider above it");
  return laws;
}

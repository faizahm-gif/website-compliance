import { useEffect, useState } from "react";
import { getScan, subscribe } from "./api";
import type { Scan } from "./types";

/** Current state of a scan, updated live while it runs. */
export function useScan(id: string | undefined): Scan | undefined {
  const [scan, setScan] = useState(() => (id ? getScan(id) : undefined));
  useEffect(() => {
    if (!id) return;
    setScan(getScan(id));
    return subscribe(id, setScan);
  }, [id]);
  return scan;
}

export function hostOf(url: string): string {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

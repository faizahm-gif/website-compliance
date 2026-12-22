import { useEffect, useState } from "react";
import { ApiError, fetchScan, watchScan } from "./api";
import { SAMPLE_SCAN } from "./sample";
import type { Scan } from "./types";

export type ScanState =
  | { status: "loading" }
  | { status: "missing" }
  | { status: "failed"; message: string }
  | { status: "ready"; scan: Scan; connectionLost: boolean };

/** A scan by its ID, updated live while it runs. */
export function useScan(id: string): ScanState {
  const [state, setState] = useState<ScanState>({ status: "loading" });

  useEffect(() => {
    if (id === SAMPLE_SCAN.id) {
      setState({ status: "ready", scan: SAMPLE_SCAN, connectionLost: false });
      return;
    }
    setState({ status: "loading" });
    let stopped = false;
    let stopWatching = () => {};
    const show = (scan: Scan) => setState({ status: "ready", scan, connectionLost: false });
    fetchScan(id).then(
      (scan) => {
        if (stopped) return;
        show(scan);
        if (scan.status !== "running") return;
        stopWatching = watchScan(id, show, () =>
          setState((s) => (s.status === "ready" ? { ...s, connectionLost: true } : s)),
        );
      },
      (error: ApiError) => {
        if (stopped) return;
        setState(error.status === 404 ? { status: "missing" } : { status: "failed", message: error.message });
      },
    );
    return () => {
      stopped = true;
      stopWatching();
    };
  }, [id]);

  return state;
}

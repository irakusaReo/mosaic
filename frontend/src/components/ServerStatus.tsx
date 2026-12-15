import { useEffect, useState } from "react";

import { useHealth } from "../api/hooks";
import { WAKING_THRESHOLD_MS } from "../config";
import { Button } from "./ds";

/**
 * 07: a friendly "Waking the demo server…" state when /health takes more than 3 s.
 * Copy makes no claim about durations or hosting.
 */
export function ServerStatus({ thresholdMs = WAKING_THRESHOLD_MS }: { thresholdMs?: number }) {
  const health = useHealth();
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (health.isSuccess) return;
    const t = window.setTimeout(() => {
      setSlow(true);
    }, thresholdMs);
    return () => {
      window.clearTimeout(t);
    };
  }, [health.isSuccess, thresholdMs]);

  if (health.isSuccess) return null;
  if (health.isError) {
    return (
      <div className="server-status server-status--error" role="alert">
        <span>The demo server is not responding.</span>
        <Button variant="secondary" onClick={() => void health.refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  if (!slow) return null;
  return (
    <div className="server-status" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>Waking the demo server…</span>
    </div>
  );
}

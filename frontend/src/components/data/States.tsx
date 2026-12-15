import type { ReactNode } from "react";

import { ApiError } from "../../api/client";
import { Button } from "../ds";

/** Loading, empty and error states shared by every view (07: each view has all three). */
export function Loading({ label = "Loading…", height }: { label?: string; height?: number }) {
  return (
    <div className="state state--loading" aria-busy="true" role="status" style={height ? { minHeight: height } : undefined}>
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state state--empty">
      <p className="state__title">{title}</p>
      {children ? <div className="state__body">{children}</div> : null}
    </div>
  );
}

export function ErrorState({ error, onRetry, what = "this data" }: { error: unknown; onRetry?: () => void; what?: string }) {
  const detail = error instanceof ApiError ? (error.problem?.detail ?? error.message) : null;
  return (
    <div className="state state--error" role="alert">
      <p className="state__title">We could not load {what}.</p>
      {detail ? <p className="state__body">{detail}</p> : null}
      {onRetry ? (
        <Button variant="secondary" onClick={onRetry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}

type QueryLike<T> = { data: T | undefined; isPending: boolean; isError: boolean; error: unknown; refetch: () => unknown };

/** Render loading / error / data for one query. */
export function QueryView<T>({
  query,
  what,
  loadingHeight,
  children,
}: {
  query: QueryLike<T>;
  what: string;
  loadingHeight?: number;
  children: (data: T) => ReactNode;
}) {
  if (query.isError) {
    return (
      <ErrorState
        error={query.error}
        what={what}
        onRetry={() => {
          void query.refetch();
        }}
      />
    );
  }
  if (query.isPending || query.data === undefined) return <Loading label={`Loading ${what}…`} {...(loadingHeight ? { height: loadingHeight } : {})} />;
  return <>{children(query.data)}</>;
}

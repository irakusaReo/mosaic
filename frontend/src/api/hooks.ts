/**
 * Typed TanStack Query hooks over the V1 API (docs/06-API-CONTRACT.md).
 * Types come from src/api/schema.d.ts (npm run gen:api); no hand-written response types.
 */
import { useMutation, useQueries, useQuery } from "@tanstack/react-query";

import { api, unwrap, type Schemas } from "./client";
import type { paths } from "./schema";

export const queryKeys = {
  health: ["health"] as const,
  facts: ["facts"] as const,
  counties: ["geo", "counties"] as const,
  allReleases: (dataset: string) => ["releases", "all", dataset] as const,
  units: ["geo", "units"] as const,
  bboxes: ["geo", "bboxes"] as const,
  releases: (q: ReleaseQuery) => ["releases", q] as const,
  release: (id: string) => ["release", id] as const,
  presence: (week: string) => ["presence", week] as const,
  presenceSeries: (unitId: string) => ["presence-series", unitId] as const,
  od: (month: string, top?: number) => ["od", month, top] as const,
  network: (week: string) => ["network", week] as const,
  mpesa: ["mpesa"] as const,
  mpesaCategories: (code: number) => ["mpesa", "categories", code] as const,
  mpesaBands: (code: number) => ["mpesa", "value-bands", code] as const,
  mpesaEvents: ["mpesa", "events"] as const,
  mpesaForecast: (code: number) => ["mpesa", "forecast", code] as const,
  twinEconomic: ["twin", "economic"] as const,
  budget: ["privacy", "budget"] as const,
  audit: (limit?: number, offset?: number) => ["privacy", "audit", limit, offset] as const,
  report: ["report", "national"] as const,
  alerts: ["ai", "alerts"] as const,
  calibration: ["ai", "calibration"] as const,
  scorecard: ["ai", "forecast-scorecard"] as const,
  twinCounties: ["twin", "counties"] as const,
  twinCounty: (code: number) => ["twin", "county", code] as const,
  twinBacktest: ["twin", "backtest"] as const,
};

export type ReleaseQuery = NonNullable<paths["/api/v1/releases"]["get"]["parameters"]["query"]>;

/** GeoJSON is served as an untyped object by the API; this is the shape the map relies on. */
export type CountyProps = { county_code: number; county_name: string };
export type CountyCollection = GeoJSON.FeatureCollection<GeoJSON.Geometry, CountyProps>;

// The health probe must not retry quietly for long: the shell shows a "waking" state instead.
export const useHealth = () =>
  useQuery({
    queryKey: queryKeys.health,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/health", { signal })),
    retry: 6,
    retryDelay: (n) => Math.min(1000 * 2 ** n, 8000),
    staleTime: 60_000,
  });

export const useFacts = () =>
  useQuery({
    queryKey: queryKeys.facts,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/meta/facts", { signal })),
    staleTime: Infinity,
  });

export const useCounties = () =>
  useQuery({
    queryKey: queryKeys.counties,
    queryFn: async ({ signal }): Promise<CountyCollection> => {
      const raw: unknown = unwrap(await api.GET("/api/v1/geo/counties", { signal }));
      return raw as CountyCollection;
    },
    staleTime: Infinity,
  });

export type UnitProps = { unit_id: string; unit_name: string; county_code: number; merged: boolean };
export type UnitCollection = GeoJSON.FeatureCollection<GeoJSON.Geometry, UnitProps>;

export const useUnits = () =>
  useQuery({
    queryKey: queryKeys.units,
    queryFn: async ({ signal }): Promise<UnitCollection> => {
      const raw: unknown = unwrap(await api.GET("/api/v1/geo/units", { signal }));
      return raw as UnitCollection;
    },
    staleTime: Infinity,
  });

/** County and unit bounding boxes from the full-detail geometry ([west, south, east, north]). */
export const useBboxes = () =>
  useQuery({
    queryKey: queryKeys.bboxes,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/geo/bboxes", { signal })),
    staleTime: Infinity,
  });

type Dataset = NonNullable<ReleaseQuery["dataset"]>;

/** Every release of one dataset, oldest first (walks the API's pages). */
export const useAllReleases = (dataset: Dataset) =>
  useQuery({
    queryKey: queryKeys.allReleases(dataset),
    queryFn: async ({ signal }) => {
      const items: Schemas["ReleaseSummary"][] = [];
      for (let page = 1; ; page++) {
        const res = unwrap(await api.GET("/api/v1/releases", { params: { query: { dataset, page } }, signal }));
        items.push(...res.items);
        if (items.length >= res.total || res.items.length === 0) break;
      }
      return items.sort((a, b) => a.period_start.localeCompare(b.period_start));
    },
    staleTime: Infinity,
  });

export const useReleases = (q: ReleaseQuery = {}) =>
  useQuery({
    queryKey: queryKeys.releases(q),
    queryFn: async ({ signal }) =>
      unwrap(await api.GET("/api/v1/releases", { params: { query: q }, signal })),
  });

/**
 * Every release in the catalogue (UX-06: the catalogue sorts and filters in the browser, so it needs all
 * pages). Page 1 gives the total; the other pages load in parallel. Published releases never change.
 */
export const useReleaseList = () =>
  useQuery({
    queryKey: ["releaseList"] as const,
    staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const get = async (page: number) => unwrap(await api.GET("/api/v1/releases", { params: { query: { page } }, signal }));
      const first = await get(1);
      const pages = Math.ceil(first.total / Math.max(1, first.page_size));
      const rest = await Promise.all(Array.from({ length: Math.max(0, pages - 1) }, (_, i) => get(i + 2)));
      return { pageSize: first.page_size, items: [first, ...rest].flatMap((r) => r.items) };
    },
  });

export const useRelease = (id: string) =>
  useQuery({
    queryKey: queryKeys.release(id),
    queryFn: async ({ signal }) =>
      unwrap(
        await api.GET("/api/v1/releases/{release_id}", {
          params: { path: { release_id: id } },
          signal,
        }),
      ),
    enabled: id.length > 0,
  });

export const usePresence = (week: string) =>
  useQuery({
    queryKey: queryKeys.presence(week),
    queryFn: async ({ signal }) =>
      unwrap(await api.GET("/api/v1/presence", { params: { query: { week } }, signal })),
    enabled: week.length > 0,
  });

/** Several presence weeks at once (shares the cache with usePresence). */
export const usePresenceWeeks = (weeks: readonly string[]) =>
  useQueries({
    queries: weeks.map((week) => ({
      queryKey: queryKeys.presence(week),
      queryFn: async ({ signal }: { signal: AbortSignal }) => unwrap(await api.GET("/api/v1/presence", { params: { query: { week } }, signal })),
    })),
  });

export const usePresenceSeries = (unitId: string) =>
  useQuery({
    queryKey: queryKeys.presenceSeries(unitId),
    queryFn: async ({ signal }) =>
      unwrap(
        await api.GET("/api/v1/presence/series", { params: { query: { unit_id: unitId } }, signal }),
      ),
    enabled: unitId.length > 0,
  });

export const useOD = (month: string, top?: number) =>
  useQuery({
    queryKey: queryKeys.od(month, top),
    queryFn: async ({ signal }) =>
      unwrap(
        await api.GET("/api/v1/od", {
          params: { query: top === undefined ? { month } : { month, top } },
          signal,
        }),
      ),
    enabled: month.length > 0,
  });

export const useNetwork = (week: string) =>
  useQuery({
    queryKey: queryKeys.network(week),
    queryFn: async ({ signal }) =>
      unwrap(await api.GET("/api/v1/network", { params: { query: { week } }, signal })),
    enabled: week.length > 0,
  });

/** Weekly M-PESA activity index for every county and Kenya (ADR 0012). Published releases never change. */
export const useMpesa = () =>
  useQuery({
    queryKey: queryKeys.mpesa,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/mpesa", { signal })),
    staleTime: Infinity,
  });

export const useMpesaCategories = (code: number) =>
  useQuery({
    queryKey: queryKeys.mpesaCategories(code),
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/mpesa/categories", { params: { query: { county_code: code } }, signal })),
    staleTime: Infinity,
  });

export const useMpesaBands = (code: number) =>
  useQuery({
    queryKey: queryKeys.mpesaBands(code),
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/mpesa/value-bands", { params: { query: { county_code: code } }, signal })),
    staleTime: Infinity,
  });

export const useMpesaEvents = () =>
  useQuery({
    queryKey: queryKeys.mpesaEvents,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/mpesa/events", { signal })),
    staleTime: Infinity,
  });

/** Nowcast and forecast for each code; `null` keeps an empty comparison slot. */
export const useMpesaForecasts = (codes: readonly (number | null)[]) =>
  useQueries({
    queries: codes.map((code) => ({
      queryKey: queryKeys.mpesaForecast(code ?? -1),
      queryFn: async ({ signal }: { signal: AbortSignal }) => unwrap(await api.GET("/api/v1/mpesa/forecast", { params: { query: { county_code: code ?? 0 } }, signal })),
      enabled: code !== null,
      staleTime: Infinity,
    })),
  });

/** Economic elasticities and their back-test (05 §1b, §5). */
export const useTwinEconomic = () =>
  useQuery({
    queryKey: queryKeys.twinEconomic,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/twin/economic", { signal })),
    staleTime: Infinity,
  });

export const useBudget = () =>
  useQuery({
    queryKey: queryKeys.budget,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/privacy/budget", { signal })),
  });

export const useAudit = (limit?: number, offset?: number) =>
  useQuery({
    queryKey: queryKeys.audit(limit, offset),
    queryFn: async ({ signal }) => {
      const query: { limit?: number; offset?: number } = {};
      if (limit !== undefined) query.limit = limit;
      if (offset !== undefined) query.offset = offset;
      return unwrap(await api.GET("/api/v1/privacy/audit", { params: { query }, signal }));
    },
  });

export const useVerifyAudit = () =>
  useMutation<Schemas["AuditVerify"]>({
    mutationFn: async () => unwrap(await api.POST("/api/v1/privacy/audit/verify")),
  });

export const useNationalReport = () =>
  useQuery({
    queryKey: queryKeys.report,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/report/national", { signal })),
  });

/** Published anomaly alerts (04 §2), newest last as served. */
export const useAlerts = () =>
  useQuery({
    queryKey: queryKeys.alerts,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/ai/alerts", { signal })),
    staleTime: Infinity,
  });

/** Calibrated population estimates per county (04 §3): model estimates, never relabelled counts. */
export const useCalibration = () =>
  useQuery({
    queryKey: queryKeys.calibration,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/ai/calibration", { signal })),
    staleTime: Infinity,
  });

export const useScorecard = () =>
  useQuery({
    queryKey: queryKeys.scorecard,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/ai/forecast-scorecard", { signal })),
    staleTime: Infinity,
  });

/** Ask Mosaic (04 §4): retrieval-only answers; never retried (rate-limited on the server). */
export const useAsk = () =>
  useMutation<Schemas["AskResponse"], Error, string>({
    mutationFn: async (question) => unwrap(await api.POST("/api/v1/ai/ask", { body: { question } })),
  });

export const useTwinCounties = () =>
  useQuery({
    queryKey: queryKeys.twinCounties,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/twin/counties", { signal })),
    staleTime: Infinity,
  });

/** Unit totals for one county twin (never cohort positions). */
export const useTwinCounty = (code: number | null) =>
  useQuery({
    queryKey: queryKeys.twinCounty(code ?? 0),
    queryFn: async ({ signal }) =>
      unwrap(await api.GET("/api/v1/twin/{county_code}", { params: { path: { county_code: code ?? 0 } }, signal })),
    enabled: code !== null,
    staleTime: Infinity,
  });

export const useTwinBacktest = () =>
  useQuery({
    queryKey: queryKeys.twinBacktest,
    queryFn: async ({ signal }) => unwrap(await api.GET("/api/v1/twin/backtest", { signal })),
    staleTime: Infinity,
  });

export type ScenarioResult = Schemas["FacilityResult"] | Schemas["DisplacementResult"] | Schemas["SurgeResult"] | Schemas["RoadResult"] | Schemas["NetworkResult"] | Schemas["EconomicShockResult"];
export type ScenarioRequest = { county: number; type: string; params: Record<string, unknown> };

/** Run one library scenario (05 §3). Never retried: the server rate-limits runs per client. */
export const useScenario = () =>
  useMutation<ScenarioResult, Error, ScenarioRequest>({
    mutationFn: async ({ county, type, params }) =>
      unwrap(
        await api.POST("/api/v1/twin/{county_code}/scenario", {
          params: { path: { county_code: county } },
          body: { type, params },
        }),
      ),
  });

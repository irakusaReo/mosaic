import createClient from "openapi-fetch";

import { API_BASE_URL } from "../config";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export type Problem = Schemas["Problem"];

/** An RFC 7807 problem returned by the API (or a network failure, status 0). */
export class ApiError extends Error {
  readonly status: number;
  readonly problem: Partial<Problem> | undefined;

  constructor(status: number, problem?: Partial<Problem>, message?: string) {
    super(message ?? problem?.title ?? `Request failed (${String(status)})`);
    this.name = "ApiError";
    this.status = status;
    this.problem = problem;
  }
}

export const api = createClient<paths>({ baseUrl: API_BASE_URL });

/** Turn an openapi-fetch result into data or a thrown ApiError (what TanStack Query expects). */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.data !== undefined) return result.data;
  const problem = (result.error ?? undefined) as Partial<Problem> | undefined;
  throw new ApiError(result.response.status, problem);
}

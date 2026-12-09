import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// openapi-fetch captures globalThis.fetch when the client module loads, so the stub must exist
// before any test imports it. Tests set behaviour with vi.mocked(fetch).mockImplementation(…).
const unmocked = () => Promise.reject(new Error("fetch not mocked in this test"));
globalThis.fetch = vi.fn(unmocked);

// jsdom has no matchMedia (node-environment tests have no window at all).
if (typeof window !== "undefined" && typeof (window as Partial<Window>).matchMedia !== "function") {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: (query: string): Partial<MediaQueryList> => ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }),
  });
}

afterEach(() => {
  cleanup();
  vi.mocked(fetch).mockReset().mockImplementation(unmocked);
  vi.useRealTimers();
  if (typeof window !== "undefined") {
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  }
});

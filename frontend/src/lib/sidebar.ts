import { useEffect, useState } from "react";

/**
 * Collapsible sidebar state (docs/brand/DIRA-PRO-MAPPING.md §5).
 * Desktop (>= 1024 px): expanded by default, the user's choice is remembered.
 * Tablet (768–1023 px): an icon rail that expands as an overlay.
 * Mobile (< 768 px): hidden; a Menu button opens it as a drawer.
 */
export const SIDEBAR_KEY = "mosaic-sidebar";
export const DESKTOP_QUERY = "(min-width: 1024px)";
export const TABLET_QUERY = "(min-width: 768px)";
export type SidebarPref = "expanded" | "collapsed";
export type ViewportMode = "desktop" | "tablet" | "mobile";

/** The remembered desktop state. Storage can be blocked (private mode, policies): expanded is the fallback. */
export function readSidebarPref(): SidebarPref {
  try {
    return localStorage.getItem(SIDEBAR_KEY) === "collapsed" ? "collapsed" : "expanded";
  } catch {
    return "expanded";
  }
}

export function writeSidebarPref(pref: SidebarPref): void {
  try {
    localStorage.setItem(SIDEBAR_KEY, pref);
  } catch {
    /* storage blocked: the state still applies for this visit */
  }
}

function currentMode(): ViewportMode {
  if (window.matchMedia(DESKTOP_QUERY).matches) return "desktop";
  if (window.matchMedia(TABLET_QUERY).matches) return "tablet";
  return "mobile";
}

/** Which of the three layouts applies now; updates when the viewport crosses a breakpoint. */
export function useViewportMode(): ViewportMode {
  const [mode, setMode] = useState<ViewportMode>(currentMode);
  useEffect(() => {
    const lists = [window.matchMedia(DESKTOP_QUERY), window.matchMedia(TABLET_QUERY)];
    const update = () => { setMode(currentMode()); };
    for (const l of lists) l.addEventListener("change", update);
    return () => { for (const l of lists) l.removeEventListener("change", update); };
  }, []);
  return mode;
}

/** True when the key press is the "[" toggle shortcut and not typing in a field. */
export function isToggleShortcut(e: KeyboardEvent): boolean {
  if (e.key !== "[" || e.ctrlKey || e.metaKey || e.altKey) return false;
  const t = e.target as HTMLElement | null;
  if (!t) return true;
  return !(t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
}

/** Fired on window once the sidebar's width change has finished; maps listen and call map.resize(). */
export const LAYOUT_CHANGE_EVENT = "mosaic:layoutchange";
export const announceLayoutChange = (): void => { window.dispatchEvent(new Event(LAYOUT_CHANGE_EVENT)); };

/** Calls `resize` whenever the layout around the map changes width (sidebar collapse or expand). */
export function useResizeOnLayoutChange(resize: (() => void) | null): void {
  useEffect(() => {
    if (!resize) return;
    window.addEventListener(LAYOUT_CHANGE_EVENT, resize);
    return () => { window.removeEventListener(LAYOUT_CHANGE_EVENT, resize); };
  }, [resize]);
}

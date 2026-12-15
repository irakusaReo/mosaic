import { MenuIcon } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type TransitionEvent } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { announceLayoutChange, isToggleShortcut, readSidebarPref, useViewportMode, writeSidebarPref, type SidebarPref } from "../lib/sidebar";
import { BrandLockup } from "./brand/BrandLockup";
import { IconButton } from "./ds";
import { ErrorBoundary } from "./ErrorBoundary";
import { ServerStatus } from "./ServerStatus";
import { Sidebar } from "./Sidebar";
import { SyntheticBanner } from "./SyntheticBanner";

const SIDEBAR_ID = "sidebar";
const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function Layout() {
  const { pathname } = useLocation();
  const mode = useViewportMode();
  const [pref, setPref] = useState<SidebarPref>(readSidebarPref);
  // Tablet overlay or mobile drawer. Closes on any route or breakpoint change (state reset during render).
  const [overlay, setOverlay] = useState({ open: false, pathname, mode });
  const open = overlay.open && overlay.pathname === pathname && overlay.mode === mode;
  const expanded = mode === "desktop" ? pref === "expanded" : open;

  const menuRef = useRef<HTMLButtonElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const sidebarRef = useRef<HTMLElement>(null);
  const wasOpen = useRef(false);

  const setOpen = useCallback((next: boolean) => { setOverlay({ open: next, pathname, mode }); }, [pathname, mode]);

  const toggle = useCallback(() => {
    if (mode === "desktop") {
      setPref((p) => {
        const next: SidebarPref = p === "expanded" ? "collapsed" : "expanded";
        writeSidebarPref(next);
        return next;
      });
    } else {
      setOpen(!open);
    }
  }, [mode, open, setOpen]);

  // Focus: into the drawer when it opens; back to the button that opened it when it closes (Esc, scrim, link).
  useEffect(() => {
    if (open && !wasOpen.current && mode === "mobile") sidebarRef.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    if (!open && wasOpen.current) (mode === "mobile" ? menuRef : toggleRef).current?.focus();
    wasOpen.current = open;
  }, [open, mode]);

  // "[" toggles the sidebar on desktop and tablet, only while focus is in the sidebar (WCAG 2.1.4: a
  // single-character shortcut must be active only on focus); Escape closes the tablet overlay or the mobile drawer.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open) {
        setOpen(false);
        return;
      }
      if (mode === "mobile" || !isToggleShortcut(e)) return;
      if (!(e.target instanceof Node) || !sidebarRef.current?.contains(e.target)) return;
      e.preventDefault();
      toggle();
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); };
  }, [mode, open, setOpen, toggle]);

  // Without a width transition there is no transitionend, so tell the maps straight away.
  useEffect(() => {
    if (mode === "desktop" && reducedMotion()) announceLayoutChange();
  }, [pref, mode]);

  const onSidebarKeyDown = (e: ReactKeyboardEvent<HTMLElement>) => {
    if (e.key !== "Tab" || mode !== "mobile" || !open || !sidebarRef.current) return;
    // Focus trap while the drawer is open.
    const items = [...sidebarRef.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
    const first = items[0];
    const last = items[items.length - 1];
    if (!first || !last) return;
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  const onTransitionEnd = (e: TransitionEvent<HTMLDivElement>) => {
    if (e.target === e.currentTarget && e.propertyName === "grid-template-columns") announceLayoutChange();
  };

  // While the mobile drawer is open, everything behind it is inert (a modal for screen readers too, not just Tab).
  const drawerOpen = mode === "mobile" && open;
  return (
    <div className="shell" data-mode={mode} data-sidebar={expanded ? "expanded" : "collapsed"} onTransitionEnd={onTransitionEnd}>
      <a className="skip-link" href="#main">Skip to content</a>
      {mode === "mobile" ? (
        <header className="topbar" inert={drawerOpen}>
          <NavLink to="/" end className="topbar__logo" aria-label="Mosaic home">
            <BrandLockup height={22} />
          </NavLink>
          <IconButton
            ref={menuRef}
            icon={MenuIcon}
            label="Menu"
            aria-expanded={open}
            aria-controls={SIDEBAR_ID}
            onClick={() => { setOpen(true); }}
          />
        </header>
      ) : null}
      <Sidebar
        id={SIDEBAR_ID}
        mode={mode}
        expanded={expanded}
        onToggle={toggle}
        onClose={() => { setOpen(false); }}
        onNavigate={() => { if (mode !== "desktop") setOpen(false); }}
        toggleRef={toggleRef}
        sidebarRef={sidebarRef}
        onKeyDown={onSidebarKeyDown}
      />
      {mode !== "desktop" && open ? <div className="scrim" data-mode={mode} aria-hidden="true" onClick={() => { setOpen(false); }} /> : null}
      <div className="content" inert={open && mode !== "desktop"}>
        <SyntheticBanner />
        <ServerStatus />
        <main id="main" className="main" tabIndex={-1}>
          <ErrorBoundary resetKey={pathname}>
            <Outlet />
          </ErrorBoundary>
        </main>
        <footer className="footer">
          <p>Mosaic is a demonstration built on synthetic data. Boundaries: geoBoundaries (CC BY 4.0).</p>
        </footer>
      </div>
    </div>
  );
}

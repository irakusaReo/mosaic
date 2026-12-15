import {
  ArrowRightLeftIcon,
  ChartLineIcon,
  FileSearchIcon,
  FileTextIcon,
  FlaskConicalIcon,
  InfoIcon,
  LibraryIcon,
  LockIcon,
  MapIcon,
  MessageCircleQuestionMarkIcon,
  MoonIcon,
  PanelLeftCloseIcon,
  PanelLeftOpenIcon,
  ShieldCheckIcon,
  SunIcon,
  WalletIcon,
  XIcon,
  type LucideIcon,
} from "lucide-react";
import type { KeyboardEvent, RefObject } from "react";
import { NavLink, useLocation } from "react-router";

import { useHealth } from "../api/hooks";
import { useTheme } from "../lib/theme";
import type { ViewportMode } from "../lib/sidebar";
import { NAV_GROUPS, ROUTES, type RouteDef } from "../routes";
import { BrandLockup, BrandMark } from "./brand/BrandLockup";
import { Icon, Tooltip } from "./ds";

/** One icon per destination, all from Lucide (docs/brand/DIRA-PRO-MAPPING.md §3). */
export const NAV_ICONS: Record<string, LucideIcon> = {
  "/map": MapIcon,
  "/flows": ArrowRightLeftIcon,
  "/forecasts": ChartLineIcon,
  "/ask": MessageCircleQuestionMarkIcon,
  "/twin": FlaskConicalIcon,
  "/trust": ShieldCheckIcon,
  "/catalogue": LibraryIcon,
  "/economic": WalletIcon,
  "/report": FileTextIcon,
  "/about": InfoIcon,
};

/** Routes whose data is restricted in this demo carry a lock and say so in their accessible name. */
const RESTRICTED = new Set(["/economic"]);

export const LLM_MODE_LABEL: Record<string, string> = { extractive: "Extractive", ollama: "Local LLM" };
const LLM_MODE_TIP: Record<string, string> = {
  extractive: "Ask Mosaic: answers quoted from releases (Extractive)",
  ollama: "Ask Mosaic: answers written by a local language model",
};

const isIn = (pathname: string, r: RouteDef) => pathname === r.path || pathname.startsWith(`${r.path}/`);

type Props = {
  id: string;
  mode: ViewportMode;
  expanded: boolean;
  onToggle: () => void;
  onClose: () => void;
  onNavigate: () => void;
  toggleRef: RefObject<HTMLButtonElement | null>;
  sidebarRef: RefObject<HTMLElement | null>;
  onKeyDown: (e: KeyboardEvent<HTMLElement>) => void;
};

/**
 * Collapsible sidebar (replaces the UX-04 top nav and mobile menu). Groups come from UX-04; the rail shows
 * icons with tooltips on hover and focus; the active route has aria-current="page" and its group is marked.
 */
export function Sidebar({ id, mode, expanded, onToggle, onClose, onNavigate, toggleRef, sidebarRef, onKeyDown }: Props) {
  const { pathname } = useLocation();
  const { theme, toggle: toggleTheme } = useTheme();
  const health = useHealth();
  const rail = !expanded && mode !== "mobile";
  const nextTheme = theme === "dark" ? "light" : "dark";
  const toggleLabel = expanded ? "Collapse sidebar" : "Expand sidebar";
  const llm = health.data?.llm_mode;

  return (
    <aside
      id={id}
      ref={sidebarRef}
      className="sidebar"
      aria-label="Sidebar"
      data-state={expanded ? "expanded" : "collapsed"}
      // A closed mobile drawer is off-screen: take it out of the tab order and the accessibility tree.
      inert={mode === "mobile" && !expanded}
      onKeyDown={onKeyDown}
    >
      <div className="sidebar__top">
        <Tooltip label="Overview" disabled={!rail}>
          <NavLink to="/" end className="sidebar__logo" aria-label="Mosaic home" onClick={onNavigate}>
            {rail ? <BrandMark height={24} /> : <BrandLockup height={22} />}
          </NavLink>
        </Tooltip>
        {mode === "mobile" ? (
          <button type="button" className="sidebar__icon-button" aria-label="Close menu" onClick={onClose}>
            <Icon icon={XIcon} />
          </button>
        ) : null}
      </div>

      <nav aria-label="Main" className="sidebar__nav">
        <ul className="sidebar__groups">
          {NAV_GROUPS.map((g) => {
            const items = ROUTES.filter((r) => r.nav && r.group === g.id);
            if (items.length === 0) return null;
            const active = items.some((r) => isIn(pathname, r));
            return (
              <li key={g.id} className="sidebar__group" data-active={active || undefined}>
                <span className="sidebar__group-label" id={`nav-${g.id}`}>
                  {g.label}
                </span>
                <ul aria-labelledby={`nav-${g.id}`}>
                  {items.map((r) => {
                    const restricted = RESTRICTED.has(r.path);
                    const name = restricted ? `${r.label} (restricted)` : r.label;
                    const glyph = NAV_ICONS[r.path];
                    return (
                      <li key={r.path}>
                        <Tooltip label={name} disabled={!rail}>
                          <NavLink
                            to={r.path}
                            aria-label={name}
                            onClick={onNavigate}
                            className={({ isActive }) => (isActive ? "sidebar__link sidebar__link--active" : "sidebar__link")}
                          >
                            {glyph ? <Icon icon={glyph} /> : null}
                            <span className="sidebar__text">{r.label}</span>
                            {restricted ? <Icon icon={LockIcon} className="sidebar__lock" /> : null}
                          </NavLink>
                        </Tooltip>
                      </li>
                    );
                  })}
                </ul>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="sidebar__bottom">
        {llm ? (
          <Tooltip label={LLM_MODE_TIP[llm] ?? llm} disabled={!rail}>
            <p className="sidebar__mode">
              <Icon icon={FileSearchIcon} />
              <span className="sidebar__text">
                <span className="visually-hidden">Ask Mosaic mode: </span>
                {LLM_MODE_LABEL[llm] ?? llm}
              </span>
            </p>
          </Tooltip>
        ) : null}
        <Tooltip label={`Switch to ${nextTheme} theme`} disabled={!rail}>
          <button type="button" className="sidebar__link" aria-label={`Switch to ${nextTheme} theme`} onClick={toggleTheme}>
            <Icon icon={theme === "dark" ? SunIcon : MoonIcon} />
            <span className="sidebar__text">{nextTheme === "dark" ? "Dark theme" : "Light theme"}</span>
          </button>
        </Tooltip>
        {mode !== "mobile" ? (
          <Tooltip label={`${toggleLabel} ( [ )`} disabled={!rail}>
            <button
              type="button"
              ref={toggleRef}
              className="sidebar__link"
              aria-label={toggleLabel}
              aria-expanded={expanded}
              aria-controls={id}
              aria-keyshortcuts="["
              onClick={onToggle}
            >
              <Icon icon={expanded ? PanelLeftCloseIcon : PanelLeftOpenIcon} />
              <span className="sidebar__text">
                {expanded ? "Collapse" : "Expand"} <kbd>[</kbd>
              </span>
            </button>
          </Tooltip>
        ) : null}
      </div>
    </aside>
  );
}

import { NavLink } from "react-router";

import { ROUTES } from "../routes";
import { ThemeToggle } from "./ThemeToggle";

export function Header() {
  return (
    <header className="header">
      <div className="header__inner">
        <NavLink to="/" className="brand" aria-label="Mosaic home">
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
            <rect x="2" y="2" width="9" height="9" rx="1.5" fill="var(--seq-4)" />
            <rect x="13" y="2" width="9" height="9" rx="1.5" fill="var(--seq-2)" />
            <rect x="2" y="13" width="9" height="9" rx="1.5" fill="var(--seq-2)" />
            <rect x="13" y="13" width="9" height="9" rx="1.5" fill="var(--brand)" />
          </svg>
          <span>Mosaic</span>
        </NavLink>
        <nav aria-label="Main" className="nav">
          <ul>
            {ROUTES.filter((r) => r.nav && r.path !== "/").map((r) => (
              <li key={r.path}>
                <NavLink to={r.path} className={({ isActive }) => (isActive ? "nav__link nav__link--active" : "nav__link")}>
                  {r.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <ThemeToggle />
      </div>
    </header>
  );
}

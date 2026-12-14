import { NavLink } from "react-router";

import { ROUTES } from "../routes";
import { ThemeToggle } from "./ThemeToggle";
import { BrandLockup } from "./brand/BrandLockup";

export function Header() {
  return (
    <header className="header">
      <div className="header__inner">
        <NavLink to="/" className="brand" aria-label="Mosaic home">
          <BrandLockup height={22} />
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

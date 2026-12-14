import { useRef, useState } from "react";
import { NavLink } from "react-router";

import { NAV_GROUPS, ROUTES } from "../routes";
import { ThemeToggle } from "./ThemeToggle";
import { BrandLockup } from "./brand/BrandLockup";

/**
 * Main navigation, grouped (Explore, Ask, Plan, Trust, More). On small screens the list folds behind a
 * Menu button so every destination is reachable without sideways scrolling (UX-04).
 */
export function Header() {
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const close = () => { setOpen(false); };
  return (
    <header className="header">
      <div className="header__inner">
        <NavLink to="/" className="brand" aria-label="Mosaic home" onClick={close}>
          <BrandLockup height={22} />
        </NavLink>
        <button
          type="button"
          ref={toggle}
          className="button button--quiet nav-toggle"
          aria-expanded={open}
          aria-controls="main-nav"
          onClick={() => { setOpen((o) => !o); }}
        >
          {open ? "Close menu" : "Menu"}
        </button>
        <nav
          aria-label="Main"
          id="main-nav"
          className={open ? "nav nav--open" : "nav"}
          onKeyDown={(e) => {
            if (e.key === "Escape" && open) {
              close();
              toggle.current?.focus(); // back to the Menu button, so focus is not lost in a hidden list
            }
          }}
        >
          <ul className="nav__groups">
            {NAV_GROUPS.map((g) => {
              const items = ROUTES.filter((r) => r.nav && r.group === g.id);
              if (items.length === 0) return null;
              return (
                <li key={g.id} className="nav__group">
                  {items.length > 1 ? (
                    <span className="nav__group-label" id={`nav-${g.id}`}>
                      {g.label}
                    </span>
                  ) : null}
                  <ul {...(items.length > 1 ? { "aria-labelledby": `nav-${g.id}` } : {})}>
                    {items.map((r) => (
                      <li key={r.path}>
                        <NavLink to={r.path} onClick={close} className={({ isActive }) => (isActive ? "nav__link nav__link--active" : "nav__link")}>
                          {r.label}
                        </NavLink>
                      </li>
                    ))}
                  </ul>
                </li>
              );
            })}
          </ul>
        </nav>
        <ThemeToggle />
      </div>
    </header>
  );
}

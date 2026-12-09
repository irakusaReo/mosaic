import { Link } from "react-router";

export function NotFound() {
  return (
    <section className="page" aria-labelledby="page-title">
      <h1 id="page-title">Page not found</h1>
      <p className="lede">
        That address is not part of the demo. <Link to="/">Go to the overview</Link>.
      </p>
    </section>
  );
}

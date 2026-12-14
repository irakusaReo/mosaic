/** 07 "Global banner (always visible)". Not dismissible; sits above the header on every route.
 * On small screens the last part folds away so the banner stays on one line (UX-19); its full text stays
 * in the accessible name of the note. */
export const BANNER_TEXT = "Synthetic demo data · No real customer data · Differentially private releases";

export function SyntheticBanner() {
  const [first, second, third] = BANNER_TEXT.split(" · ");
  return (
    <div className="banner" role="note" aria-label="Data notice" title={BANNER_TEXT}>
      {first} · {second}
      <span className="banner__more"> · {third}</span>
    </div>
  );
}

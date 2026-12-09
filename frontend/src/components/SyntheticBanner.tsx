/** 07 "Global banner (always visible)". Not dismissible; sits above the header on every route. */
export const BANNER_TEXT = "Synthetic demo data · No real customer data · Differentially private releases";

export function SyntheticBanner() {
  return (
    <div className="banner" role="note" aria-label="Data notice">
      {BANNER_TEXT}
    </div>
  );
}

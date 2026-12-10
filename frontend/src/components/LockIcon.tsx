/** Padlock for restricted datasets (decorative; the text beside it carries the meaning). */
export function LockIcon() {
  return (
    <svg className="lock-icon" viewBox="0 0 24 24" width="28" height="28" aria-hidden="true" focusable="false">
      <rect x="5" y="10.5" width="14" height="10" rx="2" fill="none" stroke="currentColor" strokeWidth="1.75" />
      <path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" fill="none" stroke="currentColor" strokeWidth="1.75" />
    </svg>
  );
}

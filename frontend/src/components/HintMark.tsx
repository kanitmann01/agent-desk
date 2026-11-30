// The quiet info icon that says a settings label carries a hint. The
// label owns the sentence's title and accessible name, so the mark is
// decorative: hidden from readers, out of the tab order, and painted
// in the text's own colour. The settings kit's one info mark (036-1);
// no surface may draw a letter standing in for it.
/** The settings kit's decorative info mark: stroked circle-i, hidden from readers. */
export default function HintMark() {
  return (
    <svg
      className="setting-hint"
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M12 10.5v6" />
      <path d="M12 7.5h.01" />
    </svg>
  );
}

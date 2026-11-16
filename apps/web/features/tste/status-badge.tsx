import type { StatusPresentation } from "./labels";

/** Status is always conveyed by glyph + text + colour, never colour alone (NFR-10). */
export function StatusBadge({
  presentation,
  detail,
}: {
  presentation: StatusPresentation;
  detail?: string;
}) {
  return (
    <span className={`tste-badge tste-badge--${presentation.tone}`}>
      <span aria-hidden="true" className="tste-badge-glyph">
        {presentation.glyph}
      </span>
      {presentation.label}
      {detail ? <span className="tste-badge-detail"> {detail}</span> : null}
    </span>
  );
}

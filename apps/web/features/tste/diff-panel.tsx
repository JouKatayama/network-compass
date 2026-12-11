import type { RunDiff } from "../../lib/api/tste";
import {
  CHANGE_STATUS_LABEL,
  METRIC_LABEL,
  PURPOSE_LABEL,
  formatMetricValue,
} from "./labels";
import type { RunLookup } from "./lookup";

export function DiffPanel({
  diff,
  lookup,
  heading = "前回との差分",
}: {
  diff: RunDiff;
  lookup: RunLookup;
  heading?: string;
}) {
  return (
    <section aria-labelledby="tste-diff-heading" className="tste-card">
      <h3 id="tste-diff-heading">{heading}</h3>
      {diff.purposes.length === 0 ? (
        <p className="tste-muted">比較できる案がありません。</p>
      ) : (
        <ul className="tste-diff-list">
          {diff.purposes.map((change) => (
            <li key={change.purpose}>
              <p className="tste-diff-title">
                <strong>{PURPOSE_LABEL[change.purpose]}</strong>
                <span
                  className={`tste-tag ${
                    change.status === "unchanged"
                      ? "tste-tag--pending"
                      : "tste-tag--tradeoff"
                  }`}
                >
                  {CHANGE_STATUS_LABEL[change.status]}
                </span>
                {change.beforeScenarioId || change.afterScenarioId ? (
                  <span className="tste-muted">
                    {change.beforeScenarioId ?? "—"} →{" "}
                    {change.afterScenarioId ?? "—"}
                  </span>
                ) : null}
              </p>
              {change.assignmentChanges.length > 0 ? (
                <ul className="tste-plain-list">
                  {change.assignmentChanges.map((move) => (
                    <li key={move.roleId}>
                      {lookup.roleTitle(move.roleId)}:{" "}
                      {lookup.personName(move.beforePersonId)} →{" "}
                      {lookup.personName(move.afterPersonId)}
                    </li>
                  ))}
                </ul>
              ) : null}
              {change.metricDeltas.length > 0 ? (
                <ul className="tste-plain-list tste-muted-list">
                  {change.metricDeltas.map((delta) => (
                    <li key={delta.metric}>
                      {METRIC_LABEL[delta.metric] ?? delta.metric}:{" "}
                      {formatMetricValue(delta.metric, delta.before)} →{" "}
                      {formatMetricValue(delta.metric, delta.after)}
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

import type { Scenario } from "../../lib/api/tste";
import {
  EFFECT_DIRECTION_LABEL,
  EFFECT_METRIC_LABEL,
  INTERVENTION_KIND_LABEL,
  INTERVENTION_STATUS,
} from "./labels";
import type { RunLookup } from "./lookup";
import { StatusBadge } from "./status-badge";

/** What S6 changes: how the team works. Nobody is moved, and no effect is given as a number. */
export function InterventionsPanel({
  lookup,
  scenario,
}: {
  lookup: RunLookup;
  scenario: Scenario;
}) {
  const items = scenario.interventions ?? [];
  const effects = scenario.expectedEffects ?? [];
  const blocked = scenario.blockedAssets ?? [];
  if (items.length === 0) return null;
  return (
    <section aria-labelledby="tste-interventions-heading" className="tste-card">
      <h3 id="tste-interventions-heading">見直す内容（人員は変更しません）</h3>
      <ul className="tste-actions">
        {items.map((item) => (
          <li key={item.interventionId}>
            <strong>{INTERVENTION_KIND_LABEL[item.kind]}</strong>
            <span>{item.summary}</span>
            <span className="tste-muted">
              理由: {item.rationale}
              {item.roleId ? `・対象: ${lookup.roleTitle(item.roleId)}` : ""}
              {item.effortHoursPerWeek === null
                ? ""
                : `・週${item.effortHoursPerWeek}時間`}
            </span>
            <StatusBadge presentation={INTERVENTION_STATUS[item.status]} />
          </li>
        ))}
      </ul>
      {blocked.length > 0 ? (
        <p className="tste-muted tste-note" role="note">
          再利用が許可されていない資産が {blocked.length}{" "}
          件あり、利用できません。名称や内容は表示しません。
        </p>
      ) : null}
      {effects.length > 0 ? (
        <>
          <h4>期待される変化（未検証の仮説）</h4>
          <ul className="tste-plain-list">
            {effects.map((effect) => (
              <li key={effect.metric}>
                {EFFECT_METRIC_LABEL[effect.metric] ?? effect.metric}:{" "}
                {EFFECT_DIRECTION_LABEL[effect.direction]}
              </li>
            ))}
          </ul>
          <p className="tste-muted tste-note">
            効果は検証前の仮説で、数値は示していません。実施後に手戻りやレビュー待ちを測定して確かめます。
          </p>
        </>
      ) : null}
    </section>
  );
}

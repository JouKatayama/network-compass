import type { ObjectiveMetrics, ReplanImpact } from "../../lib/api/tste";
import {
  FEASIBILITY_LABEL,
  METRIC_LABEL,
  STATUS_PRESENTATION,
  SUPPORT_TYPE_LABEL,
  formatMetricValue,
} from "./labels";
import type { RunLookup } from "./lookup";
import { OperatingPanel } from "./operating-panel";
import { StatusBadge } from "./status-badge";

const SHOWN_METRICS: [string, (m: ObjectiveMetrics) => number][] = [
  ["verified_skill_coverage", (m) => m.verifiedSkillCoverage],
  ["unconfirmed_items", (m) => m.unconfirmedItems],
  ["peak_utilization", (m) => m.peakUtilization],
  ["distinct_locations", (m) => m.distinctLocations],
  ["cross_location_dependencies", (m) => m.crossLocationDependencies],
];

function Section({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="tste-card">
      <h3 id={id}>{title}</h3>
      {children}
    </section>
  );
}

export function ImpactPanel({
  impact,
  lookup,
}: {
  impact: ReplanImpact;
  lookup: RunLookup;
}) {
  const before = impact.teamBefore;
  const after = impact.teamAfter;
  return (
    <>
      <Section id="tste-impact-reason" title="何が変わったか">
        <ul className="tste-plain-list">
          {impact.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      </Section>

      {before && after ? (
        <Section id="tste-impact-team" title="現行チームへの影響">
          <p>
            <strong>変更前:</strong>{" "}
            {FEASIBILITY_LABEL[before.evaluation.feasibility]}
          </p>
          <p>
            <strong>変更後:</strong>{" "}
            {FEASIBILITY_LABEL[after.evaluation.feasibility]}
          </p>
          <p className="tste-muted tste-note">
            影響を受ける Role:{" "}
            {impact.affectedRoleIds.length > 0
              ? impact.affectedRoleIds
                  .map((id) => lookup.roleTitle(id))
                  .join("、")
              : "なし"}
          </p>
          {impact.constraintChanges.length > 0 ? (
            <div className="tste-table-wrap">
              <table className="tste-table">
                <caption className="sr-only">条件ごとの変更前後の判定</caption>
                <thead>
                  <tr>
                    <th scope="col">Role</th>
                    <th scope="col">変更前</th>
                    <th scope="col">変更後</th>
                    <th scope="col">内容</th>
                  </tr>
                </thead>
                <tbody>
                  {impact.constraintChanges.map((change) => (
                    <tr key={change.constraintId}>
                      <th scope="row">
                        {change.roleId ? lookup.roleTitle(change.roleId) : "—"}
                      </th>
                      <td>
                        {change.before ? (
                          <StatusBadge
                            presentation={STATUS_PRESENTATION[change.before]}
                          />
                        ) : (
                          <span className="tste-muted">—</span>
                        )}
                      </td>
                      <td>
                        {change.after ? (
                          <StatusBadge
                            presentation={STATUS_PRESENTATION[change.after]}
                          />
                        ) : (
                          <span className="tste-muted">—</span>
                        )}
                      </td>
                      <td>{change.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="tste-muted">必須条件の判定に変化はありません。</p>
          )}
          <h4>指標の変化（現行チーム）</h4>
          <ul className="tste-plain-list">
            {SHOWN_METRICS.map(([key, read]) => (
              <li key={key}>
                {METRIC_LABEL[key]}:{" "}
                {formatMetricValue(key, read(before.metrics))} →{" "}
                {formatMetricValue(key, read(after.metrics))}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      <Section id="tste-impact-cover" title="代替の支援と追加で必要なこと">
        {impact.expertOptions.length > 0 ? (
          <ul className="tste-plain-list">
            {impact.expertOptions.map((option) => (
              <li key={`${option.roleId}-${option.skillId}-${option.offerId}`}>
                {lookup.roleTitle(option.roleId)}:{" "}
                {option.skillId ? `${option.skillId} の支援` : "最終レビュー"} —{" "}
                {lookup.personName(option.expertPersonId)}（
                {SUPPORT_TYPE_LABEL[option.supportType]}）
                <span className="tste-tag tste-tag--pending">承諾が必要</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="tste-muted">
            現在利用できる代替 Expert の候補はありません。
          </p>
        )}
        {impact.uncoveredNeeds.length > 0 ? (
          <div className="tste-warning" role="status">
            <strong>カバーできていない点</strong>
            <ul className="tste-plain-list">
              {impact.uncoveredNeeds.map((need) => (
                <li key={need}>{need}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {impact.additionalReviewRequirements.length > 0 ? (
          <>
            <h4>追加のレビュー要件</h4>
            <ul className="tste-plain-list">
              {impact.additionalReviewRequirements.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </>
        ) : null}
        <p className="tste-muted tste-note">
          Expert
          の支援は、本人が支援可能と申告した範囲のみです。承諾を得るまで確定した工数には数えません。
        </p>
      </Section>

      {impact.operatingImprovement ? (
        <OperatingPanel
          improvement={impact.operatingImprovement}
          lookup={lookup}
        />
      ) : null}
    </>
  );
}

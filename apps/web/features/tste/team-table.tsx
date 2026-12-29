import type { Scenario, StoredRun } from "../../lib/api/tste";
import {
  EVIDENCE_LEVEL_LABEL,
  SKILL_STATUS_PRESENTATION,
  SUPPORT_TYPE_LABEL,
} from "./labels";
import type { RunLookup } from "./lookup";
import { StatusBadge } from "./status-badge";

export function TeamTable({
  scenario,
  stored,
  lookup,
}: {
  scenario: Scenario;
  stored: StoredRun;
  lookup: RunLookup;
}) {
  return (
    <div className="tste-table-wrap">
      <table className="tste-table tste-table--stack">
        <caption className="sr-only">
          シナリオ {scenario.scenarioId} のチーム構成。Role
          ごとの担当・Evidence・支援を示します。
        </caption>
        <thead>
          <tr>
            <th scope="col">Role</th>
            <th scope="col">担当</th>
            <th scope="col">Evidence（要求水準に対する確認状況）</th>
            <th scope="col">支援・レビュー</th>
          </tr>
        </thead>
        <tbody>
          {stored.roles.map((role) => {
            const assignment = scenario.proposal.assignments.find(
              (a) => a.roleId === role.roleId,
            );
            const coverage = scenario.evaluation.coverage.find(
              (c) => c.roleId === role.roleId,
            );
            const support = scenario.supportPlan.filter(
              (r) => r.roleId === role.roleId,
            );
            const person = lookup.person(assignment?.personId);
            return (
              <tr key={role.roleId}>
                <th scope="row">
                  <span className="tste-role-title">{role.title}</span>
                  <span className="tste-muted">
                    {role.capacityHoursPerWeek}h/週
                    {role.isCritical ? "・必須" : "・任意"}
                  </span>
                </th>
                <td data-label="担当">
                  {assignment && person ? (
                    <>
                      <span className="tste-person">{person.pseudonym}</span>
                      <span className="tste-muted">{person.currentRole}</span>
                      {assignment.isStretch ? (
                        <span className="tste-tag tste-tag--tradeoff">
                          Stretch（レビュー付き）
                        </span>
                      ) : null}
                    </>
                  ) : (
                    <span className="tste-muted">
                      未配置{role.isCritical ? "" : "（任意 Role）"}
                    </span>
                  )}
                </td>
                <td data-label="Evidence">
                  {coverage && coverage.skills.length > 0 ? (
                    <ul className="tste-skill-list">
                      {coverage.skills.map((skill) => (
                        <li key={skill.skillId}>
                          <code>{skill.skillId}</code>
                          <span className="tste-muted">
                            要求 {EVIDENCE_LEVEL_LABEL[skill.requiredLevel]}
                            {skill.verifiedLevel
                              ? `・検証済み ${EVIDENCE_LEVEL_LABEL[skill.verifiedLevel]}`
                              : ""}
                            {skill.severity === "soft" ? "・参考" : ""}
                          </span>
                          <StatusBadge
                            presentation={
                              SKILL_STATUS_PRESENTATION[skill.status]
                            }
                          />
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <span className="tste-muted">—</span>
                  )}
                </td>
                <td data-label="支援・レビュー">
                  {support.length === 0 ? (
                    <span className="tste-muted">—</span>
                  ) : (
                    <ul className="tste-plain-list">
                      {support.map((request) => {
                        const offer = lookup.offer(request.offerId);
                        return (
                          <li key={request.requestId}>
                            {lookup.personName(offer?.expertPersonId)}
                            <span className="tste-muted">
                              {offer
                                ? ` ${SUPPORT_TYPE_LABEL[offer.supportType]}`
                                : ""}
                              ・{request.hoursPerWeek}h/週
                            </span>
                            {request.acceptanceStatus === "accepted" ? (
                              <span className="tste-tag tste-tag--ok">
                                承諾済み
                              </span>
                            ) : (
                              <span className="tste-tag tste-tag--pending">
                                承諾待ち
                              </span>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

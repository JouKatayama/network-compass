import type { Scenario } from "../../lib/api/tste";
import { SUPPORT_TYPE_LABEL } from "./labels";
import type { RunLookup } from "./lookup";

/** Role ↔ Expert support relations. Only person-declared offers appear; no relationship data. */
export function SupportPanel({
  scenario,
  lookup,
}: {
  scenario: Scenario;
  lookup: RunLookup;
}) {
  return (
    <section aria-labelledby="tste-support-heading" className="tste-card">
      <h3 id="tste-support-heading">支援関係（Expert / Mentor）</h3>
      {scenario.supportPlan.length === 0 ? (
        <p className="tste-muted">
          この案で想定する Expert の支援はありません。
        </p>
      ) : (
        <ul className="tste-support-list">
          {scenario.supportPlan.map((request) => {
            const offer = lookup.offer(request.offerId);
            const accepted = request.acceptanceStatus === "accepted";
            return (
              <li
                className={`tste-support ${accepted ? "" : "tste-support--pending"}`}
                key={request.requestId}
              >
                <span className="tste-support-role">
                  {lookup.roleTitle(request.roleId)}
                </span>
                <span aria-hidden="true" className="tste-support-line">
                  {accepted ? "───" : "┄┄┄"}
                </span>
                <span className="tste-support-expert">
                  {lookup.personName(offer?.expertPersonId)}
                  <span className="tste-muted">
                    {offer ? ` ${SUPPORT_TYPE_LABEL[offer.supportType]}` : ""}・
                    {request.hoursPerWeek}h/週
                  </span>
                </span>
                <span
                  className={`tste-tag tste-tag--${accepted ? "ok" : "pending"}`}
                >
                  {accepted ? "承諾済み" : "承諾待ち（確定工数に含めない）"}
                </span>
              </li>
            );
          })}
        </ul>
      )}
      <p className="tste-muted tste-note">
        本人が支援可能と申告した Expert
        のみを表示します。この画面は人間関係のデータを使っていません。
      </p>
    </section>
  );
}

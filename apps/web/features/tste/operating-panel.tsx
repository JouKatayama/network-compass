import type { OperatingImprovement } from "../../lib/api/tste";
import type { RunLookup } from "./lookup";

export function OperatingPanel({
  improvement,
  lookup,
}: {
  improvement: OperatingImprovement;
  lookup: RunLookup;
}) {
  return (
    <section aria-labelledby="tste-operating-heading" className="tste-card">
      <h3 id="tste-operating-heading">
        現行チームの運営改善案（人員は変更しません）
      </h3>
      <p className="tste-muted tste-note">{improvement.note}</p>
      <ul className="tste-plain-list tste-inline-list">
        {improvement.baseAssignments.map((a) => (
          <li key={a.roleId}>
            {lookup.roleTitle(a.roleId)}: {lookup.personName(a.personId)}
          </li>
        ))}
      </ul>
      <p className="tste-muted">
        {improvement.friction.distinctLocations} 拠点・拠点をまたぐ依存{" "}
        {improvement.friction.crossLocationDependencies} 件
        {improvement.friction.minCoreOverlapHours === null
          ? ""
          : `・最短のコアタイム重複 ${improvement.friction.minCoreOverlapHours} 時間`}
      </p>
      {improvement.actions.length === 0 ? (
        <p className="tste-muted">提案できる運営上の改善はありません。</p>
      ) : (
        <ol className="tste-actions">
          {improvement.actions.map((action) => (
            <li key={`${action.topic}-${action.action}`}>
              <strong>{action.topic}</strong>
              <span>{action.action}</span>
              <span className="tste-muted">理由: {action.rationale}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

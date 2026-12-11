import type { Scenario, StoredRun } from "../../lib/api/tste";
import { FEASIBILITY_LABEL, purposesLabel } from "./labels";
import type { RunLookup } from "./lookup";
import { metricRows } from "./tradeoff-panel";

export function ComparePanel({
  scenarios,
  stored,
  lookup,
  onRemove,
}: {
  scenarios: Scenario[];
  stored: StoredRun;
  lookup: RunLookup;
  onRemove(scenarioId: string): void;
}) {
  if (scenarios.length < 2) {
    return (
      <section aria-labelledby="tste-compare-heading" className="tste-card">
        <h3 id="tste-compare-heading">案の比較</h3>
        <p className="tste-muted">
          「この案を比較」で2案以上（最大3案）を選ぶと、構成と指標の違いを並べて確認できます。
        </p>
      </section>
    );
  }
  const metricTable = scenarios.map((s) => metricRows(s.metrics));
  return (
    <section aria-labelledby="tste-compare-heading" className="tste-card">
      <h3 id="tste-compare-heading">案の比較（{scenarios.length} 案）</h3>
      <div className="tste-table-wrap">
        <table className="tste-table tste-compare-table">
          <thead>
            <tr>
              <th scope="col">項目</th>
              {scenarios.map((s) => (
                <th key={s.scenarioId} scope="col">
                  {purposesLabel(s.purposes)}
                  <span className="tste-muted">{s.scenarioId}</span>
                  <button
                    className="tste-link-button"
                    onClick={() => onRemove(s.scenarioId)}
                    type="button"
                  >
                    比較から外す
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">判定</th>
              {scenarios.map((s) => (
                <td key={s.scenarioId}>
                  {FEASIBILITY_LABEL[s.evaluation.feasibility]}
                </td>
              ))}
            </tr>
            {stored.roles.map((role) => {
              const names = scenarios.map((s) =>
                lookup.personName(
                  s.proposal.assignments.find((a) => a.roleId === role.roleId)
                    ?.personId,
                ),
              );
              const differs = new Set(names).size > 1;
              return (
                <tr
                  className={differs ? "tste-differs" : undefined}
                  key={role.roleId}
                >
                  <th scope="row">{role.title}</th>
                  {names.map((name, index) => (
                    <td key={scenarios[index]?.scenarioId}>
                      {name}
                      {differs ? (
                        <span className="sr-only">（案により異なる）</span>
                      ) : null}
                    </td>
                  ))}
                </tr>
              );
            })}
            {(metricTable[0] ?? []).map((row, rowIndex) => {
              const values = metricTable.map(
                (rows) => rows[rowIndex]?.value ?? "",
              );
              const differs = new Set(values).size > 1;
              return (
                <tr
                  className={differs ? "tste-differs" : undefined}
                  key={row.label}
                >
                  <th scope="row">{row.label}</th>
                  {values.map((value, index) => (
                    <td key={scenarios[index]?.scenarioId}>
                      {value}
                      {differs ? (
                        <span className="sr-only">（案により異なる）</span>
                      ) : null}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="tste-muted tste-note">
        色付きの行は、案によって値が異なる項目です。
      </p>
    </section>
  );
}

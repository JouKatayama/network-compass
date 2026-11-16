import type { Scenario } from "../../lib/api/tste";
import { FEASIBILITY_LABEL, STATUS_PRESENTATION, reasonNote } from "./labels";
import type { RunLookup } from "./lookup";
import { StatusBadge } from "./status-badge";

function feasibilityTone(feasibility: Scenario["evaluation"]["feasibility"]): string {
  if (feasibility === "feasible") return "ok";
  if (feasibility === "infeasible") return "violation";
  return "pending";
}

export function ConstraintPanel({
  scenario,
  lookup,
}: {
  scenario: Scenario;
  lookup: RunLookup;
}) {
  const { counts, feasibility, results } = scenario.evaluation;
  const open = results.filter((r) => r.status !== "passed");
  return (
    <section aria-labelledby="tste-constraint-heading" className="tste-card">
      <h3 id="tste-constraint-heading">必須条件の判定</h3>
      <p
        className={`tste-feasibility tste-feasibility--${feasibilityTone(feasibility)}`}
        role="status"
      >
        {FEASIBILITY_LABEL[feasibility]}
      </p>
      <ul className="tste-counts">
        <li>充足 {counts.passed}</li>
        <li>確認待ち {counts.pendingConfirmation}</li>
        <li>承認待ち {counts.requiresApproval}</li>
        <li>違反 {counts.failed}</li>
      </ul>
      {open.length === 0 ? (
        <p className="tste-muted">未解決の条件はありません。</p>
      ) : (
        <ul className="tste-open-list">
          {open.map((r) => (
            <li key={r.constraintId}>
              <StatusBadge presentation={STATUS_PRESENTATION[r.status]} />{" "}
              <span>
                {r.roleId ? `${lookup.roleTitle(r.roleId)}: ` : ""}
                {r.message}
              </span>
              {reasonNote(r.status, r.reasonCode) ? (
                <span className="tste-muted"> （{reasonNote(r.status, r.reasonCode)}）</span>
              ) : null}
              {r.remedies.length > 0 ? (
                <details>
                  <summary>対応案</summary>
                  <ul className="tste-plain-list">
                    {r.remedies.map((remedy) => (
                      <li key={remedy}>{remedy}</li>
                    ))}
                  </ul>
                </details>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

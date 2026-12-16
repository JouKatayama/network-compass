// UI-06: where each of the six design purposes stands in this run, read from what the API
// returned. Nothing here picks a winner: the chips are in the fixed S1 to S6 order, all alike.

import type { ScenarioPurpose, StoredRun } from "../../lib/api/tste";
import { PURPOSE_LABEL } from "./labels";

export const PURPOSE_ORDER: readonly ScenarioPurpose[] = [
  "delivery",
  "balanced",
  "growth",
  "opportunity",
  "resilience",
  "realign",
];

export type PurposeState = "made" | "not_made" | "not_in_run";

export const STATE_LABEL: Record<PurposeState, string> = {
  made: "この実行で作成",
  not_made: "作れなかった",
  not_in_run: "この実行の対象外",
};

export function purposeState(
  run: StoredRun["run"],
  purpose: ScenarioPurpose,
): PurposeState {
  if (run.scenarios.some((s) => s.purposes.includes(purpose))) return "made";
  if (run.unavailablePurposes.some((u) => u.purpose === purpose))
    return "not_made";
  return "not_in_run";
}

export function ScenarioStatusStrip({ stored }: { stored: StoredRun }) {
  return (
    <section
      aria-labelledby="tste-status-heading"
      className="tste-card tste-status-strip"
    >
      <h2 id="tste-status-heading">設計シナリオ（S1〜S6）</h2>
      <ol className="tste-status-list">
        {PURPOSE_ORDER.map((purpose, i) => {
          const state = purposeState(stored.run, purpose);
          return (
            <li
              data-state={state}
              data-testid={`tste-status-${purpose}`}
              key={purpose}
            >
              <strong>
                S{i + 1} {PURPOSE_LABEL[purpose]}
              </strong>
              <span className="tste-muted">
                {STATE_LABEL[state]}
                {state === "not_made"
                  ? "（理由は「生成できなかった目的」に）"
                  : ""}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="tste-muted tste-note">
        「対象外」は、この環境で有効になっていない目的か、まだ作られていない目的です。どの案が良いかは、このツールは決めません。
      </p>
    </section>
  );
}

const GUARDRAILS = [
  "配置や人事を自動で決めない",
  "最終の判断は、権限を持つ人が行う",
  "承認されていない外部の仕組みとはつながない",
  "つながりのグラフ（関係の強さ・交流）は、チーム設計の計算に使わない",
  "合成データで確かめる（実配置への書き込みなし）",
];

export function GuardrailStrip() {
  return (
    <section
      aria-labelledby="tste-guardrail-heading"
      className="tste-card tste-guardrails"
    >
      <h2 id="tste-guardrail-heading">守っていること</h2>
      <ul>
        {GUARDRAILS.map((g) => (
          <li key={g}>{g}</li>
        ))}
      </ul>
    </section>
  );
}

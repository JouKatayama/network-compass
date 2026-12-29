"use client";

import {
  getTsteActor,
  getTsteRole,
  subscribeTsteIdentity,
  type ConfirmationResponse,
  type DecisionView,
  type TsteRole,
} from "../../lib/api/tste";
import { useSyncExternalStore } from "react";
import {
  DECISION_KIND_LABEL,
  DECISION_STATUS_LABEL,
  FEASIBILITY_LABEL,
  SLOT_REANSWER_NOTE,
  SLOT_STATE,
  formatDateTime,
  slotLabel,
} from "./labels";
import type { RunLookup } from "./lookup";
import { StatusBadge } from "./status-badge";

const ROLE_NAME: Record<TsteRole, string> = {
  admin: "管理者",
  member: "メンバー",
  pl: "PL",
  staffing: "Staffing",
  tno_hr: "T&O / HR",
};

/** The slot this viewer may answer, mirroring the server rule (which is what really enforces it). */
function canAnswer(slot: string, role: TsteRole, actor: string): boolean {
  if (slot === "pl") return role === "pl";
  if (slot === "staffing") return role === "staffing";
  return role === "member" && slot === `member:${actor}`;
}

export function DecisionLog({
  decisions,
  lookup,
  busy,
  onAnswer,
}: {
  decisions: DecisionView[];
  lookup: RunLookup;
  busy: boolean;
  onAnswer(
    decisionId: string,
    slot: string,
    response: ConfirmationResponse,
  ): void;
}) {
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const actor = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteActor,
    () => "",
  );

  if (decisions.length === 0) {
    return <p className="tste-muted">まだ判断は記録されていません。</p>;
  }
  return (
    <ol className="tste-decision-list">
      {decisions.map((view) => {
        const d = view.decision;
        return (
          <li className="tste-decision" key={d.decisionId}>
            <p className="tste-decision-head">
              <strong>{DECISION_KIND_LABEL[d.kind]}</strong>
              <span className="tste-tag tste-tag--tradeoff">
                {DECISION_STATUS_LABEL[view.status]}
              </span>
              <span className="tste-muted">
                {formatDateTime(d.createdAt)}・{ROLE_NAME[d.decidedByRole]}
                {d.decidedById ? `（${d.decidedById}）` : ""}
              </span>
            </p>
            {d.scenarioId ? (
              <p className="tste-muted">対象の案: {d.scenarioId}</p>
            ) : (
              <p className="tste-muted">対象の案: 全体</p>
            )}
            {d.rationale ? (
              <p className="tste-rationale">{d.rationale}</p>
            ) : null}

            {d.override ? (
              <div className="tste-override">
                <strong>AI の案からの変更（Override）</strong>
                <ul className="tste-plain-list">
                  {d.override.changes.map((c) => (
                    <li key={c.roleId}>
                      {lookup.roleTitle(c.roleId)}:{" "}
                      {lookup.personName(c.beforePersonId)} →{" "}
                      {lookup.personName(c.afterPersonId)}
                    </li>
                  ))}
                </ul>
                <span className="tste-muted">
                  変更後の判定: {FEASIBILITY_LABEL[d.override.feasibility]}
                </span>
              </div>
            ) : null}

            {view.hasOpenConditions ? (
              <details>
                <summary>
                  判断時点で未解決だった条件（{d.openConditions.length}件）
                </summary>
                <ul className="tste-plain-list">
                  {d.openConditions.map((text) => (
                    <li key={text}>{text}</li>
                  ))}
                </ul>
                <p className="tste-muted">
                  合意が揃っても、これらの確認・承認は既存の Staffing
                  プロセスで必要です。
                </p>
              </details>
            ) : null}

            {view.slots.length > 0 ? (
              <ul className="tste-slots" aria-label="必要な確認">
                {view.slots.map((s) => (
                  <li key={s.slot}>
                    <span>{slotLabel(s.slot, lookup.personName)}</span>
                    <StatusBadge
                      presentation={SLOT_STATE[s.state] ?? SLOT_STATE.pending!}
                    />
                    {canAnswer(s.slot, role, actor) ? (
                      <span className="tste-slot-actions">
                        <button
                          disabled={busy}
                          onClick={() =>
                            onAnswer(d.decisionId, s.slot, "confirm")
                          }
                          type="button"
                        >
                          確認する
                        </button>
                        <button
                          disabled={busy}
                          onClick={() =>
                            onAnswer(d.decisionId, s.slot, "decline")
                          }
                          type="button"
                        >
                          辞退する
                        </button>
                        {s.state !== "pending" ? (
                          <span
                            className="tste-muted"
                            data-testid="tste-slot-reanswer"
                          >
                            {SLOT_REANSWER_NOTE}
                          </span>
                        ) : null}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}
            <p className="tste-muted tste-note">
              この記録は人事・Staffing
              システムへ反映されません。実際の配置は既存の正式なプロセスで行います。
            </p>
          </li>
        );
      })}
    </ol>
  );
}

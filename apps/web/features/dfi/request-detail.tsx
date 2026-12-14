"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  actOnRequest,
  dfiErrorText,
  fetchHistory,
  fetchRequest,
  type RequestAction,
  type RequestView,
  type RiskFlag,
} from "../../lib/api/dfi";
import { StatusBadge } from "../tste/status-badge";
import {
  EVENT_LABEL,
  LEVEL_LABEL,
  OVERDUE_PRESENTATION,
  OWNER_LABEL,
  REASON_LABEL,
  RISK_LABEL,
  STATUS_PRESENTATION,
  decisionTypeLabel,
  formatDateTime,
} from "./labels";
import {
  JudgmentFields,
  localInput,
  optionsProblem,
  parseOptions,
} from "./new-request-form";

const UNCONFIRMED = "情報未確認";

const NOT_REVIEWABLE_NOTE = (view: RequestView): string | null => {
  const c = view.request.classification;
  if (!view.isMine || !c) return null;
  if (c.state === "needs_policy_review")
    return "該当するポリシーが無い（または衝突している）ため、この道具では審査できません。ポリシーの確認が必要です。";
  if (c.proposedLevel === "l4")
    return "正式な承認の導線に回す種類のため、この道具では記録できません。";
  return null;
};

function DecisionBrief({ view }: { view: RequestView }) {
  const r = view.request;
  const c = r.classification;
  return (
    <section aria-labelledby="dfi-brief" className="tste-card">
      <h3 id="dfi-brief">Decision Brief</h3>
      <div className="dfi-brief-group">
        <h4>何を判断するか</h4>
        <dl className="tste-dl">
          <dt>判断してほしいこと</dt>
          <dd>{r.question}</dd>
          <dt>目的</dt>
          <dd>{r.purpose ?? UNCONFIRMED}</dd>
          <dt>判断の種類</dt>
          <dd>{decisionTypeLabel(r.decisionType)}</dd>
          <dt>案件 / タスク</dt>
          <dd>
            {r.projectRef}
            {r.taskRef ? ` / ${r.taskRef}` : ""}
          </dd>
        </dl>
      </div>

      <div className="dfi-brief-group">
        <h4>選択肢と根拠</h4>
        <dl className="tste-dl">
          <dt>選択肢</dt>
          <dd>
            {r.options.length ? (
              <>
                <ul className="tste-muted-list">
                  {r.options.map((o) => (
                    <li key={o}>{o}</li>
                  ))}
                </ul>
                <span className="tste-muted">
                  同格に並べています。このツールは、どれが推奨かを決めません。
                </span>
              </>
            ) : (
              "登録なし"
            )}
          </dd>
          <dt>出典</dt>
          <dd>
            {view.sources.length ? (
              <ul className="tste-muted-list">
                {view.sources.map((s) => (
                  <li key={s.sourceId}>{s.title}</li>
                ))}
              </ul>
            ) : (
              "添付なし"
            )}
          </dd>
        </dl>
      </div>

      <div className="dfi-brief-group">
        <h4>リスクと期限</h4>
        <dl className="tste-dl">
          <dt>条件</dt>
          <dd>
            {r.riskFlags.length
              ? r.riskFlags.map((f) => RISK_LABEL[f]).join("・")
              : "なし"}
          </dd>
          <dt>期限</dt>
          <dd>
            {formatDateTime(r.dueAt)}{" "}
            {view.overdue ? (
              <StatusBadge presentation={OVERDUE_PRESENTATION} />
            ) : null}
          </dd>
          <dt>判断しない場合の影響</dt>
          <dd>{r.impactIfUndecided ?? UNCONFIRMED}</dd>
        </dl>
      </div>

      <div className="dfi-brief-group">
        <h4>段階と権限</h4>
        <dl className="tste-dl">
          <dt>分類（ポリシー版 {c?.policyVersion ?? "—"}）</dt>
          <dd>
            {!c
              ? "提出すると分類されます。"
              : c.state === "needs_policy_review"
                ? "未確定（ポリシーの確認が必要）"
                : c.proposedLevel
                  ? LEVEL_LABEL[c.proposedLevel]
                  : "未確定"}
            {c?.ownerRole
              ? `（担当: ${OWNER_LABEL[c.ownerRole] ?? c.ownerRole}${
                  c.escalationOwnerRole
                    ? ` / 次の担当: ${OWNER_LABEL[c.escalationOwnerRole] ?? c.escalationOwnerRole}`
                    : ""
                }）`
              : ""}
          </dd>
          {c?.reasonCodes.length ? (
            <>
              <dt>理由</dt>
              <dd>{c.reasonCodes.map((x) => REASON_LABEL[x]).join("・")}</dd>
            </>
          ) : null}
          <dt>まだ確認が必要なこと</dt>
          <dd>
            {c?.unresolvedConditions.length
              ? c.unresolvedConditions.join("・")
              : "登録された条件はありません"}
          </dd>
          <dt>版</dt>
          <dd>第 {r.revision} 版</dd>
          {r.reviewNote ? (
            <>
              <dt>審査者からの一言</dt>
              <dd>{r.reviewNote}</dd>
            </>
          ) : null}
        </dl>
      </div>
      <p className="tste-muted tste-note">
        出典は、あなたが読める資料だけを表示します。権限が外れた資料は、その時点で表示されなくなります。
      </p>
    </section>
  );
}

function History({ id }: { id: string }) {
  const history = useQuery({
    queryFn: ({ signal }) => fetchHistory(id, signal),
    queryKey: ["dfi-history", id],
    staleTime: 0,
  });
  return (
    <section aria-labelledby="dfi-history" className="tste-card">
      <h3 id="dfi-history">状態の履歴</h3>
      {history.isError ? (
        <p className="tste-error" role="alert">
          {dfiErrorText(history.error, "履歴を読み込めませんでした。")}
        </p>
      ) : null}
      {history.data?.length === 0 ? (
        <p className="tste-muted">まだ提出されていません。</p>
      ) : null}
      {history.data?.length ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">状態の履歴（古い順）</caption>
            <thead>
              <tr>
                <th scope="col">日時</th>
                <th scope="col">操作</th>
                <th scope="col">操作者</th>
                <th scope="col">状態の変化</th>
                <th scope="col">版</th>
              </tr>
            </thead>
            <tbody>
              {history.data.map((e) => (
                <tr key={`${e.occurredAt}-${e.eventType}-${e.revision}`}>
                  <td>{formatDateTime(e.occurredAt)}</td>
                  <td>{EVENT_LABEL[e.eventType] ?? e.eventType}</td>
                  <td>
                    {e.actorRef}
                    {e.delegationId ? (
                      <span className="tste-muted">
                        代理（委任 {e.delegationId}）
                      </span>
                    ) : null}
                  </td>
                  <td>
                    {STATUS_PRESENTATION[e.oldStatus].label} →{" "}
                    {STATUS_PRESENTATION[e.newStatus].label}
                  </td>
                  <td>{e.revision}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <p className="tste-muted tste-note">
        履歴には、いつ・誰が・どの状態に変えたかだけを残します。書かれた問いや理由の本文は残しません。
      </p>
    </section>
  );
}

export function RequestDetail({ id }: { id: string }) {
  const queryClient = useQueryClient();
  // Once a reviewer records an outcome the request leaves their view (it is no longer open),
  // so the result is kept from the answer instead of asking the server again.
  const [finished, setFinished] = useState<RequestView | null>(null);
  const detail = useQuery({
    enabled: finished === null,
    queryFn: ({ signal }) => fetchRequest(id, signal),
    queryKey: ["dfi-request", id],
    staleTime: 0,
  });
  const [reason, setReason] = useState("");
  const [answer, setAnswer] = useState<null | {
    question: string;
    decisionType: string;
    riskFlags: RiskFlag[];
    dueAt: string;
    optionsText: string;
    sourceRefs: string[];
    purpose: string;
    impactIfUndecided: string;
  }>(null);

  const act = useMutation({
    mutationFn: (action: RequestAction) => actOnRequest(id, action),
    onSuccess: (updated) => {
      setReason("");
      setAnswer(null);
      void queryClient.invalidateQueries({ queryKey: ["dfi-requests"] });
      if (updated.isMine) {
        void queryClient.invalidateQueries({ queryKey: ["dfi-request", id] });
        void queryClient.invalidateQueries({ queryKey: ["dfi-history", id] });
      } else {
        setFinished(updated);
      }
    },
  });

  if (detail.isError && !finished)
    return (
      <p className="tste-error" role="alert">
        {dfiErrorText(detail.error, "依頼を読み込めませんでした。")}
      </p>
    );
  const current = finished ?? detail.data;
  if (!current)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );

  const view = current;
  const r = view.request;
  const mine = view.isMine;
  const busy = act.isPending;
  const hasReason = reason.trim().length > 0;
  const blockedNote = NOT_REVIEWABLE_NOTE(view);
  const run = (action: RequestAction) => act.mutate(action);

  return (
    <div aria-label="依頼の詳細" className="tste-stack" role="region">
      <section className="tste-card">
        <p>
          <StatusBadge presentation={STATUS_PRESENTATION[r.status]} />{" "}
          <span className="tste-muted">
            {mine ? "あなたの依頼" : `依頼者: ${r.requesterRef}`}
          </span>
        </p>
        <p className="tste-warning" role="note">
          {view.disclaimer}
        </p>
      </section>

      {finished ? (
        <p className="tste-card" role="status">
          操作を記録しました。状態が変わったため、この画面はここで固定されます。最新の状態は一覧から開き直してください。審査が終わった依頼は、依頼者だけが見られます。
        </p>
      ) : null}

      <DecisionBrief view={view} />

      <section aria-labelledby="dfi-actions" className="tste-card">
        <h3 id="dfi-actions">できる操作</h3>
        {blockedNote ? (
          <p className="tste-muted tste-note" role="note">
            {blockedNote}
          </p>
        ) : null}

        {mine && r.status === "draft" ? (
          <div className="tste-actions-row">
            <button
              disabled={busy}
              onClick={() => run({ kind: "submit" })}
              type="button"
            >
              提出する
            </button>
            <button
              disabled={busy}
              onClick={() => run({ kind: "cancel" })}
              type="button"
            >
              取り消す
            </button>
          </div>
        ) : null}

        {mine && r.status === "needs_information" ? (
          answer ? (
            <>
              <JudgmentFields
                {...answer}
                idPrefix="dfi-answer"
                onChange={(next) => setAnswer({ ...answer, ...next })}
              />
              <div className="tste-actions-row">
                <button
                  disabled={
                    busy ||
                    !answer.question.trim() ||
                    !answer.dueAt ||
                    optionsProblem(answer.optionsText) !== null
                  }
                  onClick={() =>
                    run({
                      content: {
                        decisionType: answer.decisionType,
                        dueAt: new Date(answer.dueAt).toISOString(),
                        options: parseOptions(answer.optionsText),
                        question: answer.question.trim(),
                        riskFlags: answer.riskFlags,
                        sourceRefs: answer.sourceRefs,
                        ...(answer.purpose.trim()
                          ? { purpose: answer.purpose.trim() }
                          : {}),
                        ...(answer.impactIfUndecided.trim()
                          ? {
                              impactIfUndecided:
                                answer.impactIfUndecided.trim(),
                            }
                          : {}),
                      },
                      kind: "resubmit",
                    })
                  }
                  type="button"
                >
                  修正して再提出する
                </button>
              </div>
            </>
          ) : (
            <div className="tste-actions-row">
              <button
                disabled={busy}
                onClick={() =>
                  setAnswer({
                    decisionType: r.decisionType,
                    dueAt: localInput(new Date(r.dueAt)),
                    optionsText: r.options.join("\n"),
                    question: r.question,
                    riskFlags: r.riskFlags,
                    sourceRefs: r.sourceRefs,
                    purpose: r.purpose ?? "",
                    impactIfUndecided: r.impactIfUndecided ?? "",
                  })
                }
                type="button"
              >
                情報を足して再提出する
              </button>
            </div>
          )
        ) : null}

        {mine &&
        [
          "pending_review",
          "needs_information",
          "escalation_requested",
        ].includes(r.status) ? (
          <div className="tste-actions-row">
            <button
              disabled={busy}
              onClick={() => run({ kind: "withdraw" })}
              type="button"
            >
              取り下げる
            </button>
            {r.status === "pending_review" ? (
              <button
                disabled={busy || !view.overdue}
                onClick={() =>
                  run({ kind: "escalate", reason: "due_date_passed" })
                }
                type="button"
              >
                期限超過のため、次の担当に依頼する
              </button>
            ) : null}
            {r.status === "pending_review" && !view.overdue ? (
              <span className="tste-muted">
                期限を過ぎると、次の担当に依頼できます。待つだけでは合意にはなりません。
              </span>
            ) : null}
          </div>
        ) : null}

        {view.canReview ? (
          <>
            {view.viaDelegation ? (
              <p className="tste-warning" role="note">
                記録された委任（{view.viaDelegation}
                ）に基づく、代理としての審査です。委任の範囲は案件・レベル・期間で限られ、記録には代理であることが残ります。
              </p>
            ) : null}
            <p className="tste-warning" role="note">
              ここで記録するのは「判断の記録」です。正式な承認ではなく、ほかのシステムへは何も送られません。
            </p>
            <label className="tste-field">
              <span>理由・コメント（見送りと情報の依頼では必須）</span>
              <textarea
                aria-label="理由・コメント"
                maxLength={500}
                onChange={(e) => setReason(e.target.value)}
                rows={3}
                value={reason}
              />
            </label>
            <div className="tste-actions-row">
              <button
                disabled={busy}
                onClick={() =>
                  run({
                    expectedRevision: r.revision,
                    kind: "record-agreement",
                  })
                }
                type="button"
              >
                合意を記録する
              </button>
              <button
                disabled={busy || !hasReason}
                onClick={() =>
                  run({
                    expectedRevision: r.revision,
                    kind: "record-decline",
                    reason: reason.trim(),
                  })
                }
                type="button"
              >
                見送りを記録する
              </button>
              <button
                disabled={busy || !hasReason}
                onClick={() =>
                  run({ kind: "request-info", reason: reason.trim() })
                }
                type="button"
              >
                情報を依頼する
              </button>
              {!hasReason ? (
                <span className="tste-muted">
                  理由を入力すると、見送りと情報の依頼ができます。
                </span>
              ) : null}
            </div>
          </>
        ) : null}

        {!mine && !view.canReview ? (
          <p className="tste-muted">いまできる操作はありません。</p>
        ) : null}
        {act.isError ? (
          <p className="tste-error" role="alert">
            {dfiErrorText(act.error, "操作に失敗しました。")}
          </p>
        ) : null}
      </section>

      {mine ? <History id={id} /> : null}
    </div>
  );
}

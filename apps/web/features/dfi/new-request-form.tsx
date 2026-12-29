"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  createRequest,
  dfiErrorText,
  fetchSources,
  type RiskFlag,
  type RequestView,
} from "../../lib/api/dfi";
import { DECISION_TYPES, RISK_LABEL } from "./labels";

const FLAGS = Object.keys(RISK_LABEL) as RiskFlag[];

export function localInput(date: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}T${p(date.getHours())}:${p(date.getMinutes())}`;
}

export const MAX_OPTIONS = 5;
export const MAX_BRIEF_TEXT = 500;

/** One option per line; blank lines are ignored. */
export function parseOptions(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
}

export function optionsProblem(text: string): string | null {
  const options = parseOptions(text);
  if (options.length > MAX_OPTIONS)
    return `選択肢は ${MAX_OPTIONS} つまでです。`;
  if (new Set(options).size !== options.length)
    return "同じ選択肢が重複しています。";
  if (options.some((o) => o.length > 500))
    return "1 つの選択肢は 500 文字までです。";
  return null;
}

export function inTwoDays(): string {
  return localInput(new Date(Date.now() + 2 * 24 * 60 * 60 * 1000));
}

/** The shared fields of a request, used both to create one and to answer a question about it. */
export function JudgmentFields({
  question,
  decisionType,
  riskFlags,
  dueAt,
  optionsText,
  sourceRefs,
  purpose,
  impactIfUndecided,
  onChange,
  idPrefix,
}: {
  question: string;
  decisionType: string;
  riskFlags: RiskFlag[];
  dueAt: string;
  optionsText: string;
  sourceRefs: string[];
  purpose: string;
  impactIfUndecided: string;
  idPrefix: string;
  onChange: (
    next: Partial<{
      question: string;
      decisionType: string;
      riskFlags: RiskFlag[];
      dueAt: string;
      optionsText: string;
      sourceRefs: string[];
      purpose: string;
      impactIfUndecided: string;
    }>,
  ) => void;
}) {
  const sources = useQuery({
    queryFn: ({ signal }) => fetchSources(signal),
    queryKey: ["dfi-sources"],
    staleTime: 0,
  });
  const problem = optionsProblem(optionsText);
  return (
    <>
      <label className="tste-field">
        <span>判断してほしいこと（必須）</span>
        <textarea
          aria-label="判断してほしいこと"
          id={`${idPrefix}-question`}
          maxLength={500}
          onChange={(e) => onChange({ question: e.target.value })}
          rows={3}
          value={question}
        />
      </label>
      <p className="tste-muted tste-note">
        健康・家庭の事情、面談や相談の内容、性格や感情についての推測、顧客や社員の実名は書かないでください。合成データの範囲で使います。
      </p>
      <label className="tste-field">
        <span>目的（任意）</span>
        <textarea
          aria-label="目的"
          id={`${idPrefix}-purpose`}
          maxLength={MAX_BRIEF_TEXT}
          onChange={(e) => onChange({ purpose: e.target.value })}
          rows={2}
          value={purpose}
        />
      </label>
      <label className="tste-field">
        <span>判断しない場合の影響（任意）</span>
        <textarea
          aria-label="判断しない場合の影響"
          id={`${idPrefix}-impact`}
          maxLength={MAX_BRIEF_TEXT}
          onChange={(e) => onChange({ impactIfUndecided: e.target.value })}
          rows={2}
          value={impactIfUndecided}
        />
      </label>
      <p className="tste-muted tste-note">
        この 2
        つは、依頼者と、依頼を読める審査者だけに見えます。履歴・監査・集計には写しません。{" "}
        {MAX_BRIEF_TEXT} 文字までです。
      </p>
      <label className="tste-field">
        <span>選択肢（任意・1 行に 1 つ・最大 {MAX_OPTIONS} つ）</span>
        <textarea
          aria-label="選択肢"
          id={`${idPrefix}-options`}
          onChange={(e) => onChange({ optionsText: e.target.value })}
          placeholder={"例:\n案A: データセットBを追加する\n案B: 今回は見送る"}
          rows={3}
          value={optionsText}
        />
      </label>
      {problem ? (
        <p className="tste-error" role="alert">
          {problem}
        </p>
      ) : null}
      <fieldset className="tste-fieldset">
        <legend>出典（あなたが読める資料から選ぶ）</legend>
        {sources.isError ? (
          <p className="tste-error" role="alert">
            {dfiErrorText(sources.error, "出典を読み込めませんでした。")}
          </p>
        ) : null}
        {sources.data?.length === 0 ? (
          <p className="tste-muted">添付できる出典はありません。</p>
        ) : null}
        <div className="tste-checks">
          {(sources.data ?? []).map((s) => (
            <label className="tste-check" key={s.sourceId}>
              <input
                checked={sourceRefs.includes(s.sourceId)}
                onChange={(e) =>
                  onChange({
                    sourceRefs: e.target.checked
                      ? [...sourceRefs, s.sourceId]
                      : sourceRefs.filter((id) => id !== s.sourceId),
                  })
                }
                type="checkbox"
              />
              {s.title}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="tste-field tste-field--inline">
        <span>判断の種類</span>
        <select
          aria-label="判断の種類"
          onChange={(e) => onChange({ decisionType: e.target.value })}
          value={decisionType}
        >
          {DECISION_TYPES.map((d) => (
            <option key={d.value} value={d.value}>
              {d.label}
            </option>
          ))}
        </select>
      </label>
      <fieldset className="tste-fieldset">
        <legend>当てはまる条件（あれば）</legend>
        <p className="tste-muted tste-note">
          1 つでも選ぶと、この道具では記録せず、正式な承認の導線に回します。
        </p>
        <div className="tste-checks">
          {FLAGS.map((flag) => (
            <label className="tste-check" key={flag}>
              <input
                checked={riskFlags.includes(flag)}
                onChange={(e) =>
                  onChange({
                    riskFlags: e.target.checked
                      ? [...riskFlags, flag]
                      : riskFlags.filter((f) => f !== flag),
                  })
                }
                type="checkbox"
              />
              {RISK_LABEL[flag]}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="tste-field tste-field--inline">
        <span>回答がほしい期限</span>
        <input
          aria-label="期限"
          className="dfi-input"
          onChange={(e) => onChange({ dueAt: e.target.value })}
          type="datetime-local"
          value={dueAt}
        />
      </label>
      <PastDueWarning dueAt={dueAt} />
    </>
  );
}

/** A deadline already behind us is allowed, but said out loud before it is sent (FR-DFI-01.8). */
function PastDueWarning({ dueAt }: { dueAt: string }) {
  const [now] = useState(() => Date.now());
  const at = dueAt ? new Date(dueAt).getTime() : Number.NaN;
  if (!(at < now)) return null;
  return (
    <p className="tste-warning" data-testid="dfi-past-due" role="note">
      この期限は、もう過ぎています。このまま出すと、最初から期限超過として扱われ、すぐに次の担当へ依頼できる状態になります。
    </p>
  );
}

export function NewRequestForm({
  onCreated,
}: {
  onCreated: (view: RequestView) => void;
}) {
  const queryClient = useQueryClient();
  const [projectRef, setProjectRef] = useState("project-demo-a");
  const [taskRef, setTaskRef] = useState("");
  const [fields, setFields] = useState({
    dueAt: inTwoDays(),
    decisionType: DECISION_TYPES[2]!.value,
    question: "",
    riskFlags: [] as RiskFlag[],
    optionsText: "",
    sourceRefs: [] as string[],
    purpose: "",
    impactIfUndecided: "",
  });

  const create = useMutation({
    mutationFn: () =>
      createRequest({
        decisionType: fields.decisionType,
        dueAt: new Date(fields.dueAt).toISOString(),
        options: parseOptions(fields.optionsText),
        sourceRefs: fields.sourceRefs,
        projectRef: projectRef.trim(),
        question: fields.question.trim(),
        riskFlags: fields.riskFlags,
        ...(fields.purpose.trim() ? { purpose: fields.purpose.trim() } : {}),
        ...(fields.impactIfUndecided.trim()
          ? { impactIfUndecided: fields.impactIfUndecided.trim() }
          : {}),
        ...(taskRef.trim() ? { taskRef: taskRef.trim() } : {}),
      }),
    onSuccess: (view) => {
      setFields((f) => ({
        ...f,
        question: "",
        riskFlags: [],
        optionsText: "",
        sourceRefs: [],
        purpose: "",
        impactIfUndecided: "",
      }));
      void queryClient.invalidateQueries({ queryKey: ["dfi-requests"] });
      onCreated(view);
    },
  });

  const missing =
    !fields.question.trim() ||
    !projectRef.trim() ||
    !fields.dueAt ||
    optionsProblem(fields.optionsText) !== null;

  return (
    <section aria-labelledby="dfi-new" className="tste-card">
      <h2 id="dfi-new">新しい判断の依頼</h2>
      <label className="tste-field tste-field--inline">
        <span>案件</span>
        <input
          aria-label="案件"
          className="dfi-input"
          maxLength={64}
          onChange={(e) => setProjectRef(e.target.value)}
          value={projectRef}
        />
      </label>
      <label className="tste-field tste-field--inline">
        <span>タスク（任意）</span>
        <input
          aria-label="タスク"
          className="dfi-input"
          maxLength={64}
          onChange={(e) => setTaskRef(e.target.value)}
          placeholder="例: task-02"
          value={taskRef}
        />
      </label>
      <JudgmentFields
        {...fields}
        idPrefix="dfi-new"
        onChange={(next) => setFields((f) => ({ ...f, ...next }))}
      />
      {create.isError ? (
        <p className="tste-error" role="alert">
          {dfiErrorText(create.error, "依頼を作れませんでした。")}
        </p>
      ) : null}
      <div className="tste-actions-row">
        <button
          disabled={create.isPending || missing}
          onClick={() => create.mutate()}
          type="button"
        >
          下書きとして作る
        </button>
        <span className="tste-muted">
          提出するまで、ほかの人には見えません。
        </span>
      </div>
    </section>
  );
}

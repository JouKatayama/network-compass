"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  clearTaskPlan,
  dfiErrorText,
  fetchDfiFeatures,
  fetchTasks,
  saveTaskPlan,
  type Continuation,
  type ReadinessReason,
  type TaskView,
} from "../../lib/api/dfi";
import { AppRail } from "../shared/app-rail";
import { IdentitySwitch, useDfiRole } from "./identity-switch";
import { LEVEL_LABEL, WORK_KIND_LABEL } from "./labels";

const UNCONFIRMED = "情報未確認";

type ColumnId = Continuation | "ready";

const REASON_LABEL: Record<ReadinessReason, string> = {
  dependency_cycle: "依存が輪になっている",
  dependency_unknown: "先に終えるべき作業が見つからない、または計画が無い",
  dependency_waiting: "先に終えるべき作業が、判断を待っている",
  kind_unknown: "作業の種類が未指定",
  past_due: "期限を過ぎている",
  plan_missing: "PL の計画（依存・必要な権限・期限）が未記入",
  waits_for_judgment: "判断が出るまで待つ",
};

// One column per way of going on. The order is the order of care: what must wait comes first.
const COLUMNS: {
  id: ColumnId;
  title: string;
  note: string;
}[] = [
  {
    id: "waits_for_judgment",
    note: "判断の結果に依存する作業です。判断が出るまで、進めません。",
    title: "判断を待つ",
  },
  {
    id: "safe_preparation",
    note: "PL が「準備作業」と指定した作業だけです。判断を待たずに進められます。",
    title: "判断を待たずに進められる準備作業",
  },
  {
    id: "unknown_dependency",
    note: "作業の種類を、PL がまだ指定していません。推測せずに止めます。",
    title: "依存が不明のため止める",
  },
  {
    id: "no_pending_judgment",
    note: "いま、待っている判断はありません。進めてよいかは、この画面では確かめません。",
    title: "判断待ちなし",
  },
  {
    id: "ready",
    note: "PL の計画が揃い、先に終えるべき作業に待っている判断が無く、期限内のものだけです。作業そのものが終わったかは、この画面では追いません。",
    title: "実行できる",
  },
];

// A task is in one column only: ready work is shown as ready, whatever else is true of it.
const columnOf = (item: TaskView): ColumnId =>
  item.readiness.state === "ready" ? "ready" : item.continuation;

function PlanForm({ item }: { item: TaskView }) {
  const queryClient = useQueryClient();
  const plan = item.plan;
  const [dependsOn, setDependsOn] = useState(
    (plan?.dependsOn ?? []).join(", "),
  );
  const [level, setLevel] = useState<"l1" | "l2" | "l3">(
    plan?.requiredLevel ?? "l2",
  );
  const [dueOn, setDueOn] = useState(plan?.dueOn ?? "");
  const done = () => queryClient.invalidateQueries({ queryKey: ["dfi-tasks"] });
  const save = useMutation({
    mutationFn: () =>
      saveTaskPlan(item.task.taskId, {
        dependsOn: dependsOn
          .split(/[,、\s]+/)
          .map((s) => s.trim())
          .filter(Boolean),
        dueOn,
        requiredLevel: level,
      }),
    onSuccess: done,
  });
  const clear = useMutation({
    mutationFn: () => clearTaskPlan(item.task.taskId),
    onSuccess: done,
  });
  const id = item.task.taskId;
  const failure = save.error ?? clear.error;
  return (
    <details className="continuity-plan" data-testid="continuity-plan-form">
      <summary>計画を書く・変える（PL）</summary>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <label htmlFor={`${id}-deps`}>
          先に終えるべき作業の ID（コンマ区切り。無ければ空）
        </label>
        <input
          id={`${id}-deps`}
          onChange={(e) => setDependsOn(e.target.value)}
          value={dependsOn}
        />
        <label htmlFor={`${id}-level`}>必要な権限の段階</label>
        <select
          id={`${id}-level`}
          onChange={(e) => setLevel(e.target.value as "l1" | "l2" | "l3")}
          value={level}
        >
          {(["l1", "l2", "l3"] as const).map((l) => (
            <option key={l} value={l}>
              {LEVEL_LABEL[l]}
            </option>
          ))}
        </select>
        <label htmlFor={`${id}-due`}>期限</label>
        <input
          id={`${id}-due`}
          onChange={(e) => setDueOn(e.target.value)}
          required
          type="date"
          value={dueOn}
        />
        <p className="tste-muted tste-note">
          L4（正式な承認）は選べません。書かなければ「不明」で、止まったままです。
        </p>
        <button disabled={save.isPending || !dueOn} type="submit">
          計画を保存する
        </button>{" "}
        {plan ? (
          <button
            disabled={clear.isPending}
            onClick={() => clear.mutate()}
            type="button"
          >
            計画を消す（不明に戻す）
          </button>
        ) : null}
        {failure ? (
          <p className="tste-error" role="alert">
            {dfiErrorText(failure, "保存できませんでした。")}
          </p>
        ) : null}
      </form>
    </details>
  );
}

function TaskCard({ item }: { item: TaskView }) {
  const { task } = item;
  const role = useDfiRole();
  return (
    <li className="tste-card continuity-card" data-testid="continuity-task">
      <p className="continuity-title">{task.title}</p>
      <p className="tste-muted">
        {task.taskId}・{task.projectRef}
      </p>
      <dl className="continuity-facts">
        <div>
          <dt>作業の種類</dt>
          <dd>
            {task.workKind
              ? WORK_KIND_LABEL[task.workKind]
              : "未指定（PL の指定待ち）"}
          </dd>
        </div>
        <div>
          <dt>必要な権限</dt>
          <dd>
            {item.plan ? LEVEL_LABEL[item.plan.requiredLevel] : UNCONFIRMED}
          </dd>
        </div>
        <div>
          <dt>期限</dt>
          <dd>{item.plan ? item.plan.dueOn : UNCONFIRMED}</dd>
        </div>
        <div>
          <dt>ほかの作業への依存</dt>
          <dd>
            {item.plan
              ? item.plan.dependsOn.length
                ? item.plan.dependsOn.join("、")
                : "なし"
              : UNCONFIRMED}
          </dd>
        </div>
        <div>
          <dt>実行できるか</dt>
          <dd data-testid="continuity-readiness">
            {item.readiness.state === "ready"
              ? "実行できる"
              : `${item.readiness.state === "unknown" ? "不明のため止める" : "止める"}：${item.readiness.reasons
                  .map((r) => REASON_LABEL[r])
                  .join("、")}`}
          </dd>
        </div>
      </dl>
      {item.pendingRequestId ? (
        <p>
          待っている判断:{" "}
          <a href={`/dfi?request=${encodeURIComponent(item.pendingRequestId)}`}>
            判断の依頼と記録で見る
          </a>
        </p>
      ) : null}
      {role === "pl" ? <PlanForm item={item} /> : null}
    </li>
  );
}

function Board() {
  const tasks = useQuery({
    queryFn: ({ signal }) => fetchTasks(signal),
    queryKey: ["dfi-tasks"],
    retry: false,
    staleTime: 0,
  });
  if (tasks.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (tasks.isError) {
    // A refusal does not change by asking again.
    const refused = (tasks.error as { status?: number }).status === 403;
    return (
      <p className="tste-error" role="alert">
        {dfiErrorText(tasks.error, "読み込みに失敗しました。")}{" "}
        {refused ? null : (
          <button onClick={() => void tasks.refetch()} type="button">
            再試行
          </button>
        )}
      </p>
    );
  }
  const items = tasks.data ?? [];
  if (!items.length)
    return (
      <p className="tste-card" role="note">
        表示できる作業は、ありません。
      </p>
    );
  return (
    <div className="continuity-board">
      {COLUMNS.map((column) => {
        const here = items.filter((t) => columnOf(t) === column.id);
        return (
          <section
            aria-labelledby={`continuity-${column.id}`}
            className="continuity-column"
            data-testid="continuity-column"
            key={column.id}
          >
            <h2 id={`continuity-${column.id}`}>
              {column.title}
              <span className="tste-muted" data-testid="continuity-count">
                {" "}
                （{here.length} 件）
              </span>
            </h2>
            <p className="tste-muted tste-note">{column.note}</p>
            {here.length ? (
              <ul className="tste-plain-list">
                {here.map((t) => (
                  <TaskCard item={t} key={t.task.taskId} />
                ))}
              </ul>
            ) : (
              <p className="tste-muted">該当する作業は、ありません。</p>
            )}
          </section>
        );
      })}
    </div>
  );
}

export function ContinuityView() {
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchDfiFeatures(signal),
    queryKey: ["dfi-features"],
    staleTime: Infinity,
  });
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">DECISION FLOW · 判断待ちの間の業務</p>
            <h1>判断待ちの間の業務</h1>
            <IdentitySwitch />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>
        {enabled.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}
        {enabled.data && !enabled.data.dfi ? (
          <p className="tste-card" role="note">
            この環境では、判断フローはまだ有効になっていません。
          </p>
        ) : null}
        {enabled.data?.dfi ? (
          <>
            <p className="tste-muted tste-note">
              判断が出るのを待つ間に、どの作業を進められるかを、分けて見せます。作業の開始・割り当て・代わりの担当の決定は、ここからはできません。人についての見込みや点数は、出しません。
            </p>
            <p className="tste-muted tste-note" role="note">
              必要な権限・期限・作業どうしの依存は、PL
              が書いたものだけを出します。書かれていない作業は「{UNCONFIRMED}
              」で、止めたままにします。
              「実行できる」は、計画が揃い、先に終えるべき作業に待っている判断が無く、期限内のときだけです。
            </p>
            <Board />
            <p className="tste-muted tste-note">
              <a href="/dfi">判断の依頼と記録へ戻る</a>
            </p>
          </>
        ) : null}
      </main>
    </div>
  );
}

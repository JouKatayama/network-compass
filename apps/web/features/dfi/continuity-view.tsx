"use client";

import { useQuery } from "@tanstack/react-query";

import {
  dfiErrorText,
  fetchDfiFeatures,
  fetchTasks,
  type Continuation,
  type TaskView,
} from "../../lib/api/dfi";
import { AppRail } from "../shared/app-rail";
import { IdentitySwitch } from "./identity-switch";
import { WORK_KIND_LABEL } from "./labels";

const UNCONFIRMED = "情報未確認";

// One column per way of going on. The order is the order of care: what must wait comes first.
const COLUMNS: {
  id: Continuation;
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
];

function TaskCard({ item }: { item: TaskView }) {
  const { task } = item;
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
          <dd>{UNCONFIRMED}</dd>
        </div>
        <div>
          <dt>期限</dt>
          <dd>{UNCONFIRMED}</dd>
        </div>
        <div>
          <dt>ほかの作業への依存</dt>
          <dd>{UNCONFIRMED}</dd>
        </div>
      </dl>
      {item.pendingRequestId ? (
        <p>
          待っている判断: <a href="/dfi">判断の依頼と記録で見る</a>
        </p>
      ) : null}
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
        const here = items.filter((t) => t.continuation === column.id);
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
              判断が出るのを待つ間に、どの作業を進められるかを、分けて見せます。読み取り専用です。作業の開始・割り当て・代わりの担当の決定は、ここからはできません。人についての見込みや点数は、出しません。
            </p>
            <p className="tste-muted tste-note" role="note">
              必要な権限・期限・作業どうしの依存は、まだ記録がありません（
              {UNCONFIRMED}）。記録の方法は、承認が先です。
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

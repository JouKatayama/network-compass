"use client";

import { useQuery } from "@tanstack/react-query";

import {
  AUDIT_LIMIT,
  CONTEXTS,
  auditErrorText,
  fetchAudit,
  isOn,
  type ContextInfo,
} from "../../lib/api/governance";
import { AppRail } from "../shared/app-rail";

const OUTCOME_LABEL = { allowed: "許可", denied: "拒否" } as const;

function when(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function ContextAudit({ info }: { info: ContextInfo }) {
  const audit = useQuery({
    queryFn: ({ signal }) => fetchAudit(info, signal),
    queryKey: ["governance-audit", info.id],
    retry: false,
    staleTime: 0,
  });
  const headingId = `governance-${info.id}`;
  return (
    <section
      aria-labelledby={headingId}
      className="tste-card"
      data-testid={`governance-${info.id}`}
    >
      <h2 id={headingId}>{info.label}</h2>
      {audit.isLoading ? (
        <p className="tste-muted" role="status">
          読み込み中…
        </p>
      ) : null}
      {audit.data?.state === "off" ? (
        <p className="tste-muted">この環境では有効になっていません。</p>
      ) : null}
      {audit.data?.state === "error" ? (
        <p className="tste-error" role="alert">
          {auditErrorText(audit.data.status, audit.data.code)}
        </p>
      ) : null}
      {audit.isError ? (
        <p className="tste-error" role="alert">
          読み込みに失敗しました。
        </p>
      ) : null}
      {info.personal ? (
        <p className="tste-muted tste-note">
          本人だけの記録を含む機能です。誰の操作かは表示しません（中身はもともと記録されていません）。
        </p>
      ) : null}
      {audit.data?.state === "ok" ? (
        audit.data.rows.length === 0 ? (
          <p className="tste-muted">記録はまだありません。</p>
        ) : (
          <div className="tste-table-wrap">
            <table className="tste-table">
              <caption className="sr-only">
                {info.label}の監査（新しい順、最大 {AUDIT_LIMIT} 件）
              </caption>
              <thead>
                <tr>
                  <th scope="col">日時</th>
                  <th scope="col">ロール</th>
                  {info.personal ? null : <th scope="col">操作者</th>}
                  <th scope="col">操作</th>
                  <th scope="col">結果</th>
                  <th scope="col">詳細コード</th>
                </tr>
              </thead>
              <tbody>
                {audit.data.rows.map((r, i) => (
                  <tr key={`${r.occurredAt}-${i}`}>
                    <td>{when(r.occurredAt)}</td>
                    <td>{r.role}</td>
                    {info.personal ? null : <td>{r.actor ?? "—"}</td>}
                    <td>
                      <code>{r.action}</code>
                    </td>
                    <td>{OUTCOME_LABEL[r.outcome]}</td>
                    <td>{r.detail ? <code>{r.detail}</code> : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : null}
    </section>
  );
}

function FeatureStates() {
  const states = useQuery({
    queryFn: async ({ signal }) =>
      Promise.all(
        CONTEXTS.map(async (c) => ({
          id: c.id,
          label: c.label,
          on: await isOn(c, signal),
        })),
      ),
    queryKey: ["governance-features"],
    staleTime: 0,
  });
  return (
    <section aria-labelledby="governance-features" className="tste-card">
      <h2 id="governance-features">機能の状態（読むだけ）</h2>
      <ul className="tste-plain-list governance-features">
        {(states.data ?? []).map((s) => (
          <li data-testid={`governance-feature-${s.id}`} key={s.id}>
            <strong>{s.label}</strong>{" "}
            <span className="tste-muted">{s.on ? "有効" : "無効（既定）"}</span>
          </li>
        ))}
      </ul>
      <p className="tste-muted tste-note">
        切り替えは、運用の設定（環境変数）で行います。この画面からは変えられません。
      </p>
    </section>
  );
}

export function GovernanceView() {
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">GOVERNANCE · 管理者が読むだけ</p>
            <h1>監査と機能の状態</h1>
            <p className="tste-muted tste-lede">
              各機能で、誰がどの種類の操作をし、許可されたか拒否されたかの記録です。書かれた内容・判断の理由・記録の本文は、どこにも残していません。読めるのは管理者のロールだけで、ここから変更はできません。
            </p>
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>
        <FeatureStates />
        {CONTEXTS.map((c) => (
          <ContextAudit info={c} key={c.id} />
        ))}
      </main>
    </div>
  );
}

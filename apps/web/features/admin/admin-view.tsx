"use client";

// UI-36 Administration: the settings of this deployment, read only. There is no switch, no save
// button and no way to grant a role here; changes go through the approved route (environment
// variables and a reviewed change to the code), which keeps its own history.

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import {
  FEATURES,
  NOT_CONNECTED,
  ROLES,
  fetchFeatureStates,
} from "../../lib/api/admin";
import { AppRail } from "../shared/app-rail";
import { PURPOSE_HINT, PURPOSE_LABEL } from "../tste/labels";
import { PURPOSE_ORDER } from "../tste/scenario-status-strip";

const ENVIRONMENT: readonly { key: string; value: string }[] = [
  {
    key: "データ",
    value:
      "合成データだけ。実在の人のデータは、人事・プライバシー・法務・セキュリティの承認まで使わない",
  },
  {
    key: "配置・人事への書き込み",
    value: "なし。案は提案で、決めるのは権限を持つ人（Shadow Mode）",
  },
  {
    key: "本人確認",
    value:
      "本番では会社の本人確認が必須。設定されていなければ、読み書きを止める",
  },
  {
    key: "言語・表示",
    value: "各人が自分の設定で選ぶ。管理者は変えない",
  },
];

function Environment() {
  return (
    <section aria-labelledby="admin-env" className="tste-card">
      <h2 id="admin-env">この環境</h2>
      <dl className="admin-kv" data-testid="admin-environment">
        {ENVIRONMENT.map((row) => (
          <div key={row.key}>
            <dt>{row.key}</dt>
            <dd>{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function useFeatureStates() {
  return useQuery({
    queryFn: ({ signal }) => fetchFeatureStates(signal),
    queryKey: ["admin-features"],
    staleTime: 0,
  });
}

function Features() {
  const states = useFeatureStates();
  return (
    <section aria-labelledby="admin-features" className="tste-card">
      <h2 id="admin-features">機能の状態</h2>
      {states.isLoading ? (
        <p className="tste-muted" role="status">
          読み込み中…
        </p>
      ) : null}
      {states.data ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">機能ごとの有効・無効</caption>
            <thead>
              <tr>
                <th scope="col">機能</th>
                <th scope="col">状態</th>
                <th scope="col">切り替える設定</th>
              </tr>
            </thead>
            <tbody>
              {FEATURES.map((f) => (
                <tr data-testid={`admin-feature-${f.id}`} key={f.id}>
                  <td>{f.label}</td>
                  <td>{states.data[f.id] ? "有効" : "無効（既定）"}</td>
                  <td>
                    <code className="admin-env">{f.env}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <p className="tste-muted tste-note">
        切り替えは運用の設定（環境変数。API と Web
        の両方に同じ名前で設定）で行います。この画面からは変えられません。読めなかった機能は「無効」と出します。
      </p>
    </section>
  );
}

function Scenarios() {
  const states = useFeatureStates();
  const extended = states.data?.tsteExtended === true;
  return (
    <section aria-labelledby="admin-vocab" className="tste-card">
      <h2 id="admin-vocab">チーム設計の目的（S1〜S6）</h2>
      <ol className="tste-plain-list admin-vocab">
        {PURPOSE_ORDER.map((purpose, i) => {
          const always = i < 3;
          return (
            <li data-testid={`admin-purpose-${purpose}`} key={purpose}>
              <strong>
                S{i + 1} {PURPOSE_LABEL[purpose]}
              </strong>{" "}
              <span className="tste-muted">
                {always
                  ? "いつも有効"
                  : extended
                    ? "有効（S4〜S6 の設定）"
                    : "無効（既定。S4〜S6 の設定）"}
              </span>
              <br />
              <span>{PURPOSE_HINT[purpose]}</span>
            </li>
          );
        })}
      </ol>
      <p className="tste-muted tste-note">
        どの目的も、人を順位づけたり、配置を決めたりしません。目的の名前と中身は、チーム設計の画面と同じものを表示しています。
      </p>
    </section>
  );
}

function Roles() {
  return (
    <section aria-labelledby="admin-roles" className="tste-card">
      <h2 id="admin-roles">ロールとできること</h2>
      {ROLES.map((ctx) => (
        <div
          className="admin-roles"
          data-testid={`admin-roles-${ctx.id}`}
          key={ctx.id}
        >
          <h3>{ctx.label}</h3>
          <ul className="tste-plain-list">
            {ctx.roles.map((r) => (
              <li key={r.role}>
                <strong>{r.label}</strong>{" "}
                <code className="tste-muted">{r.role}</code>
                <br />
                <span>{r.may}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <p className="tste-muted tste-note">
        人数は出しません。ロールの付与と変更は承認済みの管理の経路で行い、この画面ではできません。サーバーがロールごとに許可を確かめ、すべて監査に残します。
      </p>
    </section>
  );
}

function Connections() {
  return (
    <section aria-labelledby="admin-connections" className="tste-card">
      <h2 id="admin-connections">外部の仕組みとの接続</h2>
      <ul className="tste-plain-list" data-testid="admin-connections">
        {NOT_CONNECTED.map((name) => (
          <li key={name}>
            <strong>未接続</strong> <span>{name}</span>
          </li>
        ))}
      </ul>
      <p className="tste-muted tste-note">
        どれも承認されていないため、つないでいません。接続の設定もここにはありません。
      </p>
    </section>
  );
}

function ChangeRequests() {
  return (
    <section aria-labelledby="admin-changes" className="tste-card">
      <h2 id="admin-changes">変更の申請</h2>
      <p data-testid="admin-changes">
        この画面には、申請の仕組みはありません。設定や語彙の変更は、コードと運用の設定の変更レビューで行い、その記録はリポジトリに残ります。
      </p>
      <p>
        各機能で誰がどの種類の操作をしたかは、
        <Link href="/governance">監査と機能の状態</Link>で読めます。
      </p>
    </section>
  );
}

export function AdminView() {
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">ADMINISTRATION · 読むだけ</p>
            <h1>環境と設定</h1>
            <p className="tste-muted tste-lede">
              この環境が何を使い、何を有効にし、どのロールに何を許しているかの一覧です。ここから変更はできません。
            </p>
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>
        <Environment />
        <Features />
        <Scenarios />
        <Roles />
        <Connections />
        <ChangeRequests />
      </main>
    </div>
  );
}

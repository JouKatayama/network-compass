"use client";

import { useQuery } from "@tanstack/react-query";

import {
  dfiErrorText,
  fetchDelegations,
  fetchDfiFeatures,
  fetchPolicy,
  type CopySource,
  type DelegationStanding,
  type RuleStanding,
} from "../../lib/api/dfi";
import { AppRail } from "../shared/app-rail";
import { IdentitySwitch, useDfiRole } from "./identity-switch";
import {
  LEVEL_LABEL,
  OWNER_LABEL,
  RISK_LABEL,
  decisionTypeLabel,
  formatDateTime,
} from "./labels";

const UNCONFIRMED = "情報未確認";

const RULE_STANDING: Record<RuleStanding, string> = {
  ended: "終了",
  in_force: "有効",
  not_yet: "開始前",
};

const DELEGATION_STANDING: Record<DelegationStanding, string> = {
  active: "いま有効",
  ended: "期間が終了",
  not_started: "開始前",
  revoked: "取り消し済み",
};

const owner = (role: string | null) =>
  role
    ? (OWNER_LABEL[role] ?? role)
    : "正式な承認の導線（この画面には記録しません）";

// The rules and the ledger are a copy: the record they come from is elsewhere and is not edited here.
function SourceLine({ id, source }: { id: string; source: CopySource }) {
  return (
    <p className="tste-muted tste-note" data-testid={id}>
      出どころ: {source.sourceLabel}（正本の版 {source.sourceVersion}
      ・正本の更新 {source.sourceUpdatedOn}・写した日 {source.copiedOn}）。
      ここにあるのは 読み取り専用の写しで、正本ではありません。
    </p>
  );
}

function PolicySection() {
  const policy = useQuery({
    queryFn: ({ signal }) => fetchPolicy(signal),
    queryKey: ["dfi-policy"],
    staleTime: 0,
  });
  if (policy.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (policy.isError) {
    // A refusal does not change by asking again.
    const refused = (policy.error as { status?: number }).status === 403;
    return (
      <p className="tste-error" role="alert">
        {dfiErrorText(policy.error, "規則を読み込めませんでした。")}{" "}
        {refused ? null : (
          <button onClick={() => void policy.refetch()} type="button">
            再試行
          </button>
        )}
      </p>
    );
  }
  const data = policy.data;
  if (!data) return null;
  return (
    <>
      <section aria-labelledby="dfi-rules" className="tste-card">
        <h2 id="dfi-rules">
          判断の規則{" "}
          <span className="tste-muted" data-testid="dfi-policy-version">
            （版 {data.policyVersion}・{data.asOf} 時点）
          </span>
        </h2>
        <SourceLine id="dfi-policy-source" source={data.source} />
        <p className="tste-muted tste-note">{data.note}</p>
        {data.needsReview.length ? (
          <p className="tste-error" data-testid="dfi-needs-review" role="note">
            要確認（有効な規則どうしが食い違っている判断の種類）:{" "}
            {data.needsReview.map(decisionTypeLabel).join("、")}
          </p>
        ) : (
          <p className="tste-muted tste-note" data-testid="dfi-needs-review">
            有効な規則どうしの食い違いは、見つかっていません。
          </p>
        )}
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">判断の規則（段階の順）</caption>
            <thead>
              <tr>
                <th scope="col">判断の種類</th>
                <th scope="col">段階</th>
                <th scope="col">判断する立場</th>
                <th scope="col">エスカレーション先</th>
                <th scope="col">確認する条件</th>
                <th scope="col">期間</th>
                <th scope="col">状態</th>
                <th scope="col">委任</th>
              </tr>
            </thead>
            <tbody>
              {data.rules.map((r) => (
                <tr data-testid="dfi-rule" key={r.ruleId}>
                  <th scope="row">{decisionTypeLabel(r.decisionType)}</th>
                  <td>{LEVEL_LABEL[r.level]}</td>
                  <td>{owner(r.ownerRole)}</td>
                  <td>
                    {r.escalationOwnerRole
                      ? owner(r.escalationOwnerRole)
                      : UNCONFIRMED}
                  </td>
                  <td>
                    {r.confirmConditions.length
                      ? r.confirmConditions.join("、")
                      : "なし"}
                  </td>
                  <td>
                    {r.validFrom} から {r.validUntil ?? "期限なし"}
                  </td>
                  <td>{RULE_STANDING[r.standing]}</td>
                  <td>{r.delegable ? "できる（L3 まで）" : "できない"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="dfi-formal" className="tste-card">
        <h2 id="dfi-formal">L4 正式な承認の導線</h2>
        <p data-testid="dfi-formal-route">
          次の印が 1 つでもあれば、規則にかかわらず L4 です。L4 は、
          <strong>委任できません</strong>。このツールは、承認の記録をしません。
        </p>
        <ul aria-label="L4 になる印" className="tste-plain-list">
          {data.formalRoute.triggers.map((t) => (
            <li key={t}>{RISK_LABEL[t]}</li>
          ))}
        </ul>
        <p className="tste-muted tste-note">
          規則の識別子: {data.formalRoute.ruleId}
        </p>
      </section>

      <section aria-labelledby="dfi-change" className="tste-card">
        <h2 id="dfi-change">規則の変更</h2>
        <p className="tste-muted tste-note">
          規則を足したり変えたりするには、別の権限と審査が要ります。この画面からは、できません。
        </p>
        <button
          aria-describedby="dfi-change-why"
          disabled
          title="この画面からは、規則を変えられません"
          type="button"
        >
          規則の変更を提案する
        </button>
        <p className="tste-muted tste-note" id="dfi-change-why">
          提案の受け付けは、まだありません（別の承認が先です）。
        </p>
      </section>
    </>
  );
}

function DelegationSection() {
  const role = useDfiRole();
  const list = useQuery({
    queryFn: ({ signal }) => fetchDelegations(signal),
    queryKey: ["dfi-delegations", role],
    retry: false,
    staleTime: 0,
  });
  if (list.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (list.isError) {
    const error = list.error as { status?: number };
    return (
      <section aria-labelledby="dfi-delegations" className="tste-card">
        <h2 id="dfi-delegations">委任の台帳</h2>
        {error.status === 403 ? (
          <p
            className="tste-muted"
            data-testid="dfi-delegations-closed"
            role="note"
          >
            この立場では、委任の台帳は見られません。審査する立場（PL・同僚レビュー担当・スポンサー）だけが見られます。
          </p>
        ) : (
          <p className="tste-error" role="alert">
            {dfiErrorText(list.error, "委任の台帳を読み込めませんでした。")}{" "}
            <button onClick={() => void list.refetch()} type="button">
              再試行
            </button>
          </p>
        )}
      </section>
    );
  }
  const data = list.data;
  if (!data) return null;
  return (
    <section aria-labelledby="dfi-delegations" className="tste-card">
      <h2 id="dfi-delegations">委任の台帳</h2>
      <SourceLine id="dfi-delegation-source" source={data.source} />
      <p className="tste-muted tste-note">{data.note}</p>
      {data.delegations.length ? (
        <div className="tste-table-wrap">
          <table className="tste-table">
            <caption className="sr-only">委任の台帳</caption>
            <thead>
              <tr>
                <th scope="col">委任する立場</th>
                <th scope="col">代わりに審査する人</th>
                <th scope="col">案件</th>
                <th scope="col">上限</th>
                <th scope="col">期間</th>
                <th scope="col">根拠</th>
                <th scope="col">状態</th>
              </tr>
            </thead>
            <tbody>
              {data.delegations.map((d) => (
                <tr data-testid="dfi-delegation" key={d.delegationId}>
                  <th scope="row">{owner(d.delegatorRole)}</th>
                  <td>{d.delegateRef}</td>
                  <td>{d.projectRef}</td>
                  <td>{LEVEL_LABEL[d.maxLevel]}</td>
                  <td>
                    {formatDateTime(d.validFrom)} から{" "}
                    {formatDateTime(d.validUntil)}
                  </td>
                  <td>{d.basis}</td>
                  <td>{DELEGATION_STANDING[d.standing]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="tste-muted">記録された委任は、ありません。</p>
      )}
    </section>
  );
}

export function PoliciesView() {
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
            <p className="page-kicker">DECISION FLOW · 判断の規則と委任</p>
            <h1>判断の規則と委任</h1>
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
              どの判断を、誰が、どの段階で行うか。読み取り専用です。規則や委任は、この画面から変えられません。AI
              は承認も委任もしません。
            </p>
            <PolicySection />
            <DelegationSection />
            <p className="tste-muted tste-note">
              <a href="/dfi">判断の依頼と記録へ戻る</a>
            </p>
          </>
        ) : null}
      </main>
    </div>
  );
}

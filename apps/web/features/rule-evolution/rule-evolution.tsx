"use client";

import { useState } from "react";

import { AppRail } from "../shared/app-rail";
import {
  EMPTY_DETAILS,
  SAMPLES,
  STAGES,
  TEXT_MAX,
  TRIAL_SCOPES,
  changes,
  composeDraft,
  missing,
  type Details,
  type Proposal,
  type TrialScope,
} from "./rule-model";

// UI-28: a proposed change to a synthetic team rule, beside the rule in force, drafted to copy.
// Client only: no server call, no storage, no AI, no approval, and the rule itself never changes.

type CopyState = "idle" | "copied" | "failed";

const TEXT_FIELDS: readonly {
  id: "reason" | "expected" | "measure" | "stopWhen";
  label: string;
  hint?: string;
}[] = [
  { id: "reason", label: "変えたい理由（必須）" },
  {
    hint: "例: 確認の待ちが短くなる見込み。数字は書かず、方向だけ",
    id: "expected",
    label: "見込み（任意）",
  },
  { id: "measure", label: "試行で確かめること（任意）" },
  { id: "stopWhen", label: "止める条件（任意）" },
];

export function RuleEvolution() {
  const [sampleId, setSampleId] = useState(SAMPLES[0]!.id);
  const sample = SAMPLES.find((s) => s.id === sampleId) ?? SAMPLES[0]!;
  const [proposal, setProposal] = useState<Proposal>({});
  const [details, setDetails] = useState<Details>(EMPTY_DETAILS);
  const [checked, setChecked] = useState(false);
  const [copy, setCopy] = useState<CopyState>("idle");

  const diff = changes(sample, proposal);
  const lacking = missing(sample, proposal, details);
  const ready = lacking.length === 0;
  const draft = ready ? composeDraft(sample, proposal, details) : "";

  const touched = () => {
    setChecked(false);
    setCopy("idle");
  };
  const choose = (id: string) => {
    setSampleId(id);
    setProposal({});
    setDetails(EMPTY_DETAILS);
    touched();
  };
  const propose = (itemId: string, value: string) => {
    setProposal((p) => ({ ...p, [itemId]: value.slice(0, TEXT_MAX) }));
    touched();
  };
  const set = <K extends keyof Details>(key: K, value: Details[K]) => {
    setDetails((d) => ({
      ...d,
      [key]: typeof value === "string" ? value.slice(0, TEXT_MAX) : value,
    }));
    touched();
  };
  const copyDraft = async () => {
    try {
      await navigator.clipboard.writeText(draft);
      setCopy("copied");
    } catch {
      setCopy("failed");
    }
  };

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM IMPROVEMENT · ルール</p>
            <h1>ルールの見直しの下書き</h1>
            <p className="tste-muted tste-note" data-testid="rule-scope">
              今のルールの横に、変えたい案を書きます。限られた範囲で試す計画を添えて、提案の下書きにします。ルールはここでは変わりません。書いた内容は保存せず、サーバーにも送りません。
            </p>
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--pending">合成のサンプル</span>
            <span className="tste-tag">
              テンプレート（AI は使っていません）
            </span>
          </div>
        </header>

        <fieldset className="tste-fieldset comm-templates">
          <legend>見直すルール</legend>
          {SAMPLES.map((s) => (
            <label className="comm-template" key={s.id}>
              <input
                checked={s.id === sampleId}
                name="rule-sample"
                onChange={() => choose(s.id)}
                type="radio"
              />
              {s.title}
            </label>
          ))}
        </fieldset>

        <section aria-labelledby="rule-compare" className="tste-card">
          <h2 id="rule-compare">今のルールと案</h2>
          <div className="tste-table-wrap">
            <table className="tste-table work-table">
              <caption className="sr-only">項目ごとの、今のルールと案</caption>
              <thead>
                <tr>
                  <th scope="col">項目</th>
                  <th scope="col">今（施行中）</th>
                  <th scope="col">案（変えないなら空のまま）</th>
                </tr>
              </thead>
              <tbody>
                {sample.items.map((item) => (
                  <tr data-testid={`rule-item-${item.id}`} key={item.id}>
                    <td data-label="項目">{item.label}</td>
                    <td data-label="今">{item.current}</td>
                    <td data-label="案">
                      <textarea
                        aria-label={`${item.label}の案`}
                        className="rule-input"
                        maxLength={TEXT_MAX}
                        onChange={(e) => propose(item.id, e.target.value)}
                        rows={2}
                        value={proposal[item.id] ?? ""}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>変わる項目</h3>
          {diff.length ? (
            <ul className="tste-plain-list" data-testid="rule-diff">
              {diff.map((c) => (
                <li key={c.item.id}>
                  <strong>{c.item.label}</strong>: 今「{c.item.current}」→ 案「
                  {c.proposed}」
                </li>
              ))}
            </ul>
          ) : (
            <p className="tste-muted" data-testid="rule-diff">
              まだありません（今と同じ文は、変更に数えません）。
            </p>
          )}
        </section>

        <div className="comm-grid work-grid">
          <section aria-labelledby="rule-details" className="tste-card">
            <h2 id="rule-details">理由と試し方</h2>
            {TEXT_FIELDS.map((f) => (
              <label className="comm-field" key={f.id}>
                <span>
                  {f.label}
                  <small className="tste-muted">
                    {" "}
                    {details[f.id].length}/{TEXT_MAX}
                  </small>
                </span>
                <textarea
                  aria-label={f.label}
                  maxLength={TEXT_MAX}
                  onChange={(e) => set(f.id, e.target.value)}
                  placeholder={f.hint}
                  rows={2}
                  value={details[f.id]}
                />
              </label>
            ))}
            <fieldset className="tste-fieldset comm-templates rule-scopes">
              <legend>試す範囲（必須。全体には広げない）</legend>
              {TRIAL_SCOPES.map((s) => (
                <label className="comm-template" key={s.id}>
                  <input
                    checked={details.scope === s.id}
                    name="rule-trial-scope"
                    onChange={() => set("scope", s.id as TrialScope)}
                    type="radio"
                  />
                  {s.label}
                </label>
              ))}
            </fieldset>
            <div className="work-dates">
              <label className="comm-field">
                <span>試す期間の始まり</span>
                <input
                  aria-label="試す期間の始まり"
                  onChange={(e) => set("from", e.target.value)}
                  type="date"
                  value={details.from}
                />
              </label>
              <label className="comm-field">
                <span>試す期間の終わり</span>
                <input
                  aria-label="試す期間の終わり"
                  onChange={(e) => set("to", e.target.value)}
                  type="date"
                  value={details.to}
                />
              </label>
            </div>
            <h3>進め方</h3>
            <ol className="rule-stages" data-testid="rule-stages">
              {STAGES.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ol>
            <p className="tste-muted tste-note">
              この画面で行うのは最初の段だけです。効果は試行の後に、母数と期間をつけて確かめます。
            </p>
          </section>

          <section aria-labelledby="rule-draft" className="tste-card">
            <h2 id="rule-draft">提案の下書き（コピー用）</h2>
            {ready ? (
              <pre className="comm-draft" data-testid="rule-draft-text">
                {draft}
              </pre>
            ) : (
              <p className="tste-muted" data-testid="rule-missing">
                まだ足りないもの: {lacking.join("・")}
              </p>
            )}
            <label className="comm-confirm">
              <input
                checked={checked}
                disabled={!ready}
                onChange={(e) => setChecked(e.target.checked)}
                type="checkbox"
              />
              内容を自分で確かめました
            </label>
            <div className="tste-actions-row">
              <button
                disabled={!ready || !checked}
                onClick={() => void copyDraft()}
                type="button"
              >
                下書きをコピー
              </button>
            </div>
            {copy === "copied" ? (
              <p role="status">
                コピーしました。提案は、正式な手続きで出してください。
              </p>
            ) : null}
            {copy === "failed" ? (
              <p className="tste-error" role="alert">
                コピーできませんでした。下書きを選んで、手でコピーしてください。
              </p>
            ) : null}
          </section>
        </div>
      </main>
    </div>
  );
}

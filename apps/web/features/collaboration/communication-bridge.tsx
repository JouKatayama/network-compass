"use client";

import { useState } from "react";

import { AppRail } from "../shared/app-rail";
import {
  AUDIENCES,
  AUDIENCE_LABEL,
  EMPTY_FIELDS,
  FIELD_LABEL,
  FIELD_MAX,
  TEMPLATES,
  composeDraft,
  hasContent,
  type Audience,
  type FieldId,
  type Fields,
  type TemplateId,
} from "./compose";

// UI-24: separate fields turned into a draft by a fixed template, to copy and send yourself.
// Nothing is sent, saved or analysed: no server call, no browser storage, no AI.

const MULTILINE: ReadonlySet<FieldId> = new Set([
  "facts",
  "questions",
  "alternatives",
  "unknowns",
]);

type CopyState = "idle" | "copied" | "failed";

export function CommunicationBridge() {
  const [templateId, setTemplateId] = useState<TemplateId>("share");
  const [audience, setAudience] = useState<Audience>("member");
  const [fields, setFields] = useState<Fields>(EMPTY_FIELDS);
  const [checked, setChecked] = useState(false);
  const [copy, setCopy] = useState<CopyState>("idle");

  const template = TEMPLATES.find((t) => t.id === templateId) ?? TEMPLATES[0]!;
  const ready = hasContent(template, fields);
  const draft = ready ? composeDraft(template, audience, fields) : "";

  const change = (id: FieldId, value: string) => {
    setFields((current) => ({ ...current, [id]: value.slice(0, FIELD_MAX) }));
    setChecked(false);
    setCopy("idle");
  };
  const clear = () => {
    setFields(EMPTY_FIELDS);
    setChecked(false);
    setCopy("idle");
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
            <p className="page-kicker">COLLABORATION · 伝え方</p>
            <h1>伝え方の下書き</h1>
            <p className="tste-muted tste-note" data-testid="comm-scope">
              目的・事実・期限などを分けて書くと、決まった型で下書きにします。送信はしません。書いた内容は保存せず、サーバーにも送りません（このタブを閉じると消えます）。
            </p>
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag">
              テンプレートによる下書き（AI は使っていません）
            </span>
          </div>
        </header>

        <fieldset className="tste-fieldset comm-templates">
          <legend>型を選ぶ</legend>
          {TEMPLATES.map((t) => (
            <label className="comm-template" key={t.id}>
              <input
                checked={t.id === templateId}
                name="comm-template"
                onChange={() => {
                  setTemplateId(t.id);
                  setChecked(false);
                  setCopy("idle");
                }}
                type="radio"
              />
              {t.label}
            </label>
          ))}
        </fieldset>

        <div className="comm-grid">
          <section aria-labelledby="comm-input" className="tste-card">
            <h3 id="comm-input">書くこと</h3>
            <label className="tste-field tste-field--inline">
              <span>宛先の種類</span>
              <select
                aria-label="宛先の種類"
                onChange={(e) => {
                  setAudience(e.target.value as Audience);
                  setChecked(false);
                  setCopy("idle");
                }}
                value={audience}
              >
                {AUDIENCES.map((a) => (
                  <option key={a} value={a}>
                    {AUDIENCE_LABEL[a]}
                  </option>
                ))}
              </select>
            </label>
            <p className="tste-muted tste-note" data-testid="comm-sensitive">
              健康・家族・人事評価など、機微な内容は書かないでください。ハラスメントなどの相談は、会社の公式窓口へ。この画面は内容を判定しません。
            </p>
            {template.fields.map((id) => (
              <label className="comm-field" key={id}>
                <span>
                  {FIELD_LABEL[id]}
                  <small className="tste-muted">
                    {" "}
                    {fields[id].length}/{FIELD_MAX}
                  </small>
                </span>
                {id === "deadline" ? (
                  <input
                    aria-label={FIELD_LABEL[id]}
                    onChange={(e) => change(id, e.target.value)}
                    type="date"
                    value={fields[id]}
                  />
                ) : (
                  <textarea
                    aria-label={FIELD_LABEL[id]}
                    maxLength={FIELD_MAX}
                    onChange={(e) => change(id, e.target.value)}
                    rows={MULTILINE.has(id) ? 3 : 2}
                    value={fields[id]}
                  />
                )}
              </label>
            ))}
            <div className="tste-actions-row">
              <button onClick={clear} type="button">
                消す
              </button>
            </div>
          </section>

          <section aria-labelledby="comm-draft" className="tste-card">
            <h3 id="comm-draft">下書き（コピー用）</h3>
            {ready ? (
              <pre className="comm-draft" data-testid="comm-draft">
                {draft}
              </pre>
            ) : (
              <p className="tste-muted" data-testid="comm-empty">
                左の欄を 1 つ以上書くと、ここに下書きが出ます。
              </p>
            )}
            <label className="comm-confirm">
              <input
                checked={checked}
                disabled={!ready}
                onChange={(e) => setChecked(e.target.checked)}
                type="checkbox"
              />
              宛先と内容を自分で確かめました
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
                コピーしました。送るのは、ご自身のメールやチャットからです。
              </p>
            ) : null}
            {copy === "failed" ? (
              <p className="tste-error" role="alert">
                コピーできませんでした。下書きを選んで、手でコピーしてください。
              </p>
            ) : null}
          </section>

          <section aria-labelledby="comm-points" className="tste-card">
            <h3 id="comm-points">この型のポイント</h3>
            <ul className="tste-plain-list">
              {template.points.map((p) => (
                <li key={p}>✓ {p}</li>
              ))}
            </ul>
          </section>
        </div>
      </main>
    </div>
  );
}

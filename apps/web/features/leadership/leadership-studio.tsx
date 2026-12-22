"use client";

import { useState } from "react";

import { AppRail } from "../shared/app-rail";
import {
  FIELD_MAX,
  TEMPLATES,
  composeNote,
  hasContent,
  type TemplateId,
  type Values,
} from "./leadership-model";

// UI-19: a lead's own preparation, written into fixed templates and copied. Client only: no server
// call, no storage, no AI, and nothing about any member is read or kept.

type CopyState = "idle" | "copied" | "failed";

export function LeadershipStudio() {
  const [templateId, setTemplateId] = useState<TemplateId>("one_on_one");
  const [values, setValues] = useState<Values>({});
  const [checked, setChecked] = useState(false);
  const [copy, setCopy] = useState<CopyState>("idle");

  const template = TEMPLATES.find((t) => t.id === templateId) ?? TEMPLATES[0]!;
  const ready = hasContent(template, values);
  const note = ready ? composeNote(template, values) : "";

  const touched = () => {
    setChecked(false);
    setCopy("idle");
  };
  const change = (id: string, value: string) => {
    setValues((v) => ({ ...v, [id]: value.slice(0, FIELD_MAX) }));
    touched();
  };
  const choose = (id: TemplateId) => {
    setTemplateId(id);
    setValues({});
    touched();
  };
  const copyNote = async () => {
    try {
      await navigator.clipboard.writeText(note);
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
            <p className="page-kicker">COLLABORATION · リーダーの準備</p>
            <h1>リーダーの準備</h1>
            <p className="tste-muted tste-note" data-testid="lead-scope">
              1on1
              や仕事の任せ方を、決まった型で準備します。チームやメンバーの点数・気持ちの推定は出しません。メンバーの記録やつながりは読みません。書いた内容は保存せず、サーバーにも送りません。
            </p>
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag">
              テンプレート（AI は使っていません）
            </span>
          </div>
        </header>

        <fieldset className="tste-fieldset comm-templates">
          <legend>型を選ぶ</legend>
          {TEMPLATES.map((t) => (
            <label className="comm-template" key={t.id}>
              <input
                checked={t.id === templateId}
                name="lead-template"
                onChange={() => choose(t.id)}
                type="radio"
              />
              {t.label}
            </label>
          ))}
        </fieldset>

        <div className="comm-grid">
          <section aria-labelledby="lead-input" className="tste-card">
            <h3 id="lead-input">書くこと</h3>
            <p className="tste-muted tste-note" data-testid="lead-sensitive">
              相手の健康・家族・私的な事情、人事評価は書かないでください。健康やハラスメントの相談は、会社の公式窓口へ。
            </p>
            {template.fields.map((f) => (
              <label className="comm-field" key={f.id}>
                <span>
                  {f.label}
                  {f.kind === "date" ? null : (
                    <small className="tste-muted">
                      {" "}
                      {(values[f.id] ?? "").length}/{FIELD_MAX}
                    </small>
                  )}
                </span>
                {f.kind === "date" ? (
                  <input
                    aria-label={f.label}
                    onChange={(e) => change(f.id, e.target.value)}
                    type="date"
                    value={values[f.id] ?? ""}
                  />
                ) : (
                  <textarea
                    aria-label={f.label}
                    maxLength={FIELD_MAX}
                    onChange={(e) => change(f.id, e.target.value)}
                    rows={f.kind === "lines" ? 3 : 1}
                    value={values[f.id] ?? ""}
                  />
                )}
              </label>
            ))}
            <div className="tste-actions-row">
              <button
                onClick={() => {
                  setValues({});
                  touched();
                }}
                type="button"
              >
                消す
              </button>
            </div>
          </section>

          <section aria-labelledby="lead-note" className="tste-card">
            <h3 id="lead-note">下書き（コピー用）</h3>
            {ready ? (
              <pre className="comm-draft" data-testid="lead-draft">
                {note}
              </pre>
            ) : (
              <p className="tste-muted" data-testid="lead-empty">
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
              相手の私的な事情や評価を書いていないことを確かめました
            </label>
            <div className="tste-actions-row">
              <button
                disabled={!ready || !checked}
                onClick={() => void copyNote()}
                type="button"
              >
                下書きをコピー
              </button>
            </div>
            {copy === "copied" ? (
              <p role="status">
                コピーしました。残す場所は、ご自身で選んでください。
              </p>
            ) : null}
            {copy === "failed" ? (
              <p className="tste-error" role="alert">
                コピーできませんでした。下書きを選んで、手でコピーしてください。
              </p>
            ) : null}
          </section>

          <section aria-labelledby="lead-points" className="tste-card">
            <h3 id="lead-points">この型のポイント</h3>
            <ul className="tste-plain-list" data-testid="lead-points">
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

"use client";

import { useState } from "react";

import { AppRail } from "../shared/app-rail";
import {
  CHECK_STATES,
  EMPTY_NOTES,
  INITIAL_STATES,
  NOTE_MAX,
  SAMPLES,
  STATE_LABEL,
  VIEWPOINTS,
  canDraft,
  composeRequest,
  tally,
  type CheckState,
  type Notes,
  type States,
  type ViewpointId,
} from "./review-model";

// UI-18: read an AI-made draft (a fixed synthetic sample), mark each viewpoint yourself, explain it
// in your own words and copy a review request to send to a person. No score, no approval, no AI
// call, no server call and no browser storage: closing the tab forgets everything.

type CopyState = "idle" | "copied" | "failed";

export function AiOutputReview() {
  const [sampleId, setSampleId] = useState(SAMPLES[0]!.id);
  const [states, setStates] = useState<States>(INITIAL_STATES);
  const [notes, setNotes] = useState<Notes>(EMPTY_NOTES);
  const [explanation, setExplanation] = useState("");
  const [ask, setAsk] = useState("");
  const [checked, setChecked] = useState(false);
  const [copy, setCopy] = useState<CopyState>("idle");

  const sample = SAMPLES.find((s) => s.id === sampleId) ?? SAMPLES[0]!;
  const counts = tally(states);
  const ready = canDraft({ explanation });
  const draft = ready
    ? composeRequest({ ask, explanation, notes, sample, states })
    : "";

  const touched = () => {
    setChecked(false);
    setCopy("idle");
  };
  const reset = () => {
    setStates(INITIAL_STATES);
    setNotes(EMPTY_NOTES);
    setExplanation("");
    setAsk("");
    touched();
  };
  const mark = (id: ViewpointId, state: CheckState) => {
    setStates((s) => ({ ...s, [id]: state }));
    touched();
  };
  const note = (id: ViewpointId, value: string) => {
    setNotes((n) => ({ ...n, [id]: value.slice(0, NOTE_MAX) }));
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
            <p className="page-kicker">GROWTH · 見直し</p>
            <h1>AI の出力の見直し</h1>
            <p className="tste-muted tste-note" data-testid="review-scope">
              AI
              が作った下書きを、観点ごとに自分で確かめ、自分の言葉で説明してから、人にレビューを頼むための画面です。正しいかどうかは、この画面もAIも判定しません。書いた内容は保存せず、サーバーにも送りません（このタブを閉じると消えます）。
            </p>
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--pending">合成のサンプル</span>
          </div>
        </header>

        <fieldset className="tste-fieldset comm-templates">
          <legend>見直す下書き</legend>
          {SAMPLES.map((s) => (
            <label className="comm-template" key={s.id}>
              <input
                checked={s.id === sampleId}
                name="review-sample"
                onChange={() => {
                  setSampleId(s.id);
                  reset();
                }}
                type="radio"
              />
              {s.title}
            </label>
          ))}
        </fieldset>

        <div className="comm-grid review-grid">
          <section aria-labelledby="review-target" className="tste-card">
            <h3 id="review-target">{sample.title}</h3>
            <p className="tste-muted">AI が作った下書き（合成のサンプル）</p>
            <div className="review-body" data-testid="review-body">
              {sample.body.map((p) => (
                <p key={p}>{p}</p>
              ))}
            </div>
            <h4>付いていた参照</h4>
            {sample.references.length ? (
              <ul className="tste-plain-list" data-testid="review-refs">
                {sample.references.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            ) : (
              <p className="tste-muted" data-testid="review-refs">
                参照は付いていません。
              </p>
            )}
            <p className="tste-muted tste-note">
              ファイルの取り込みと持ち出しはできません。実際の資料や、社外秘の内容はここに貼らないでください。
            </p>
          </section>

          <section aria-labelledby="review-check" className="tste-card">
            <h3 id="review-check">観点ごとに確かめる</h3>
            {VIEWPOINTS.map((v) => (
              <fieldset
                className="tste-fieldset review-point"
                data-testid={`review-point-${v.id}`}
                key={v.id}
              >
                <legend>{v.label}</legend>
                <p className="tste-muted">{v.question}</p>
                <div className="comm-templates">
                  {CHECK_STATES.map((s) => (
                    <label className="comm-template" key={s}>
                      <input
                        checked={states[v.id] === s}
                        name={`review-${v.id}`}
                        onChange={() => mark(v.id, s)}
                        type="radio"
                      />
                      {STATE_LABEL[s]}
                    </label>
                  ))}
                </div>
                <label className="comm-field">
                  <span>
                    メモ
                    <small className="tste-muted">
                      {" "}
                      {notes[v.id].length}/{NOTE_MAX}
                    </small>
                  </span>
                  <textarea
                    aria-label={`${v.label}のメモ`}
                    maxLength={NOTE_MAX}
                    onChange={(e) => note(v.id, e.target.value)}
                    rows={2}
                    value={notes[v.id]}
                  />
                </label>
              </fieldset>
            ))}
            <label className="comm-field">
              <span>
                私の説明（必須）
                <small className="tste-muted">
                  {" "}
                  {explanation.length}/{NOTE_MAX}
                </small>
              </span>
              <textarea
                aria-label="私の説明"
                maxLength={NOTE_MAX}
                onChange={(e) => {
                  setExplanation(e.target.value.slice(0, NOTE_MAX));
                  touched();
                }}
                placeholder="この下書きをどう使うか、どこまで妥当と考えるかを、自分の言葉で"
                rows={3}
                value={explanation}
              />
            </label>
            <label className="comm-field">
              <span>
                見てほしいこと（任意）
                <small className="tste-muted">
                  {" "}
                  {ask.length}/{NOTE_MAX}
                </small>
              </span>
              <textarea
                aria-label="見てほしいこと"
                maxLength={NOTE_MAX}
                onChange={(e) => {
                  setAsk(e.target.value.slice(0, NOTE_MAX));
                  touched();
                }}
                rows={2}
                value={ask}
              />
            </label>
            <div className="tste-actions-row">
              <button onClick={reset} type="button">
                最初からやり直す
              </button>
            </div>
          </section>

          <section aria-labelledby="review-request" className="tste-card">
            <h3 id="review-request">レビューの依頼（コピー用）</h3>
            <p data-testid="review-tally">
              {CHECK_STATES.map((s) => `${STATE_LABEL[s]} ${counts[s]}`).join(
                "・",
              )}
              （全 {VIEWPOINTS.length} 観点。自分で付けた印の数です）
            </p>
            {ready ? (
              <pre className="comm-draft" data-testid="review-draft">
                {draft}
              </pre>
            ) : (
              <p className="tste-muted" data-testid="review-empty">
                「私の説明」を書くと、ここに依頼の下書きが出ます。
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
                依頼をコピー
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
            <p className="tste-muted tste-note">
              この画面に承認はありません。採否の判断は、権限を持つ人が正式な手続きで行います。見直しの内容は、評価や配置には使われません（そもそも記録されません）。
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}

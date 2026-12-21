"use client";

import { useState } from "react";

import { AppRail } from "../shared/app-rail";
import {
  ALLOCATIONS,
  ALLOCATION_HINT,
  ALLOCATION_LABEL,
  EMPTY_TRIAL,
  SAMPLES,
  TEXT_MAX,
  allowed,
  complete,
  composeDraft,
  emptyPlan,
  trialError,
  type Allocation,
  type Plan,
  type Trial,
} from "./work-model";

// UI-32: who does each step of a synthetic routine piece of work. Client only: no server call, no
// browser storage, no AI, nothing started. The rule that a formal decision stays with a person is
// enforced here (the option is disabled), not just written down.

type CopyState = "idle" | "copied" | "failed";

export function WorkDesign() {
  const [sampleId, setSampleId] = useState(SAMPLES[0]!.id);
  const sample = SAMPLES.find((s) => s.id === sampleId) ?? SAMPLES[0]!;
  const [plan, setPlan] = useState<Plan>(() => emptyPlan(sample));
  const [keep, setKeep] = useState<ReadonlySet<string>>(new Set());
  const [trial, setTrial] = useState<Trial>(EMPTY_TRIAL);
  const [checked, setChecked] = useState(false);
  const [copy, setCopy] = useState<CopyState>("idle");

  const done = complete(sample, plan);
  const periodError = trialError(trial);
  const ready = done && periodError === null;
  const draft = ready ? composeDraft({ keep, plan, sample, trial }) : "";
  const left = sample.tasks.filter((t) => plan[t.id] == null).length;

  const touched = () => {
    setChecked(false);
    setCopy("idle");
  };
  const choose = (id: string) => {
    const next = SAMPLES.find((s) => s.id === id) ?? SAMPLES[0]!;
    setSampleId(next.id);
    setPlan(emptyPlan(next));
    setKeep(new Set());
    setTrial(EMPTY_TRIAL);
    touched();
  };
  const place = (taskId: string, a: Allocation | null) => {
    setPlan((p) => ({ ...p, [taskId]: a }));
    touched();
  };
  const toggleKeep = (taskId: string, on: boolean) => {
    setKeep((k) => {
      const next = new Set(k);
      if (on) next.add(taskId);
      else next.delete(taskId);
      return next;
    });
    touched();
  };
  const setField = (field: keyof Trial, value: string) => {
    setTrial((t) => ({ ...t, [field]: value.slice(0, TEXT_MAX) }));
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
            <p className="page-kicker">TEAM DESIGN · 仕事の分け方</p>
            <h1>仕事の分け方の下書き</h1>
            <p className="tste-muted tste-note" data-testid="work-scope">
              決まった手順の仕事を作業に分け、作業ごとに、人が行うか、道具に支援させるか、任せる候補にするか、誰が最後に決めるかを下書きします。人の評価・配置・採用は題材にしません。書いた内容は保存せず、サーバーにも送りません。何も自動では始まりません。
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
          <legend>題材の仕事</legend>
          {SAMPLES.map((s) => (
            <label className="comm-template" key={s.id}>
              <input
                checked={s.id === sampleId}
                name="work-sample"
                onChange={() => choose(s.id)}
                type="radio"
              />
              {s.title}
            </label>
          ))}
        </fieldset>

        <section aria-labelledby="work-tasks" className="tste-card">
          <h2 id="work-tasks">作業ごとの分け方</h2>
          <p className="tste-muted">目的: {sample.purpose}</p>
          <div className="tste-table-wrap">
            <table className="tste-table work-table">
              <caption className="sr-only">作業と、その分け方</caption>
              <thead>
                <tr>
                  <th scope="col">段階</th>
                  <th scope="col">作業</th>
                  <th scope="col">扱うもの</th>
                  <th scope="col">分け方</th>
                  <th scope="col">自分で続けたい</th>
                </tr>
              </thead>
              <tbody>
                {sample.tasks.map((t) => (
                  <tr data-testid={`work-task-${t.id}`} key={t.id}>
                    <td data-label="段階">{t.phase}</td>
                    <td data-label="作業">{t.name}</td>
                    <td data-label="扱うもの">{t.data}</td>
                    <td data-label="分け方">
                      <select
                        aria-label={`${t.name}の分け方`}
                        onChange={(e) =>
                          place(
                            t.id,
                            e.target.value === ""
                              ? null
                              : (e.target.value as Allocation),
                          )
                        }
                        value={plan[t.id] ?? ""}
                      >
                        <option value="">未定</option>
                        {ALLOCATIONS.map((a) => (
                          <option disabled={!allowed(t, a)} key={a} value={a}>
                            {ALLOCATION_LABEL[a]}
                          </option>
                        ))}
                      </select>
                      {t.noAutomation ? (
                        <small className="tste-muted work-reason">
                          {t.noAutomation}
                        </small>
                      ) : null}
                    </td>
                    <td data-label="自分で続けたい">
                      <input
                        aria-label={`${t.name}を自分で続けたい`}
                        checked={keep.has(t.id)}
                        onChange={(e) => toggleKeep(t.id, e.target.checked)}
                        type="checkbox"
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="tste-muted tste-note">
            「自分で続けたい」は、本人が経験として担い続けたい作業の印です。付けなくても不利になりません。
          </p>
        </section>

        <section aria-labelledby="work-matrix" className="tste-card">
          <h2 id="work-matrix">分けた結果</h2>
          <div className="work-matrix">
            {ALLOCATIONS.map((a) => {
              const tasks = sample.tasks.filter((t) => plan[t.id] === a);
              return (
                <div
                  className="work-column"
                  data-testid={`work-column-${a}`}
                  key={a}
                >
                  <h3>{ALLOCATION_LABEL[a]}</h3>
                  <p className="tste-muted">{ALLOCATION_HINT[a]}</p>
                  {tasks.length ? (
                    <ul className="tste-plain-list">
                      {tasks.map((t) => (
                        <li key={t.id}>{t.name}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="tste-muted">なし</p>
                  )}
                </div>
              );
            })}
          </div>
          {left ? (
            <p className="tste-muted" data-testid="work-left">
              分け方が未定の作業: {left} 件
            </p>
          ) : null}
        </section>

        <div className="comm-grid work-grid">
          <section aria-labelledby="work-trial" className="tste-card">
            <h2 id="work-trial">試し方（任意）</h2>
            <div className="work-dates">
              <label className="comm-field">
                <span>始まり</span>
                <input
                  aria-label="試す期間の始まり"
                  onChange={(e) => setField("from", e.target.value)}
                  type="date"
                  value={trial.from}
                />
              </label>
              <label className="comm-field">
                <span>終わり</span>
                <input
                  aria-label="試す期間の終わり"
                  onChange={(e) => setField("to", e.target.value)}
                  type="date"
                  value={trial.to}
                />
              </label>
            </div>
            {periodError ? (
              <p className="tste-error" role="alert">
                {periodError}
              </p>
            ) : null}
            <label className="comm-field">
              <span>確かめること</span>
              <textarea
                aria-label="確かめること"
                maxLength={TEXT_MAX}
                onChange={(e) => setField("check", e.target.value)}
                rows={2}
                value={trial.check}
              />
            </label>
            <label className="comm-field">
              <span>止める条件</span>
              <textarea
                aria-label="止める条件"
                maxLength={TEXT_MAX}
                onChange={(e) => setField("stopWhen", e.target.value)}
                rows={2}
                value={trial.stopWhen}
              />
            </label>
            <h3>この画面で守っていること</h3>
            <ul className="tste-plain-list" data-testid="work-guards">
              <li>正式な判断を含む作業は、自動化の候補に選べない</li>
              <li>
                個人の連絡先を扱う作業は、データの承認まで自動化の候補に選べない
              </li>
              <li>題材は人の評価・配置・採用を含まない仕事だけ</li>
              <li>保存・送信・自動の開始をしない</li>
            </ul>
          </section>

          <section aria-labelledby="work-draft" className="tste-card">
            <h2 id="work-draft">下書き（コピー用）</h2>
            {ready ? (
              <pre className="comm-draft" data-testid="work-draft-text">
                {draft}
              </pre>
            ) : (
              <p className="tste-muted" data-testid="work-empty">
                {done
                  ? "試す期間を直すと、ここに下書きが出ます。"
                  : "すべての作業の分け方を決めると、ここに下書きが出ます。"}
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
                コピーしました。試すかどうかの相談は、正式な手続き（判断の依頼など）で行ってください。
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

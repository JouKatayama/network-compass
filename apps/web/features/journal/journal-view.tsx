"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  DEMO_MEMBERS,
  MAX_LEARNED,
  MAX_NEXT_STEP,
  createEntry,
  deleteAllEntries,
  deleteEntry,
  fetchEntries,
  fetchExport,
  fetchJournalFeatures,
  getJournalActor,
  journalErrorText,
  setJournalActor,
  updateEntry,
  type JournalEntry,
} from "../../lib/api/journal";
import { AppRail } from "../shared/app-rail";

/** The user's own calendar day, not UTC's: in Japan, 0:00 to 8:59 is already the next day. */
export function localDay(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

const today = () => localDay();

function EntryForm({
  editing,
  onDone,
}: {
  editing: JournalEntry | null;
  onDone: () => void;
}) {
  const queryClient = useQueryClient();
  const [entryOn, setEntryOn] = useState(editing?.entryOn ?? today());
  const [learned, setLearned] = useState(editing?.learned ?? "");
  const [nextStep, setNextStep] = useState(editing?.nextStep ?? "");
  const save = useMutation({
    mutationFn: () => {
      const body = {
        entryOn,
        learned: learned.trim(),
        ...(nextStep.trim() ? { nextStep: nextStep.trim() } : {}),
      };
      return editing ? updateEntry(editing.entryId, body) : createEntry(body);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["journal-entries"] });
      setLearned("");
      setNextStep("");
      onDone();
    },
  });
  return (
    <form
      className="tste-card journal-form"
      data-testid="journal-form"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <h2>{editing ? "記録を直す" : "新しく書く"}</h2>
      <label htmlFor="journal-on">日付</label>
      <input
        id="journal-on"
        onChange={(e) => setEntryOn(e.target.value)}
        required
        type="date"
        value={entryOn}
      />
      <label htmlFor="journal-learned">学んだこと</label>
      <textarea
        id="journal-learned"
        maxLength={MAX_LEARNED}
        onChange={(e) => setLearned(e.target.value)}
        required
        rows={4}
        value={learned}
      />
      <label htmlFor="journal-next">次にやってみること（任意）</label>
      <textarea
        id="journal-next"
        maxLength={MAX_NEXT_STEP}
        onChange={(e) => setNextStep(e.target.value)}
        rows={2}
        value={nextStep}
      />
      <p className="tste-muted tste-note">
        自分のための記録です。ほかの人の評価や、健康・家庭の事情、面談や相談の内容は書かないでください。
      </p>
      <button disabled={save.isPending || !learned.trim()} type="submit">
        {editing ? "変更を保存する" : "記録する"}
      </button>{" "}
      {editing ? (
        <button onClick={onDone} type="button">
          やめる
        </button>
      ) : null}
      {save.error ? (
        <p className="tste-error" role="alert">
          {journalErrorText(save.error, "保存できませんでした。")}
        </p>
      ) : null}
    </form>
  );
}

function Entry({ entry, onEdit }: { entry: JournalEntry; onEdit: () => void }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const remove = useMutation({
    mutationFn: () => deleteEntry(entry.entryId),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["journal-entries"] }),
  });
  return (
    <li className="tste-card journal-entry" data-testid="journal-entry">
      <p className="tste-muted">{entry.entryOn}</p>
      <p className="journal-text">{entry.learned}</p>
      {entry.nextStep ? (
        <p>
          <span className="tste-muted">次にやってみること: </span>
          <span className="journal-text">{entry.nextStep}</span>
        </p>
      ) : null}
      {confirming ? (
        <p role="group" aria-label="削除の確認">
          この記録を削除します。元に戻せません。{" "}
          <button
            disabled={remove.isPending}
            onClick={() => remove.mutate()}
            type="button"
          >
            削除する
          </button>{" "}
          <button onClick={() => setConfirming(false)} type="button">
            やめる
          </button>
        </p>
      ) : (
        <p>
          <button onClick={onEdit} type="button">
            直す
          </button>{" "}
          <button onClick={() => setConfirming(true)} type="button">
            削除
          </button>
        </p>
      )}
      {remove.error ? (
        <p className="tste-error" role="alert">
          {journalErrorText(remove.error, "削除できませんでした。")}
        </p>
      ) : null}
    </li>
  );
}

function Yours() {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<JournalEntry | null>(null);
  const [confirmAll, setConfirmAll] = useState(false);
  const list = useQuery({
    queryFn: ({ signal }) => fetchEntries(signal),
    queryKey: ["journal-entries"],
    retry: false,
    staleTime: 0,
  });
  const exportAll = useMutation({
    mutationFn: async () => {
      const doc = await fetchExport();
      const blob = new Blob([JSON.stringify(doc, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `learning-journal-${doc.exportedAt.slice(0, 10)}.json`;
      link.click();
      URL.revokeObjectURL(url);
    },
  });
  const removeAll = useMutation({
    mutationFn: deleteAllEntries,
    onSuccess: async () => {
      setConfirmAll(false);
      await queryClient.invalidateQueries({ queryKey: ["journal-entries"] });
    },
  });
  if (list.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (list.isError) {
    const refused = (list.error as { status?: number }).status === 403;
    return (
      <p className="tste-error" role="alert">
        {journalErrorText(list.error, "読み込みに失敗しました。")}{" "}
        {refused ? null : (
          <button onClick={() => void list.refetch()} type="button">
            再試行
          </button>
        )}
      </p>
    );
  }
  const data = list.data;
  if (!data) return null;
  return (
    <>
      <p className="tste-muted tste-note" data-testid="journal-note">
        {data.note}
      </p>
      <EntryForm
        editing={editing}
        key={editing?.entryId ?? "new"}
        onDone={() => setEditing(null)}
      />
      {data.entries.length ? (
        <ul className="tste-plain-list" data-testid="journal-entries">
          {data.entries.map((e) => (
            <Entry entry={e} key={e.entryId} onEdit={() => setEditing(e)} />
          ))}
        </ul>
      ) : (
        <p className="tste-card" role="note">
          まだ記録はありません。書かなくても、何も不利にはなりません。
        </p>
      )}
      <section aria-labelledby="journal-own" className="tste-card">
        <h2 id="journal-own">あなたのデータ</h2>
        <p className="tste-muted tste-note">
          記録は、最後に更新してから {data.retentionDays}{" "}
          日たつと、運用の手順で削除されます（暫定。人事・プライバシーの決定待ち）。日数は
          1 件ごとに数え、書き直すとその日から数え直します。保存できるのは{" "}
          {data.maxEntries} 件までです。
        </p>
        <p>
          <button
            disabled={exportAll.isPending}
            onClick={() => exportAll.mutate()}
            type="button"
          >
            すべてを書き出す（JSON）
          </button>{" "}
          {confirmAll ? (
            <span role="group" aria-label="すべて削除の確認">
              自分の記録をすべて削除します。元に戻せません。{" "}
              <button
                disabled={removeAll.isPending}
                onClick={() => removeAll.mutate()}
                type="button"
              >
                すべて削除する
              </button>{" "}
              <button onClick={() => setConfirmAll(false)} type="button">
                やめる
              </button>
            </span>
          ) : (
            <button onClick={() => setConfirmAll(true)} type="button">
              すべて削除
            </button>
          )}
        </p>
        {exportAll.error || removeAll.error ? (
          <p className="tste-error" role="alert">
            {journalErrorText(
              exportAll.error ?? removeAll.error,
              "操作できませんでした。",
            )}
          </p>
        ) : null}
      </section>
    </>
  );
}

function ActorSwitch() {
  const [actor, setActor] = useState(getJournalActor());
  return (
    <p className="tste-muted tste-note">
      <label htmlFor="journal-actor">デモの利用者</label>{" "}
      <select
        id="journal-actor"
        onChange={(e) => {
          setJournalActor(e.target.value);
          setActor(e.target.value);
          // Every list belongs to one person, so a switch starts again from a clean page.
          window.location.reload();
        }}
        value={actor}
      >
        {DEMO_MEMBERS.map((m) => (
          <option key={m.id} value={m.id}>
            {m.label}
          </option>
        ))}
      </select>
    </p>
  );
}

export function JournalView() {
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchJournalFeatures(signal),
    queryKey: ["journal-features"],
    staleTime: Infinity,
  });
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">GROWTH · 自分だけの記録</p>
            <h1>学びのジャーナル</h1>
            <ActorSwitch />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>
        {enabled.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}
        {enabled.data && !enabled.data.journal ? (
          <p className="tste-card" role="note">
            この環境では、学びのジャーナルはまだ有効になっていません。
          </p>
        ) : null}
        {enabled.data?.journal ? <Yours /> : null}
      </main>
    </div>
  );
}

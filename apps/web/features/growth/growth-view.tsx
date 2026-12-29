"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  DEMO_MEMBERS,
  MAX_EXPERIENCES,
  MAX_FOCUS,
  MAX_LINE,
  MAX_OPPORTUNITIES,
  deleteProfile,
  fetchExport,
  fetchGrowthFeatures,
  fetchProfile,
  getGrowthActor,
  growthErrorText,
  saveProfile,
  setGrowthActor,
  toLines,
  type GrowthProfile,
  type SupportMode,
} from "../../lib/api/growth";
import { AppRail } from "../shared/app-rail";

const MODES: { value: SupportMode | ""; label: string; hint: string }[] = [
  { hint: "選ばなくても構いません。", label: "いまは選ばない", value: "" },
  {
    hint: "任された範囲を広げながら進めたいとき。",
    label: "挑戦を中心に進める（Challenge）",
    value: "challenge",
  },
  {
    hint: "手順や相談相手を決めて、支えを受けながら進めたいとき。",
    label: "支えを受けながら進める（Structured Support）",
    value: "structured_support",
  },
];

function ProfileForm({
  onSaved,
  profile,
}: {
  onSaved: () => void;
  profile: GrowthProfile | null;
}) {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<SupportMode | "">(
    profile?.supportMode ?? "",
  );
  const [focus, setFocus] = useState((profile?.focus ?? []).join("\n"));
  const [experiences, setExperiences] = useState(
    (profile?.experiences ?? []).join("\n"),
  );
  const [opportunities, setOpportunities] = useState(
    (profile?.chosenOpportunities ?? []).join("\n"),
  );
  const focusLines = toLines(focus);
  const experienceLines = toLines(experiences);
  const opportunityLines = toLines(opportunities);
  // Which limit is hit, by field, before anything is sent (FR-GRW-03.6). Characters are
  // counted as the server counts them, one per code point.
  const problems = [
    { label: "いま取り組みたいこと", lines: focusLines, max: MAX_FOCUS },
    { label: "これまでの経験", lines: experienceLines, max: MAX_EXPERIENCES },
    {
      label: "自分で選んだ学習機会",
      lines: opportunityLines,
      max: MAX_OPPORTUNITIES,
    },
  ].flatMap(({ label, lines, max }) => [
    ...(lines.length > max
      ? [`${label}が ${lines.length} 件です（${max} 件まで）。`]
      : []),
    ...lines.flatMap((line, i) =>
      [...line].length > MAX_LINE
        ? [
            `${label}の ${i + 1} 行目が ${[...line].length} 字です（${MAX_LINE} 字まで）。`,
          ]
        : [],
    ),
  ]);
  const tooMany = problems.length > 0;
  const save = useMutation({
    mutationFn: () =>
      saveProfile({
        chosenOpportunities: opportunityLines,
        experiences: experienceLines,
        focus: focusLines,
        supportMode: mode === "" ? null : mode,
      }),
    onSuccess: async () => {
      onSaved();
      await queryClient.invalidateQueries({ queryKey: ["growth-profile"] });
    },
  });
  return (
    <form
      className="tste-card growth-form"
      data-testid="growth-form"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <h2>あなたの成長の記録</h2>
      <fieldset>
        <legend>いまの進め方（いつでも変えられます）</legend>
        {MODES.map((m) => (
          <label key={m.value || "none"}>
            <input
              checked={mode === m.value}
              name="growth-mode"
              onChange={() => setMode(m.value)}
              type="radio"
              value={m.value}
            />{" "}
            {m.label}
            <span className="tste-muted tste-note"> — {m.hint}</span>
          </label>
        ))}
        <p className="tste-muted tste-note">
          これは人の分類ではなく、いまの状況に合わせた選択です。どれを選んでも、選ばなくても、評価や配置には使いません。
        </p>
      </fieldset>
      <label htmlFor="growth-focus">
        いま取り組みたいこと（1 行に 1 つ、{MAX_FOCUS} 件まで）
      </label>
      <textarea
        id="growth-focus"
        onChange={(e) => setFocus(e.target.value)}
        rows={3}
        value={focus}
      />
      <label htmlFor="growth-experiences">
        これまでの経験（1 行に 1 つ、{MAX_EXPERIENCES} 件まで）
      </label>
      <textarea
        id="growth-experiences"
        onChange={(e) => setExperiences(e.target.value)}
        rows={4}
        value={experiences}
      />
      <label htmlFor="growth-opportunities">
        自分で選んだ学習機会（1 行に 1 つ、{MAX_OPPORTUNITIES} 件まで）
      </label>
      <textarea
        id="growth-opportunities"
        onChange={(e) => setOpportunities(e.target.value)}
        rows={4}
        value={opportunities}
      />
      <p className="tste-muted tste-note">
        1 行は 200
        字までです。自分のための記録で、ここから学習機会をおすすめすることはありません。ほかの人の評価や、健康・家庭の事情、面談や相談の内容、実名は書かないでください。
      </p>
      {tooMany ? (
        <p className="tste-error" role="alert">
          上限を超えています。直してから保存してください。
          {problems.map((p) => (
            <span className="growth-problem" key={p}>
              {" "}
              {p}
            </span>
          ))}
        </p>
      ) : null}
      <p>
        <button disabled={save.isPending || tooMany} type="submit">
          保存する
        </button>
      </p>
      {save.error ? (
        <p className="tste-error" role="alert">
          {growthErrorText(save.error, "保存できませんでした。")}
        </p>
      ) : null}
    </form>
  );
}

function Yours() {
  const queryClient = useQueryClient();
  const [confirmAll, setConfirmAll] = useState(false);
  const [saved, setSaved] = useState(false);
  const view = useQuery({
    queryFn: ({ signal }) => fetchProfile(signal),
    queryKey: ["growth-profile"],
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
      link.download = `growth-studio-${doc.exportedAt.slice(0, 10)}.json`;
      link.click();
      URL.revokeObjectURL(url);
    },
  });
  const removeAll = useMutation({
    mutationFn: deleteProfile,
    onSuccess: async () => {
      setConfirmAll(false);
      setSaved(false);
      await queryClient.invalidateQueries({ queryKey: ["growth-profile"] });
    },
  });
  if (view.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (view.isError) {
    const refused = (view.error as { status?: number }).status === 403;
    return (
      <p className="tste-error" role="alert">
        {growthErrorText(view.error, "読み込みに失敗しました。")}{" "}
        {refused ? null : (
          <button onClick={() => void view.refetch()} type="button">
            再試行
          </button>
        )}
      </p>
    );
  }
  const data = view.data;
  if (!data) return null;
  return (
    <>
      <p className="tste-muted tste-note" data-testid="growth-note">
        {data.note}
      </p>
      {data.profile ? null : (
        <p className="tste-card" role="note">
          まだ何も書かれていません。書かなくても、何も不利にはなりません。
        </p>
      )}
      <ProfileForm
        key={data.profile?.updatedAt ?? "new"}
        onSaved={() => setSaved(true)}
        profile={data.profile}
      />
      {saved ? (
        <p className="tste-muted" role="status">
          保存しました。
        </p>
      ) : null}
      <section aria-labelledby="growth-own" className="tste-card">
        <h2 id="growth-own">あなたのデータ</h2>
        <p className="tste-muted tste-note">
          記録は、最後に更新してから {data.retentionDays}{" "}
          日たつと、運用の手順で削除されます（暫定。人事・プライバシーの決定待ち）。保存し直すと、その日から数え直します。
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
            {growthErrorText(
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
  const [actor, setActor] = useState(getGrowthActor());
  return (
    <p className="tste-muted tste-note">
      <label htmlFor="growth-actor">デモの利用者</label>{" "}
      <select
        id="growth-actor"
        onChange={(e) => {
          setGrowthActor(e.target.value);
          setActor(e.target.value);
          // Every record belongs to one person, so a switch starts again from a clean page.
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

export function GrowthView() {
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchGrowthFeatures(signal),
    queryKey: ["growth-features"],
    staleTime: Infinity,
  });
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">GROWTH · 自分だけの記録</p>
            <h1>成長のスタジオ</h1>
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
        {enabled.data && !enabled.data.growth ? (
          <p className="tste-card" role="note">
            この環境では、成長のスタジオはまだ有効になっていません。
          </p>
        ) : null}
        {enabled.data?.growth ? <Yours /> : null}
      </main>
    </div>
  );
}

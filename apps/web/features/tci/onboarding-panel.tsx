"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import {
  deleteTciOnboardingOwnItem,
  fetchTciOnboarding,
  getTciActor,
  newOwnItemId,
  ONBOARDING_OWN_TEXT_MAX,
  putTciOnboardingCheck,
  putTciOnboardingOwnItem,
  resetTciOnboarding,
  subscribeTciIdentity,
  tciErrorText,
  type OnboardingItem,
  type OnboardingPhase,
  type OnboardingPhaseId,
  type OnboardingPlan,
} from "../../lib/api/tci";

const PHASE_LABEL: Record<OnboardingPhaseId, string> = {
  days_1_3: "1〜3 日目",
  days_4_7: "4〜7 日目",
  days_8_14: "8〜14 日目",
  days_15_30: "15〜30 日目",
};

const PHASE_ORDER = Object.keys(PHASE_LABEL) as OnboardingPhaseId[];

function useActor(): string {
  return useSyncExternalStore(subscribeTciIdentity, getTciActor, () => "");
}

function Item({
  busy,
  item,
  onRemove,
  onTick,
}: {
  busy: boolean;
  item: OnboardingItem;
  onRemove: () => void;
  onTick: (done: boolean) => void;
}) {
  return (
    <li className="tci-onb-item" data-testid="tci-onb-item">
      <label className="tci-onb-check">
        <input
          checked={item.done}
          disabled={busy}
          onChange={(e) => onTick(e.target.checked)}
          type="checkbox"
        />{" "}
        <span>
          {item.label}
          {item.detail ? (
            <span className="tci-onb-detail">：{item.detail}</span>
          ) : null}
        </span>
      </label>
      {item.origin === "own" ? (
        <span className="tci-onb-own">
          <span className="tci-status tci-status--own">自分の項目</span>{" "}
          <button
            aria-label={`自分の項目「${item.label}」を消す`}
            disabled={busy}
            onClick={onRemove}
            type="button"
          >
            消す
          </button>
        </span>
      ) : null}
      {item.evidence.map((e) => (
        <small className="tci-source" key={e.sourceRef}>
          出典: {e.title}・版 {e.version}・更新 {e.updatedAt}
        </small>
      ))}
    </li>
  );
}

function Phase({
  busy,
  onRemove,
  onTick,
  phase,
}: {
  busy: boolean;
  onRemove: (itemId: string) => void;
  onTick: (itemId: string, done: boolean) => void;
  phase: OnboardingPhase;
}) {
  const id = `tci-onb-${phase.phase}`;
  return (
    <section
      aria-labelledby={id}
      className={
        phase.current ? "tci-onb-phase tci-onb-phase--now" : "tci-onb-phase"
      }
      data-testid="tci-onb-phase"
    >
      <h3 id={id}>
        {PHASE_LABEL[phase.phase]}
        {phase.current ? <span className="tci-onb-now">いま</span> : null}
      </h3>
      {phase.items.length ? (
        <ul className="tste-plain-list tci-onb-list">
          {phase.items.map((item) => (
            <Item
              busy={busy}
              item={item}
              key={item.itemId}
              onRemove={() => onRemove(item.itemId)}
              onTick={(done) => onTick(item.itemId, done)}
            />
          ))}
        </ul>
      ) : (
        <p className="tci-unconfirmed">{phase.note}</p>
      )}
    </section>
  );
}

function AddOwn({
  disabled,
  left,
  onAdd,
}: {
  disabled: boolean;
  left: number;
  onAdd: (phase: OnboardingPhaseId, text: string) => Promise<unknown>;
}) {
  const [phase, setPhase] = useState<OnboardingPhaseId>("days_4_7");
  const [text, setText] = useState("");
  const trimmed = text.trim();
  return (
    <form
      aria-label="自分の項目を足す"
      className="tci-onb-add"
      onSubmit={(e) => {
        e.preventDefault();
        if (!trimmed || left < 1) return;
        // The text is cleared only once it is saved, so a refusal does not lose it.
        onAdd(phase, trimmed).then(
          () => setText(""),
          () => undefined,
        );
      }}
    >
      <label className="tste-field tste-field--inline">
        <span>いつ</span>
        <select
          onChange={(e) => setPhase(e.target.value as OnboardingPhaseId)}
          value={phase}
        >
          {PHASE_ORDER.map((p) => (
            <option key={p} value={p}>
              {PHASE_LABEL[p]}
            </option>
          ))}
        </select>
      </label>
      <label className="tste-field tste-field--inline">
        <span>自分の項目</span>
        <input
          maxLength={ONBOARDING_OWN_TEXT_MAX}
          onChange={(e) => setText(e.target.value)}
          type="text"
          value={text}
        />
      </label>
      <button disabled={disabled || !trimmed || left < 1} type="submit">
        足す
      </button>
      <span className="tste-muted">
        {left < 1
          ? "これ以上は足せません（1 案件に 10 個まで）。"
          : `あと ${left} 個まで足せます。`}
      </span>
    </form>
  );
}

function Reset({
  disabled,
  onReset,
}: {
  disabled: boolean;
  onReset: () => void;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking)
    return (
      <button disabled={disabled} onClick={() => setAsking(true)} type="button">
        最初からやり直す
      </button>
    );
  return (
    <div className="tci-onb-reset" role="group" aria-label="やり直しの確認">
      <span>この案件のチェックと、自分で足した項目を、すべて消します。</span>{" "}
      <button
        disabled={disabled}
        onClick={() => {
          onReset();
          setAsking(false);
        }}
        type="button"
      >
        消す
      </button>{" "}
      <button onClick={() => setAsking(false)} type="button">
        やめる
      </button>
    </div>
  );
}

function summary(plan: OnboardingPlan): { done: number; total: number } {
  const items = plan.phases.flatMap((p) => p.items);
  return { done: items.filter((i) => i.done).length, total: items.length };
}

export function OnboardingPanel({ projectId }: { projectId: string }) {
  const actor = useActor();
  const client = useQueryClient();
  const key = ["tci-onboarding", actor, projectId];
  const plan = useQuery({
    queryFn: ({ signal }) => fetchTciOnboarding(projectId, signal),
    queryKey: key,
    staleTime: 0,
  });
  const keep = (next: OnboardingPlan) => client.setQueryData(key, next);
  const refresh = () => client.invalidateQueries({ queryKey: key });
  const tick = useMutation({
    mutationFn: (v: { done: boolean; itemId: string }) =>
      putTciOnboardingCheck(projectId, v.itemId, v.done),
    onSuccess: keep,
  });
  const add = useMutation({
    mutationFn: (v: { phase: OnboardingPhaseId; text: string }) =>
      putTciOnboardingOwnItem(projectId, newOwnItemId(), v),
    onSuccess: keep,
  });
  const remove = useMutation({
    mutationFn: (itemId: string) =>
      deleteTciOnboardingOwnItem(projectId, itemId),
    onSuccess: refresh,
  });
  const reset = useMutation({
    mutationFn: () => resetTciOnboarding(projectId),
    onSuccess: refresh,
  });
  const busy =
    tick.isPending || add.isPending || remove.isPending || reset.isPending;

  if (plan.isLoading)
    return (
      <p className="tste-muted" role="status">
        最初の 30 日を読み込み中…
      </p>
    );
  if (plan.isError)
    return (
      <section aria-labelledby="tci-onb-heading" className="tste-card">
        <h2 id="tci-onb-heading">最初の 30 日</h2>
        <p className="tste-error" role="alert">
          {tciErrorText(plan.error, "最初の 30 日を読み込めませんでした。")}
        </p>
        <button onClick={() => void plan.refetch()} type="button">
          再試行
        </button>
      </section>
    );
  const data = plan.data;
  if (!data) return null;
  const { done, total } = summary(data);
  const failed = [tick, add, remove, reset].find((m) => m.isError);
  return (
    <section
      aria-labelledby="tci-onb-heading"
      className="tste-card tci-onboarding"
      data-testid="tci-onboarding"
    >
      <div className="tci-block-head">
        <h2 id="tci-onb-heading">
          最初の 30 日
          <span className="tci-onb-day">
            {data.dayNumber !== null
              ? `（参画 ${data.dayNumber} 日目）`
              : "（参画日は、これからです）"}
          </span>
        </h2>
        <span className="tci-status" data-testid="tci-onb-count">
          チェック済み {done} / {total}
        </span>
      </div>
      <p className="tci-onb-private" data-testid="tci-onb-private">
        {data.note}
      </p>
      {data.dayNumber !== null && !data.withinWindow ? (
        <p className="tste-muted tste-note" data-testid="tci-onb-after">
          参画から 30
          日を過ぎています。計画は、見返すためにそのまま残っています。
        </p>
      ) : null}
      <div className="tci-onb-grid">
        {data.phases.map((phase) => (
          <Phase
            busy={busy}
            key={phase.phase}
            onRemove={(itemId) => remove.mutate(itemId)}
            onTick={(itemId, next) => tick.mutate({ done: next, itemId })}
            phase={phase}
          />
        ))}
      </div>
      <AddOwn
        disabled={busy}
        left={data.ownItemsLeft}
        onAdd={(phase, text) => add.mutateAsync({ phase, text })}
      />
      <Reset disabled={busy} onReset={() => reset.mutate()} />
      {failed ? (
        <p className="tste-error" role="alert">
          {tciErrorText(failed.error, "保存できませんでした。")}
        </p>
      ) : null}
    </section>
  );
}

"use client";

import { useState } from "react";

import {
  DEFAULT_POLICY,
  type Exclusion,
  type ObjectivePolicy,
  type Pin,
  type RunSettings,
  type StoredRun,
} from "../../lib/api/tste";

const WEIGHTS: { key: keyof ObjectivePolicy; label: string }[] = [
  { key: "pendingWeight", label: "確認待ちを避ける" },
  { key: "stretchWeight", label: "Stretch（育成）を優先する" },
  { key: "loadWeight", label: "稼働の偏りを避ける" },
  { key: "locationWeight", label: "拠点をまたぐ依存を避ける" },
  { key: "multiroleWeight", label: "兼務を避ける" },
];

const CAPS = [
  { label: "上限なし", value: "" },
  { label: "70%", value: "0.7" },
  { label: "80%", value: "0.8" },
  { label: "90%", value: "0.9" },
  { label: "100%", value: "1" },
];

export function ConditionPanel({
  stored,
  busy,
  onApply,
}: {
  stored: StoredRun;
  busy: boolean;
  onApply(settings: RunSettings): void;
}) {
  const [policy, setPolicy] = useState<ObjectivePolicy>(stored.config.policy);
  const [pins, setPins] = useState<Record<string, string>>(
    Object.fromEntries(stored.config.pins.map((p) => [p.roleId, p.personId])),
  );
  const [keepFixed, setKeepFixed] = useState(
    stored.config.keepTeamFixed ?? false,
  );
  const [excluded, setExcluded] = useState<Set<string>>(
    new Set(
      stored.config.exclusions
        .filter((e) => e.roleId === null)
        .map((e) => e.personId),
    ),
  );

  const apply = () => {
    const pinList: Pin[] = Object.entries(pins)
      .filter(([, personId]) => personId !== "")
      .map(([roleId, personId]) => ({ personId, roleId }));
    const exclusionList: Exclusion[] = [...excluded].map((personId) => ({
      personId,
      roleId: null,
    }));
    onApply({
      exclusions: exclusionList,
      keepTeamFixed: keepFixed,
      pins: pinList,
      policy,
    });
  };

  const reset = () => {
    setPolicy(DEFAULT_POLICY);
    setPins({});
    setKeepFixed(false);
    setExcluded(new Set());
  };

  return (
    <section aria-labelledby="tste-condition-heading" className="tste-card">
      <h3 id="tste-condition-heading">
        条件の変更（重み・必須基準・固定と除外）
      </h3>
      <p className="tste-muted tste-note">
        重みは探索の優先度です。必須基準・固定・除外は「必ず守る条件」で、他の指標で埋め合わせません。
      </p>

      <fieldset className="tste-fieldset">
        <legend>重み（1 が標準）</legend>
        {WEIGHTS.map(({ key, label }) => (
          <label className="tste-slider" key={key}>
            <span>{label}</span>
            <input
              aria-label={label}
              max={3}
              min={0}
              onChange={(e) =>
                setPolicy({ ...policy, [key]: Number(e.target.value) })
              }
              step={0.5}
              type="range"
              value={Number(policy[key])}
            />
            <output>{Number(policy[key]).toFixed(1)}</output>
          </label>
        ))}
      </fieldset>

      <label className="tste-check">
        <input
          checked={keepFixed}
          onChange={(e) => setKeepFixed(e.target.checked)}
          type="checkbox"
        />
        現行チームを固定する（人員は変えず、進め方だけを見直す）
      </label>
      <p className="tste-muted tste-note">
        現行チームが登録されているデータセットでのみ使えます。
      </p>

      <fieldset className="tste-fieldset">
        <legend>必須基準</legend>
        <label className="tste-check">
          <input
            checked={policy.verifiedOnly}
            onChange={(e) =>
              setPolicy({ ...policy, verifiedOnly: e.target.checked })
            }
            type="checkbox"
          />
          検証済みの Evidence のみを使う（確認待ち・Stretch は使わない）
        </label>
        <label className="tste-field tste-field--inline">
          <span>ピーク稼働率の上限</span>
          <select
            onChange={(e) =>
              setPolicy({
                ...policy,
                maxPeakUtilization:
                  e.target.value === "" ? null : Number(e.target.value),
              })
            }
            value={
              policy.maxPeakUtilization === null
                ? ""
                : String(policy.maxPeakUtilization)
            }
          >
            {CAPS.map((cap) => (
              <option key={cap.value} value={cap.value}>
                {cap.label}
              </option>
            ))}
          </select>
        </label>
      </fieldset>

      <fieldset className="tste-fieldset">
        <legend>担当者の固定（その Role は必ずこの人）</legend>
        {stored.roles.map((role) => (
          <label className="tste-field tste-field--inline" key={role.roleId}>
            <span>{role.title}</span>
            <select
              aria-label={`${role.title}を固定`}
              onChange={(e) =>
                setPins({ ...pins, [role.roleId]: e.target.value })
              }
              value={pins[role.roleId] ?? ""}
            >
              <option value="">固定しない</option>
              {stored.people.map((p) => (
                <option key={p.personId} value={p.personId}>
                  {p.pseudonym}
                </option>
              ))}
            </select>
          </label>
        ))}
      </fieldset>

      <fieldset className="tste-fieldset">
        <legend>候補から除外（すべての Role で）</legend>
        <div className="tste-checks">
          {stored.people.map((p) => (
            <label className="tste-check" key={p.personId}>
              <input
                checked={excluded.has(p.personId)}
                onChange={(e) => {
                  const next = new Set(excluded);
                  if (e.target.checked) next.add(p.personId);
                  else next.delete(p.personId);
                  setExcluded(next);
                }}
                type="checkbox"
              />
              {p.pseudonym}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="tste-actions-row">
        <button disabled={busy} onClick={apply} type="button">
          この条件で再計算
        </button>
        <button disabled={busy} onClick={reset} type="button">
          標準に戻す
        </button>
      </div>
    </section>
  );
}

"use client";

import { useState } from "react";

import type {
  EvidenceLevel,
  RoleCardForm,
  RoleRequirement,
  SkillRequirement,
} from "../../lib/api/tste";
import { EVIDENCE_LEVEL_LABEL } from "./labels";

const LEVELS: EvidenceLevel[] = ["L1", "L2", "L3", "L4", "L5"];

/** Edits what PL / Staffing may change on a Role Card. Period and hard rules stay as they are. */
export function RoleEditor({
  role,
  skillOptions,
  busy,
  error,
  onSave,
  onCancel,
}: {
  role: RoleRequirement;
  skillOptions: string[];
  busy: boolean;
  error: string | null;
  onSave(form: RoleCardForm): void;
  onCancel(): void;
}) {
  const [title, setTitle] = useState(role.title);
  const [objective, setObjective] = useState(role.objective);
  const [hours, setHours] = useState(String(role.capacityHoursPerWeek));
  const [touchpoints, setTouchpoints] = useState(
    String(role.requiredReviewTouchpointsPerWeek),
  );
  const [critical, setCritical] = useState(role.isCritical);
  const [stretch, setStretch] = useState(role.allowsStretch);
  const [skills, setSkills] = useState<SkillRequirement[]>(role.requiredSkills);

  const unused = skillOptions.filter(
    (id) => !skills.some((s) => s.skillId === id),
  );
  const duplicate =
    new Set(skills.map((s) => s.skillId)).size !== skills.length;
  const hoursNumber = Number(hours);
  const touchpointsNumber = Number(touchpoints);
  const problems = [
    title.trim() === "" ? "Role 名を入力してください" : null,
    objective.trim() === "" ? "目的を入力してください" : null,
    !(hours.trim() !== "" && hoursNumber > 0 && hoursNumber <= 60)
      ? "稼働は 0 より大きく 60 時間以下にしてください"
      : null,
    !(
      touchpoints.trim() !== "" &&
      Number.isInteger(touchpointsNumber) &&
      touchpointsNumber >= 0 &&
      touchpointsNumber <= 20
    )
      ? "レビュー接点は 0〜20 の整数にしてください"
      : null,
    skills.length === 0 ? "必要スキルを 1 つ以上設定してください" : null,
    duplicate ? "同じスキルを重複して設定できません" : null,
  ].filter((p): p is string => p !== null);

  const update = (index: number, patch: Partial<SkillRequirement>) =>
    setSkills(skills.map((s, i) => (i === index ? { ...s, ...patch } : s)));

  return (
    <form
      aria-label={`${role.title} の編集`}
      className="tste-card tste-editor"
      onSubmit={(e) => {
        e.preventDefault();
        if (problems.length > 0) return;
        onSave({
          allowsStretch: stretch,
          capacityHoursPerWeek: hoursNumber,
          isCritical: critical,
          objective: objective.trim(),
          requiredReviewTouchpointsPerWeek: touchpointsNumber,
          requiredSkills: skills,
          title: title.trim(),
        });
      }}
    >
      <h3>Role の条件を編集</h3>
      <p className="tste-muted tste-note">
        期間と絶対条件（承認・契約など）はここでは変更しません。保存した内容は次回の計算から反映され、これまでの実行結果は保存時の条件のまま残ります。
      </p>
      <div className="tste-form-grid">
        <label className="tste-field">
          <span>Role 名</span>
          <input
            aria-label="Role 名"
            maxLength={500}
            onChange={(e) => setTitle(e.target.value)}
            style={{ width: "100%" }}
            value={title}
          />
        </label>
        <label className="tste-field">
          <span>稼働（h/週）</span>
          <input
            aria-label="稼働"
            inputMode="decimal"
            onChange={(e) => setHours(e.target.value)}
            value={hours}
          />
        </label>
        <label className="tste-field">
          <span>レビュー接点（回/週）</span>
          <input
            aria-label="レビュー接点"
            inputMode="numeric"
            onChange={(e) => setTouchpoints(e.target.value)}
            value={touchpoints}
          />
        </label>
      </div>
      <label className="tste-field">
        <span>目的</span>
        <textarea
          aria-label="目的"
          maxLength={500}
          onChange={(e) => setObjective(e.target.value)}
          rows={2}
          value={objective}
        />
      </label>
      <div className="tste-checks">
        <label className="tste-check">
          <input
            checked={critical}
            onChange={(e) => setCritical(e.target.checked)}
            type="checkbox"
          />
          必須 Role（充足できないと案が成立しない）
        </label>
        <label className="tste-check">
          <input
            checked={stretch}
            onChange={(e) => setStretch(e.target.checked)}
            type="checkbox"
          />
          Stretch を許可する（レビュー付き）
        </label>
      </div>

      <fieldset className="tste-fieldset">
        <legend>必要スキルと確認水準</legend>
        {skills.map((skill, index) => (
          <div className="tste-form-grid" key={skill.skillId + index}>
            <label className="tste-field">
              <span>スキル</span>
              <select
                aria-label={`スキル ${index + 1}`}
                onChange={(e) => update(index, { skillId: e.target.value })}
                value={skill.skillId}
              >
                {[skill.skillId, ...unused].map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </label>
            <label className="tste-field">
              <span>確認水準</span>
              <select
                aria-label={`確認水準 ${index + 1}`}
                onChange={(e) =>
                  update(index, {
                    minEvidenceLevel: e.target.value as EvidenceLevel,
                  })
                }
                value={skill.minEvidenceLevel}
              >
                {LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {EVIDENCE_LEVEL_LABEL[level]} 以上
                  </option>
                ))}
              </select>
            </label>
            <label className="tste-field">
              <span>扱い</span>
              <select
                aria-label={`扱い ${index + 1}`}
                onChange={(e) =>
                  update(index, { severity: e.target.value as "hard" | "soft" })
                }
                value={skill.severity}
              >
                <option value="hard">必須条件</option>
                <option value="soft">参考</option>
              </select>
            </label>
            <label className="tste-check">
              <input
                checked={skill.mustVerify}
                onChange={(e) =>
                  update(index, { mustVerify: e.target.checked })
                }
                type="checkbox"
              />
              検証必須
            </label>
            <div className="tste-actions-row">
              <button
                aria-label={`スキル ${index + 1} を外す`}
                onClick={() => setSkills(skills.filter((_, i) => i !== index))}
                type="button"
              >
                外す
              </button>
            </div>
          </div>
        ))}
        <div className="tste-actions-row">
          <button
            disabled={unused.length === 0}
            onClick={() =>
              setSkills([
                ...skills,
                {
                  minEvidenceLevel: "L2",
                  mustVerify: true,
                  severity: "hard",
                  skillId: unused[0] ?? "",
                },
              ])
            }
            type="button"
          >
            スキルを追加
          </button>
        </div>
      </fieldset>

      {problems.length > 0 ? (
        <ul className="tste-error" role="alert">
          {problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      ) : null}
      {error ? (
        <p className="tste-error" role="alert">
          {error}
        </p>
      ) : null}
      <div className="tste-actions-row">
        <button disabled={busy || problems.length > 0} type="submit">
          保存する
        </button>
        <button disabled={busy} onClick={onCancel} type="button">
          キャンセル
        </button>
      </div>
    </form>
  );
}

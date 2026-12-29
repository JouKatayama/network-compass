"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import {
  answerMyRequest,
  confirmTsteDecision,
  createMyOffer,
  fetchMyActivity,
  fetchMyDecisions,
  fetchMyProfile,
  fetchMyRequests,
  fetchTsteDatasets,
  getTsteActor,
  getTsteRole,
  revokeMyOffer,
  updateMyOffer,
  revokeMyPreference,
  revokeMyRequest,
  saveMyPreference,
  subscribeTsteIdentity,
  tsteErrorText,
  type CollaborationNeed,
  type IncomingRequest,
  type MyProfile,
  type SupportType,
  type TsteRole,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import {
  activityLabel,
  DECISION_STATUS_LABEL,
  SLOT_REANSWER_NOTE,
  SLOT_STATE,
  SUPPORT_TYPE_LABEL,
  formatDateTime,
} from "./labels";
import { requestDetail } from "./sent-requests-panel";
import { StatusBadge } from "./status-badge";
import { TsteNav } from "./tste-nav";

const NEEDS: { value: CollaborationNeed; label: string }[] = [
  { label: "同期の会議が必要", value: "sync_meeting_needed" },
  { label: "文章での仕様確認が得意", value: "written_spec_preferred" },
  { label: "レビューを頻繁にしてほしい", value: "frequent_review_preferred" },
  { label: "出社での作業を希望", value: "onsite_preferred" },
];

const REQUEST_STATUS: Record<string, string> = {
  accepted: "承諾済み",
  declined: "辞退",
  expired: "期限切れ",
  pending: "返事待ち",
  revoked: "承諾を取り消しました",
  withdrawn: "依頼者が取り消しました",
};

/** Where a request stands now. The API derives it; older answers fall back to the fields. */
function requestState(r: IncomingRequest): string {
  if (r.state) return r.state;
  if (r.withdrawnAt) return "withdrawn";
  return r.acceptanceStatus;
}

function slotText(r: IncomingRequest): string | null {
  if (!r.slot) return null;
  const confirmed = r.slotConfirmedAt ? "・時間の確保を確認済み" : "";
  return `${formatDateTime(r.slot.start)}から${r.slot.minutes}分${confirmed}`;
}

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
}

function PreferenceSection({
  datasetId,
  profile,
  onSaved,
}: {
  datasetId: string;
  profile: MyProfile;
  onSaved(profile: MyProfile): void;
}) {
  const current = profile.preference;
  const [use, setUse] = useState(
    current !== null && !current.revoked && current.disclosureScope.length > 0,
  );
  const [goals, setGoals] = useState((current?.careerGoals ?? []).join("\n"));
  const [skills, setSkills] = useState<string[]>(
    current?.stretchSkillIds ?? [],
  );
  const [needs, setNeeds] = useState<CollaborationNeed[]>(
    current?.collaborationNeeds ?? [],
  );
  const [touchpoints, setTouchpoints] = useState(
    current?.reviewTouchpointsPerWeek === null || current === null
      ? ""
      : String(current.reviewTouchpointsPerWeek),
  );
  const [expiry, setExpiry] = useState(current?.expiresAt ?? "");

  const save = useMutation({
    mutationFn: () =>
      saveMyPreference(datasetId, {
        careerGoals: goals
          .split("\n")
          .map((g) => g.trim())
          .filter((g) => g !== ""),
        collaborationNeeds: needs,
        expiresAt: expiry === "" ? null : expiry,
        reviewTouchpointsPerWeek:
          touchpoints === "" ? null : Number(touchpoints),
        stretchSkillIds: skills,
        useForComparison: use,
      }),
    onSuccess: onSaved,
  });
  const revoke = useMutation({
    mutationFn: () => revokeMyPreference(datasetId),
    onSuccess: onSaved,
  });

  const state = !current
    ? "未設定（使われていません）"
    : current.revoked
      ? "撤回済み（次の計算から使われません）"
      : profile.preferenceInEffect
        ? "公開中（チーム設計の候補比較に使われます）"
        : "非公開（使われていません）";

  return (
    <section aria-labelledby="tste-me-pref" className="tste-card">
      <h3 id="tste-me-pref">希望と働き方（Will / Career / Stretch）</h3>
      <p className="tste-muted tste-note">
        公開しなくても、配置案で不利になりません。公開した内容は、あなたが許可した目的にだけ使われ、いつでも撤回できます。
      </p>
      <p role="status">
        <strong>現在の状態:</strong> {state}
      </p>

      <label className="tste-check">
        <input
          checked={use}
          onChange={(e) => setUse(e.target.checked)}
          type="checkbox"
        />
        チーム設計の候補比較に使うことを許可する
      </label>

      <label className="tste-field">
        <span>キャリアの希望（1行に1つ・5つまで）</span>
        <textarea
          aria-label="キャリアの希望"
          maxLength={2500}
          onChange={(e) => setGoals(e.target.value)}
          rows={3}
          value={goals}
        />
      </label>
      <p className="tste-muted tste-note">
        健康・家庭の事情や、相談で話した内容は書かないでください。この欄の文章は、あなた以外の誰にも表示されません。
      </p>

      <fieldset className="tste-fieldset">
        <legend>挑戦してみたいスキル（Stretch）</legend>
        <div className="tste-checks">
          {profile.skillOptions.map((id) => (
            <label className="tste-check" key={id}>
              <input
                checked={skills.includes(id)}
                onChange={() => setSkills(toggle(skills, id))}
                type="checkbox"
              />
              {id}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="tste-fieldset">
        <legend>働き方の条件（自分で選ぶ項目のみ）</legend>
        <div className="tste-checks">
          {NEEDS.map((n) => (
            <label className="tste-check" key={n.value}>
              <input
                checked={needs.includes(n.value)}
                onChange={() => setNeeds(toggle(needs, n.value))}
                type="checkbox"
              />
              {n.label}
            </label>
          ))}
        </div>
        <label className="tste-field tste-field--inline">
          <span>希望するレビュー回数（週）</span>
          <input
            aria-label="希望するレビュー回数"
            inputMode="numeric"
            onChange={(e) => setTouchpoints(e.target.value)}
            value={touchpoints}
          />
        </label>
      </fieldset>

      <label className="tste-field tste-field--inline">
        <span>公開の期限（任意）</span>
        <input
          aria-label="公開の期限"
          onChange={(e) => setExpiry(e.target.value)}
          type="date"
          value={expiry}
        />
      </label>

      {save.isError || revoke.isError ? (
        <p className="tste-error" role="alert">
          {tsteErrorText(save.error ?? revoke.error, "保存できませんでした。")}
        </p>
      ) : null}
      <div className="tste-actions-row">
        <button
          disabled={save.isPending}
          onClick={() => save.mutate()}
          type="button"
        >
          保存する
        </button>
        <button
          disabled={revoke.isPending || !current || current.revoked}
          onClick={() => revoke.mutate()}
          type="button"
        >
          公開を撤回する
        </button>
      </div>
    </section>
  );
}

function OfferSection({
  datasetId,
  profile,
  onSaved,
}: {
  datasetId: string;
  profile: MyProfile;
  onSaved(profile: MyProfile): void;
}) {
  const [skills, setSkills] = useState<string[]>([]);
  const [type, setType] = useState<SupportType>("review");
  const [hours, setHours] = useState("2");
  const [expiry, setExpiry] = useState("");
  const [reviewSlots, setReviewSlots] = useState(false);
  // The offer being changed, or null when the form registers a new one (FR-TSTE-11.7).
  const [editing, setEditing] = useState<string | null>(null);

  const startEdit = (offer: MyProfile["offers"][number]["offer"]) => {
    setEditing(offer.offerId);
    setSkills([...offer.skillIds]);
    setType(offer.supportType);
    setHours(String(offer.maxHoursPerWeek));
    setExpiry(offer.expiresAt ? offer.expiresAt.slice(0, 10) : "");
    setReviewSlots(offer.disclosureScope.includes("review_coordination"));
  };
  const clearForm = () => {
    setEditing(null);
    setSkills([]);
  };

  const create = useMutation({
    mutationFn: () => {
      const form = {
        allowReviewSlots: reviewSlots,
        expiresAt: expiry === "" ? null : expiry,
        maxHoursPerWeek: Number(hours),
        skillIds: skills,
        supportType: type,
      };
      return editing
        ? updateMyOffer(datasetId, editing, form)
        : createMyOffer(datasetId, form);
    },
    onSuccess: (next) => {
      clearForm();
      onSaved(next);
    },
  });
  const revoke = useMutation({
    mutationFn: (offerId: string) => revokeMyOffer(datasetId, offerId),
    onSuccess: onSaved,
  });

  return (
    <section aria-labelledby="tste-me-offers" className="tste-card">
      <h3 id="tste-me-offers">支援できること（Expert / Mentor）</h3>
      <p className="tste-muted tste-note">
        依頼は都度あなたの承諾で確定します。承諾するまで、支援の工数としては数えられません。
      </p>
      {profile.offers.length === 0 ? (
        <p className="tste-muted">まだ登録していません。</p>
      ) : (
        <ul className="tste-plain-list tste-offer-list">
          {profile.offers.map(({ offer, inEffect, committedHours }) => (
            <li key={offer.offerId}>
              <strong>{SUPPORT_TYPE_LABEL[offer.supportType]}</strong>
              <span className="tste-muted">
                {offer.skillIds.join("、")}・上限 週{offer.maxHoursPerWeek}
                時間・依頼済み {committedHours}時間
                {offer.disclosureScope.includes("review_coordination")
                  ? "・レビュー調整の時間枠の依頼を受ける"
                  : ""}
              </span>
              <StatusBadge
                presentation={
                  inEffect
                    ? { glyph: "✓", label: "公開中", tone: "ok" }
                    : {
                        glyph: "—",
                        label: "撤回済み・期限切れ",
                        tone: "pending",
                      }
                }
              />
              <button
                aria-label={`変更する（${SUPPORT_TYPE_LABEL[offer.supportType]}・${offer.skillIds.join("、")}）`}
                className="tste-link-button"
                disabled={!inEffect || create.isPending}
                onClick={() => startEdit(offer)}
                type="button"
              >
                変更する
              </button>
              <button
                aria-label={`撤回する（${SUPPORT_TYPE_LABEL[offer.supportType]}・${offer.skillIds.join("、")}）`}
                className="tste-link-button"
                disabled={!inEffect || revoke.isPending}
                onClick={() => revoke.mutate(offer.offerId)}
                type="button"
              >
                撤回する
              </button>
            </li>
          ))}
        </ul>
      )}

      <fieldset className="tste-fieldset">
        <legend>{editing ? "支援の内容を変える" : "支援を登録する"}</legend>
        {editing ? (
          <p className="tste-muted tste-note">
            上限は、依頼済みの時間（承諾したものと返事待ちのもの）より下げられません。変えても、届いている依頼はそのまま残ります。
          </p>
        ) : null}
        <div className="tste-checks">
          {profile.skillOptions.map((id) => (
            <label className="tste-check" key={id}>
              <input
                checked={skills.includes(id)}
                onChange={() => setSkills(toggle(skills, id))}
                type="checkbox"
              />
              {id}
            </label>
          ))}
        </div>
        <div className="tste-form-grid">
          <label className="tste-field">
            <span>支援の種類</span>
            <select
              aria-label="支援の種類"
              onChange={(e) => setType(e.target.value as SupportType)}
              value={type}
            >
              {(Object.keys(SUPPORT_TYPE_LABEL) as SupportType[]).map((t) => (
                <option key={t} value={t}>
                  {SUPPORT_TYPE_LABEL[t]}
                </option>
              ))}
            </select>
          </label>
          <label className="tste-field">
            <span>上限（時間/週）</span>
            <input
              aria-label="上限"
              inputMode="decimal"
              onChange={(e) => setHours(e.target.value)}
              value={hours}
            />
          </label>
          <label className="tste-field">
            <span>期限（任意）</span>
            <input
              aria-label="支援の期限"
              onChange={(e) => setExpiry(e.target.value)}
              type="date"
              value={expiry}
            />
          </label>
        </div>
        <label className="tste-check">
          <input
            checked={reviewSlots}
            onChange={() => setReviewSlots(!reviewSlots)}
            type="checkbox"
          />
          レビュー調整で、日時を決めた時間枠の依頼も受ける（任意。受けなくても不利になりません）
        </label>
        {create.isError || revoke.isError ? (
          <p className="tste-error" role="alert">
            {tsteErrorText(
              create.error ?? revoke.error,
              "保存できませんでした。",
            )}
          </p>
        ) : null}
        <div className="tste-actions-row">
          <button
            disabled={
              skills.length === 0 || !(Number(hours) > 0) || create.isPending
            }
            onClick={() => create.mutate()}
            type="button"
          >
            {editing ? "変更を保存する" : "登録する"}
          </button>
          {editing ? (
            <button onClick={clearForm} type="button">
              やめる
            </button>
          ) : null}
        </div>
      </fieldset>
    </section>
  );
}

export function MyPage() {
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const actor = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteActor,
    () => "",
  );
  const queryClient = useQueryClient();
  const ready = role === "member" && actor !== "";
  const [datasetChoice, setDatasetChoice] = useState<string | null>(null);

  const datasets = useQuery({
    enabled: role === "member",
    queryFn: ({ signal }) => fetchTsteDatasets(signal),
    queryKey: ["tste-datasets"],
  });
  const datasetId = datasetChoice ?? datasets.data?.[0]?.datasetId ?? null;
  const enabled = ready && datasetId !== null;

  const profile = useQuery({
    enabled,
    queryFn: ({ signal }) => fetchMyProfile(datasetId ?? "", signal),
    queryKey: ["tste-my-profile", datasetId, actor],
  });
  const requests = useQuery({
    enabled,
    queryFn: ({ signal }) => fetchMyRequests(datasetId ?? "", signal),
    queryKey: ["tste-my-requests", datasetId, actor],
  });
  const decisions = useQuery({
    enabled,
    queryFn: ({ signal }) => fetchMyDecisions(datasetId ?? "", signal),
    queryKey: ["tste-my-decisions", datasetId, actor],
  });
  const activity = useQuery({
    enabled,
    queryFn: ({ signal }) => fetchMyActivity(signal),
    queryKey: ["tste-my-activity", datasetId, actor],
    staleTime: 0,
  });

  const refreshAround = () => {
    void queryClient.invalidateQueries({ queryKey: ["tste-my-requests"] });
    void queryClient.invalidateQueries({ queryKey: ["tste-my-activity"] });
  };
  const saved = (next: MyProfile) => {
    queryClient.setQueryData(["tste-my-profile", datasetId, actor], next);
    refreshAround();
  };

  const answer = useMutation({
    mutationFn: (input: {
      id: string;
      response: "accept" | "decline";
      confirmSlot?: boolean;
      revision?: number;
    }) =>
      answerMyRequest(input.id, input.response, {
        confirmSlot: input.confirmSlot,
        expectedRevision: input.revision,
      }),
    onSuccess: () => {
      refreshAround();
      void queryClient.invalidateQueries({ queryKey: ["tste-my-profile"] });
    },
  });
  // ADR-024: the person takes back an acceptance. Sent with the revision that was shown, so a
  // change made elsewhere in between is refused rather than overwritten.
  const revokeRequest = useMutation({
    mutationFn: (input: { id: string; revision?: number }) =>
      revokeMyRequest(input.id, input.revision),
    onSuccess: () => {
      refreshAround();
      void queryClient.invalidateQueries({ queryKey: ["tste-my-profile"] });
    },
  });
  const confirm = useMutation({
    mutationFn: (input: {
      id: string;
      slot: string;
      response: "confirm" | "decline";
    }) => confirmTsteDecision(input.id, input.slot, input.response),
    onSuccess: () => {
      refreshAround();
      void queryClient.invalidateQueries({ queryKey: ["tste-my-decisions"] });
    },
  });

  const loadError = profile.error ?? requests.error ?? decisions.error;

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">
              TEAM DESIGN · 08 MY CAREER / PREFERENCES
            </p>
            <h1>自分の希望と公開設定</h1>
            <TsteNav current="me" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        {!ready ? (
          <section className="tste-card" role="status">
            <p>
              この画面は、メンバー本人が自分の情報を管理するためのものです。
              上の「表示ロール」で<strong>メンバー本人</strong>
              を選び、「操作者ID」に自分の仮名ID（例: p-c）を入力してください。
            </p>
          </section>
        ) : (
          <>
            <section
              aria-label="データセット"
              className="tste-card tste-context"
            >
              <label className="tste-field">
                <span>データセット</span>
                <select
                  onChange={(e) => setDatasetChoice(e.target.value)}
                  value={datasetId ?? ""}
                >
                  {(datasets.data ?? []).map((d) => (
                    <option key={d.datasetId} value={d.datasetId}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </label>
              <p className="tste-muted tste-note">
                ここに表示されるのはあなたの情報だけです。他の人の情報は表示されません。
              </p>
            </section>

            {loadError ? (
              <p className="tste-error" role="alert">
                {tsteErrorText(loadError, "読み込みに失敗しました。")}
              </p>
            ) : null}

            {profile.data ? (
              <>
                <PreferenceSection
                  datasetId={profile.data.datasetId}
                  key={`pref-${profile.dataUpdatedAt}`}
                  onSaved={saved}
                  profile={profile.data}
                />
                <OfferSection
                  datasetId={profile.data.datasetId}
                  key={`offer-${profile.data.offers.length}`}
                  onSaved={saved}
                  profile={profile.data}
                />
              </>
            ) : null}

            <section aria-labelledby="tste-me-requests" className="tste-card">
              <h3 id="tste-me-requests">あなたへの支援の依頼</h3>
              {answer.isError ? (
                <p className="tste-error" role="alert">
                  {tsteErrorText(answer.error, "回答を記録できませんでした。")}
                </p>
              ) : null}
              {revokeRequest.isError ? (
                <p className="tste-error" role="alert">
                  {tsteErrorText(
                    revokeRequest.error,
                    "承諾を取り消せませんでした。読み込み直してから、もう一度お試しください。",
                  )}
                </p>
              ) : null}
              {requests.isPending ? (
                <p className="tste-muted" role="status">
                  読み込み中…
                </p>
              ) : (requests.data ?? []).length === 0 ? (
                <p className="tste-muted">依頼はありません。</p>
              ) : (
                <ul className="tste-plain-list">
                  {(requests.data ?? []).map((r) => (
                    <li className="tste-decision" key={r.requestId}>
                      <strong>
                        {r.projectName} / {r.roleTitle}
                      </strong>
                      <span className="tste-muted">
                        週{r.hoursPerWeek}時間・{formatDateTime(r.createdAt)}
                        {requestDetail(r) ? `・${requestDetail(r)}` : ""}
                        {slotText(r) ? `・${slotText(r)}` : ""}
                      </span>
                      <span className="tste-tag tste-tag--pending">
                        {REQUEST_STATUS[requestState(r)]}
                      </span>
                      {requestState(r) === "pending" ? (
                        <span className="tste-slot-actions">
                          <button
                            disabled={answer.isPending}
                            onClick={() =>
                              answer.mutate({
                                id: r.requestId,
                                response: "accept",
                                revision: r.revision,
                              })
                            }
                            type="button"
                          >
                            承諾する
                          </button>
                          {r.slot ? (
                            <button
                              disabled={answer.isPending}
                              onClick={() =>
                                answer.mutate({
                                  confirmSlot: true,
                                  id: r.requestId,
                                  response: "accept",
                                  revision: r.revision,
                                })
                              }
                              type="button"
                            >
                              承諾し、この時間が空いていることも確認する
                            </button>
                          ) : null}
                          <button
                            disabled={answer.isPending}
                            onClick={() =>
                              answer.mutate({
                                id: r.requestId,
                                response: "decline",
                              })
                            }
                            type="button"
                          >
                            辞退する
                          </button>
                        </span>
                      ) : null}
                      {requestState(r) === "accepted" ? (
                        <span className="tste-slot-actions">
                          <button
                            disabled={revokeRequest.isPending}
                            onClick={() =>
                              revokeRequest.mutate({
                                id: r.requestId,
                                revision: r.revision,
                              })
                            }
                            type="button"
                          >
                            承諾を取り消す
                          </button>
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="tste-me-decisions" className="tste-card">
              <h3 id="tste-me-decisions">あなたが関わる推薦</h3>
              <p className="tste-muted tste-note">
                あなたの担当だけが表示されます。確認するかどうかは、あなたが決められます。
              </p>
              {confirm.isError ? (
                <p className="tste-error" role="alert">
                  {tsteErrorText(confirm.error, "回答を記録できませんでした。")}
                </p>
              ) : null}
              {decisions.isPending ? (
                <p className="tste-muted" role="status">
                  読み込み中…
                </p>
              ) : (decisions.data ?? []).length === 0 ? (
                <p className="tste-muted">あなたが関わる推薦はありません。</p>
              ) : (
                <ul className="tste-plain-list">
                  {(decisions.data ?? []).map((d) => (
                    <li className="tste-decision" key={d.decisionId}>
                      <strong>
                        あなたの担当:{" "}
                        {d.myRoles.map((r) => r.roleTitle).join("、")}
                      </strong>
                      {d.myRoles.some((r) => r.isStretch) ? (
                        <span className="tste-tag tste-tag--tradeoff">
                          Stretch（レビュー付き）
                        </span>
                      ) : null}
                      <span className="tste-muted">
                        {formatDateTime(d.createdAt)}・全体の状況:{" "}
                        {DECISION_STATUS_LABEL[d.status]}
                      </span>
                      <StatusBadge
                        presentation={
                          SLOT_STATE[d.myState] ?? SLOT_STATE.pending!
                        }
                      />
                      <span className="tste-slot-actions">
                        <button
                          disabled={confirm.isPending}
                          onClick={() =>
                            confirm.mutate({
                              id: d.decisionId,
                              response: "confirm",
                              slot: d.mySlot,
                            })
                          }
                          type="button"
                        >
                          確認する
                        </button>
                        <button
                          disabled={confirm.isPending}
                          onClick={() =>
                            confirm.mutate({
                              id: d.decisionId,
                              response: "decline",
                              slot: d.mySlot,
                            })
                          }
                          type="button"
                        >
                          辞退する
                        </button>
                        {d.myState !== "pending" ? (
                          <span
                            className="tste-muted"
                            data-testid="tste-slot-reanswer"
                          >
                            {SLOT_REANSWER_NOTE}
                          </span>
                        ) : null}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              <p className="tste-muted tste-note">
                この確認は記録のためのものです。人事・Staffing
                システムには反映されません。
              </p>
            </section>

            <section aria-labelledby="tste-me-activity" className="tste-card">
              <h3 id="tste-me-activity">自分の操作の履歴</h3>
              <p className="tste-muted tste-note">
                あなたが行った操作の記録です。他の人があなたの情報を見た履歴は、今後の対応です。
              </p>
              {activity.isPending ? (
                <p className="tste-muted" role="status">
                  読み込み中…
                </p>
              ) : (activity.data ?? []).length === 0 ? (
                <p className="tste-muted">記録はまだありません。</p>
              ) : (
                <ul className="tste-plain-list tste-activity-list">
                  {(activity.data ?? []).map((e) => (
                    <li key={e.eventId}>
                      {formatDateTime(e.occurredAt)}・{activityLabel(e)}
                      {e.outcome === "denied" ? "（許可されませんでした）" : ""}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  useDeferredValue,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

import type {
  DurationBucket,
  InteractionCaptureRequestSchema,
  PersonIdentitySchema,
} from "../../lib/api/generated";
import { captureInteraction } from "../../lib/api/interactions";
import { searchPeople } from "../../lib/api/people";

type AnalogType = NonNullable<InteractionCaptureRequestSchema["type"]>;
type ContextTag = NonNullable<InteractionCaptureRequestSchema["contextTag"]>;

const TYPE_OPTIONS: ReadonlyArray<{ label: string; value: AnalogType }> = [
  { label: "オフィスで会話", value: "OFFICE_CHAT" },
  { label: "コーヒー", value: "COFFEE" },
  { label: "ランチ", value: "LUNCH" },
  { label: "ディナー", value: "DINNER" },
  { label: "コミュニティ", value: "COMMUNITY" },
  { label: "アクティビティ", value: "ACTIVITY" },
  { label: "メンタリング", value: "MENTORING_SESSION" },
  { label: "その他", value: "OTHER" },
];

const DURATION_OPTIONS: ReadonlyArray<{
  label: string;
  value: DurationBucket;
}> = [
  { label: "少し", value: "SHORT" },
  { label: "しっかり", value: "MEDIUM" },
  { label: "長く", value: "LONG" },
];

const MAX_OTHER_PERSONS = 5;

const CONTEXT_TAG_OPTIONS: ReadonlyArray<{
  label: string;
  desc: string;
  value: ContextTag;
}> = [
  { label: "社交", desc: "ゴルフ・食事・社内イベントなど", value: "social" },
  { label: "業務", desc: "案件相談・業務連絡など", value: "business" },
  {
    label: "プロジェクト",
    desc: "チームや案件の文脈での接点",
    value: "project",
  },
];

function toLocalDateTimeInput(date: Date): string {
  const offsetMilliseconds = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offsetMilliseconds)
    .toISOString()
    .slice(0, 16);
}

type AnalogInteractionFormProps = {
  onCancel(): void;
  onCaptured(): Promise<void>;
  person: PersonIdentitySchema;
};

export function AnalogInteractionForm({
  onCancel,
  onCaptured,
  person,
}: AnalogInteractionFormProps) {
  const queryClient = useQueryClient();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const typeErrorId = useId();
  const durationErrorId = useId();
  const dateErrorId = useId();
  const formErrorId = useId();
  const openedAt = useMemo(() => new Date(), []);
  const clientRequestId = useMemo(() => crypto.randomUUID(), []);
  const [type, setType] = useState<AnalogType | "">("");
  const [duration, setDuration] = useState<DurationBucket | "">("");
  const [occurredAt, setOccurredAt] = useState(() =>
    toLocalDateTimeInput(openedAt),
  );
  const [contextTag, setContextTag] = useState<ContextTag | "">("");
  const [businessContextRef, setBusinessContextRef] = useState("");
  const [submitted, setSubmitted] = useState(false);

  // Group selection: start with the anchor person pre-selected
  const [selectedIds, setSelectedIds] = useState<string[]>([person.personId]);
  const [searchQuery, setSearchQuery] = useState("");
  const deferredQuery = useDeferredValue(searchQuery);

  const { data: searchResults } = useQuery({
    queryKey: ["people-search", deferredQuery],
    queryFn: ({ signal }) => searchPeople(deferredQuery, signal),
    enabled: true,
    staleTime: 10_000,
  });

  const earliestOccurredAt = useMemo(() => {
    const earliest = new Date(openedAt);
    earliest.setDate(earliest.getDate() - 30);
    return toLocalDateTimeInput(earliest);
  }, [openedAt]);
  const latestOccurredAt = toLocalDateTimeInput(new Date());

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  const mutation = useMutation({
    mutationFn: (request: InteractionCaptureRequestSchema) =>
      captureInteraction(request),
    onSuccess: async () => {
      // Fetching a person's detail records a view of them (when both agreed to it). Refetch only
      // the detail on screen; the other people's cached details are only marked stale, and load
      // again when this person actually opens them (FR-NET-13.6).
      for (const personId of selectedIds) {
        await queryClient.invalidateQueries({
          exact: true,
          queryKey: ["person-detail", personId],
          refetchType: "active",
        });
      }
      await onCaptured();
    },
  });

  const typeInvalid = submitted && !type;
  const durationInvalid = submitted && !duration;
  const selectedDate = new Date(occurredAt);
  const dateOutOfRange =
    !occurredAt ||
    Number.isNaN(selectedDate.getTime()) ||
    selectedDate < new Date(earliestOccurredAt) ||
    selectedDate > new Date();
  const dateInvalid = submitted && dateOutOfRange;

  const togglePerson = (personId: string) => {
    if (personId === person.personId) return; // anchor person cannot be deselected
    setSelectedIds((prev) =>
      prev.includes(personId)
        ? prev.filter((id) => id !== personId)
        : [...prev, personId],
    );
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitted(true);
    mutation.reset();
    if (!type || !duration || dateOutOfRange) return;

    mutation.mutate({
      clientRequestId,
      durationBucket: duration,
      occurredAt: selectedDate.toISOString(),
      otherPersonIds: selectedIds,
      type,
      contextTag: contextTag || undefined,
      businessContextRef: businessContextRef.trim() || undefined,
    });
  };

  const atMax = selectedIds.length >= MAX_OTHER_PERSONS;
  const additionalSelected = selectedIds.filter((id) => id !== person.personId);

  return (
    <div className="capture-content">
      <button className="capture-back" onClick={onCancel} type="button">
        <span aria-hidden="true">←</span> 詳細へ戻る
      </button>
      <header className="capture-heading">
        <p>ANALOG CONTACT</p>
        <h2 id="person-detail-title" ref={headingRef} tabIndex={-1}>
          接点を記録
        </h2>
        <span>{person.displayName}</span>
      </header>

      <form className="capture-form" noValidate onSubmit={submit}>
        {/* Group person selection */}
        <fieldset className="capture-group-fieldset">
          <legend>
            誰と話しましたか？
            <span className="capture-group-count" aria-live="polite">
              {selectedIds.length} 名選択中（最大 {MAX_OTHER_PERSONS} 名）
            </span>
          </legend>

          {/* Anchor person (always selected) */}
          <div className="capture-group-anchor">
            <span className="capture-group-chip">{person.displayName}</span>
          </div>

          {/* Additional selected people */}
          {additionalSelected.length > 0 && (
            <div className="capture-group-chips" aria-label="追加で選択した人">
              {additionalSelected.map((id) => {
                const found = searchResults?.items?.find(
                  (r) => r.person.personId === id,
                );
                const name = found?.person.displayName ?? id;
                return (
                  <button
                    className="capture-group-chip capture-group-chip--removable"
                    key={id}
                    onClick={() => togglePerson(id)}
                    type="button"
                    aria-label={`${name}を削除`}
                  >
                    {name} ×
                  </button>
                );
              })}
            </div>
          )}

          {/* Person search */}
          <label className="capture-group-search-label">
            <span className="sr-only">他の参加者を検索</span>
            <input
              className="capture-group-search"
              disabled={mutation.isPending}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="他の参加者を検索…"
              type="search"
              value={searchQuery}
            />
          </label>

          {searchResults && searchResults.items.length > 0 && (
            <ul className="capture-group-items" aria-label="検索結果">
              {searchResults.items
                .filter((r) => r.person.personId !== person.personId)
                .map((r) => {
                  const isSelected = selectedIds.includes(r.person.personId);
                  const isDisabled =
                    mutation.isPending || (atMax && !isSelected);
                  return (
                    <li key={r.person.personId}>
                      <label
                        className={`capture-group-result-item${isDisabled && !isSelected ? " capture-group-result-item--disabled" : ""}`}
                      >
                        <input
                          checked={isSelected}
                          disabled={isDisabled}
                          onChange={() => togglePerson(r.person.personId)}
                          type="checkbox"
                        />
                        <span className="capture-group-result-name">
                          {r.person.displayName}
                        </span>
                        {r.person.role && (
                          <span className="capture-group-result-role">
                            {r.person.role}
                          </span>
                        )}
                      </label>
                    </li>
                  );
                })}
            </ul>
          )}
          {searchQuery.length >= 1 &&
            searchResults?.items.filter(
              (r) => r.person.personId !== person.personId,
            ).length === 0 && (
              <p className="capture-group-empty">見つかりませんでした。</p>
            )}
        </fieldset>

        <fieldset
          aria-describedby={typeInvalid ? typeErrorId : undefined}
          aria-invalid={typeInvalid}
        >
          <legend>どんな接点でしたか？</legend>
          <div className="capture-options capture-type-options">
            {TYPE_OPTIONS.map((option) => (
              <label key={option.value}>
                <input
                  checked={type === option.value}
                  disabled={mutation.isPending}
                  name="interaction-type"
                  onChange={() => setType(option.value)}
                  type="radio"
                  value={option.value}
                />
                <span>{option.label}</span>
              </label>
            ))}
          </div>
          {typeInvalid ? (
            <p className="capture-field-error" id={typeErrorId}>
              接点の種類を選んでください。
            </p>
          ) : null}
        </fieldset>

        <fieldset
          aria-describedby={durationInvalid ? durationErrorId : undefined}
          aria-invalid={durationInvalid}
        >
          <legend>どのくらい話しましたか？</legend>
          <div className="capture-options capture-duration-options">
            {DURATION_OPTIONS.map((option) => (
              <label key={option.value}>
                <input
                  checked={duration === option.value}
                  disabled={mutation.isPending}
                  name="interaction-duration"
                  onChange={() => setDuration(option.value)}
                  type="radio"
                  value={option.value}
                />
                <span>{option.label}</span>
              </label>
            ))}
          </div>
          {durationInvalid ? (
            <p className="capture-field-error" id={durationErrorId}>
              時間の長さを選んでください。
            </p>
          ) : null}
        </fieldset>

        <fieldset className="capture-context-fieldset">
          <legend>
            この接点の文脈は？
            <span className="capture-context-optional">（任意）</span>
          </legend>
          <div className="capture-options capture-context-options">
            {CONTEXT_TAG_OPTIONS.map((option) => (
              <label key={option.value} className="capture-context-label">
                <input
                  checked={contextTag === option.value}
                  disabled={mutation.isPending}
                  name="context-tag"
                  onChange={() =>
                    setContextTag(
                      contextTag === option.value ? "" : option.value,
                    )
                  }
                  type="radio"
                  value={option.value}
                />
                <span>
                  <b>{option.label}</b>
                  <small>{option.desc}</small>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <label className="capture-business-context-label">
          <span>案件・目標メモ（任意）</span>
          <input
            className="capture-business-context-input"
            disabled={mutation.isPending}
            maxLength={200}
            onChange={(e) => setBusinessContextRef(e.target.value)}
            placeholder="例：〇〇プロジェクト向けに関係を深めたい"
            type="text"
            value={businessContextRef}
          />
          <small>
            記録した接点をどの案件・目標に紐づけるか（自分だけに見えます）
          </small>
        </label>

        <label
          aria-describedby={dateInvalid ? dateErrorId : undefined}
          className="capture-date"
        >
          <span>いつの接点ですか？</span>
          <input
            disabled={mutation.isPending}
            max={latestOccurredAt}
            min={earliestOccurredAt}
            onChange={(event) => setOccurredAt(event.target.value)}
            required
            type="datetime-local"
            value={occurredAt}
          />
          <small>現在時刻を入れています。必要なときだけ変更できます。</small>
        </label>
        {dateInvalid ? (
          <p className="capture-field-error" id={dateErrorId}>
            30日前から現在までの日時を指定してください。
          </p>
        ) : null}

        {mutation.isError ? (
          <p className="capture-submit-error" id={formErrorId} role="alert">
            保存できませんでした。入力内容を保ったまま、もう一度お試しください。
          </p>
        ) : null}

        <button
          aria-describedby={mutation.isError ? formErrorId : undefined}
          className="capture-save"
          disabled={mutation.isPending}
          type="submit"
        >
          {mutation.isPending ? "保存しています…" : "この接点を保存"}
        </button>
      </form>
    </div>
  );
}

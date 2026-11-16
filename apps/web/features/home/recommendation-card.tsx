"use client";

import Image from "next/image";

import type { RecommendationSchema } from "../../lib/api/generated";

const REASON_ICON: Record<string, string> = {
  BECOMING_DORMANT: "↩",
  STRONG_PAST_RELATIONSHIP: "★",
};

const CATEGORY_LABEL: Record<string, string> = {
  DISCOVER: "新しいつながり",
  KEEP_IN_TOUCH: "継続中のつながり",
  RECONNECT: "再接続のきっかけ",
};

function formatLastContact(isoDate: string | null | undefined): string {
  if (!isoDate) return "";
  const date = new Date(isoDate);
  const now = new Date();
  const days = Math.floor((now.getTime() - date.getTime()) / 86_400_000);
  if (days < 7) return `${days}日前`;
  if (days < 30) return `${Math.floor(days / 7)}週間前`;
  if (days < 365) return `${Math.floor(days / 30)}ヶ月前`;
  return `${Math.floor(days / 365)}年以上前`;
}

type RecommendationCardProps = {
  recommendation: RecommendationSchema;
  onSelect(personId: string): void;
};

export function RecommendationCard({
  recommendation,
  onSelect,
}: RecommendationCardProps) {
  const { person, reasonText, reasonCode, lastContactAt, category } =
    recommendation;
  const initials = person.displayName
    .split(/\s+/)
    .map((part) => part[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
  const lastContactLabel = formatLastContact(lastContactAt);

  return (
    <article className="rec-card">
      <button
        className="rec-card-inner"
        onClick={() => onSelect(person.personId)}
        type="button"
      >
        <div className="rec-avatar" aria-hidden="true">
          {person.avatarUrl ? (
            <Image alt="" height={40} src={person.avatarUrl} width={40} />
          ) : (
            <span>{initials}</span>
          )}
        </div>
        <div className="rec-body">
          <div className="rec-meta">
            <span className="rec-category">
              {REASON_ICON[reasonCode] ?? "◆"}{" "}
              {CATEGORY_LABEL[category] ?? category}
            </span>
            {lastContactLabel ? (
              <span className="rec-last-contact">{lastContactLabel}</span>
            ) : null}
          </div>
          <p className="rec-name">{person.displayName}</p>
          {person.role ? <p className="rec-role">{person.role}</p> : null}
          <p className="rec-reason">{reasonText}</p>
        </div>
        <span className="rec-action" aria-hidden="true">
          →
        </span>
      </button>
    </article>
  );
}

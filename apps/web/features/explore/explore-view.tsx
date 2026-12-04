"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useDeferredValue, useId, useState } from "react";

import { fetchSkills } from "../../lib/api/project-compatibility";
import { searchPeopleFiltered } from "../../lib/api/people";
import { AppRail } from "../shared/app-rail";
import { DiscoveryCategories } from "./discovery-categories";

export function ExploreView({
  initialOrganizationId = null,
}: {
  initialOrganizationId?: string | null;
}) {
  const nameInputId = useId();
  const skillSelectId = useId();

  const [query, setQuery] = useState("");
  const [skillId, setSkillId] = useState<string>("");
  const [organizationId, setOrganizationId] = useState<string | null>(
    initialOrganizationId,
  );

  const deferredQuery = useDeferredValue(query);
  const deferredSkillId = useDeferredValue(skillId);

  const { data: skillsData } = useQuery({
    queryKey: ["skills"],
    queryFn: ({ signal }) => fetchSkills(signal),
    staleTime: 10 * 60 * 1000,
  });

  const { data: results, isFetching } = useQuery({
    queryKey: [
      "people-explore",
      deferredQuery,
      deferredSkillId,
      organizationId,
    ],
    queryFn: ({ signal }) =>
      searchPeopleFiltered(
        deferredQuery,
        deferredSkillId || null,
        signal,
        organizationId,
      ),
    staleTime: 30_000,
  });

  const items = results?.items ?? [];
  const organizationName = items.find((i) => i.person.organization)?.person
    .organization?.name;

  return (
    <div className="app-shell">
      <AppRail />
      <main className="explore-page">
        <header className="explore-header">
          <p className="page-kicker">PEOPLE</p>
          <h1>メンバーを探す</h1>
        </header>

        <DiscoveryCategories />

        <div
          className="explore-filters"
          role="search"
          aria-label="メンバー検索フィルター"
        >
          <div className="explore-filter-group">
            <label className="explore-filter-label" htmlFor={nameInputId}>
              名前で検索
            </label>
            <input
              className="explore-filter-input"
              id={nameInputId}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="名前を入力…"
              type="search"
              value={query}
            />
          </div>

          <div className="explore-filter-group">
            <label className="explore-filter-label" htmlFor={skillSelectId}>
              スキルで絞り込む
            </label>
            <select
              className="explore-filter-select"
              id={skillSelectId}
              onChange={(e) => setSkillId(e.target.value)}
              value={skillId}
            >
              <option value="">すべてのスキル</option>
              {skillsData?.skills.map((s) => (
                <option key={s.skillId} value={s.skillId}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          {organizationId ? (
            <div className="explore-filter-group">
              <span className="explore-filter-label">本部で絞り込み中</span>
              <span className="explore-filter-chip">
                {organizationName ?? "選んだ本部"}
                <button
                  aria-label="本部の絞り込みを解除"
                  className="explore-filter-chip-clear"
                  onClick={() => setOrganizationId(null)}
                  type="button"
                >
                  ×
                </button>
              </span>
            </div>
          ) : null}
        </div>

        {results && (
          <p className="explore-results-meta" aria-live="polite">
            {isFetching ? "検索中…" : `${items.length} 件`}
          </p>
        )}

        {items.length > 0 ? (
          <ul className="explore-grid" aria-label="検索結果">
            {items.map(({ person }) => (
              <li key={person.personId}>
                <Link
                  className="explore-person-card"
                  href={`/people/${person.personId}`}
                >
                  <span className="explore-person-name">
                    {person.displayName}
                  </span>
                  {person.role && (
                    <span className="explore-person-role">{person.role}</span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        ) : results && !isFetching ? (
          <p className="explore-empty">
            {query || skillId || organizationId
              ? "条件に合うメンバーが見つかりませんでした。"
              : "名前やスキルで絞り込んでください。"}
          </p>
        ) : null}
      </main>
    </div>
  );
}

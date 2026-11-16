"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useDeferredValue, useId, useState } from "react";

import { fetchSkills } from "../../lib/api/project-compatibility";
import { searchPeopleFiltered } from "../../lib/api/people";
import { AppRail } from "../shared/app-rail";

export function ExploreView() {
  const nameInputId = useId();
  const skillSelectId = useId();

  const [query, setQuery] = useState("");
  const [skillId, setSkillId] = useState<string>("");

  const deferredQuery = useDeferredValue(query);
  const deferredSkillId = useDeferredValue(skillId);

  const { data: skillsData } = useQuery({
    queryKey: ["skills"],
    queryFn: ({ signal }) => fetchSkills(signal),
    staleTime: 10 * 60 * 1000,
  });

  const { data: results, isFetching } = useQuery({
    queryKey: ["people-explore", deferredQuery, deferredSkillId],
    queryFn: ({ signal }) =>
      searchPeopleFiltered(deferredQuery, deferredSkillId || null, signal),
    staleTime: 30_000,
  });

  const items = results?.items ?? [];

  return (
    <div className="app-shell">
      <AppRail />
      <main className="explore-page">
        <header className="explore-header">
          <p className="page-kicker">PEOPLE</p>
          <h1>メンバーを探す</h1>
        </header>

        <div className="explore-filters" role="search" aria-label="メンバー検索フィルター">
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
                  <span className="explore-person-name">{person.displayName}</span>
                  {person.role && (
                    <span className="explore-person-role">{person.role}</span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        ) : results && !isFetching ? (
          <p className="explore-empty">
            {query || skillId
              ? "条件に合うメンバーが見つかりませんでした。"
              : "名前やスキルで絞り込んでください。"}
          </p>
        ) : null}
      </main>
    </div>
  );
}

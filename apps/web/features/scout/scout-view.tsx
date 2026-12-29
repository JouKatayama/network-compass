"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { fetchAvailableSkills } from "../../lib/api/my-skills";
import { type ScoutPerson, fetchScoutResults } from "../../lib/api/scout";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import { scout as scoutT } from "../../lib/i18n/translations";
import { AppRail } from "../shared/app-rail";
import { useListboxKeys } from "../shared/use-listbox-keys";

function getInitials(name: string): string {
  return name
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function PersonCard({
  item,
  publicSkillsLabel,
}: {
  item: ScoutPerson;
  publicSkillsLabel: string;
}) {
  const { person, publicSkills } = item;
  const initials = getInitials(person.displayName);
  const href = `/people/${person.personId}`;

  return (
    <a className="scout-person-card" href={href}>
      <div
        aria-hidden="true"
        className="scout-person-avatar"
        style={
          person.avatarUrl
            ? { backgroundImage: `url(${person.avatarUrl})` }
            : undefined
        }
      >
        {!person.avatarUrl && <span>{initials}</span>}
      </div>
      <div className="scout-person-info">
        <p className="scout-person-name">{person.displayName}</p>
        <p className="scout-person-meta">
          {[person.role, person.organization?.name]
            .filter(Boolean)
            .join(" · ") || "—"}
        </p>
        {person.location && (
          <p className="scout-person-location">{person.location}</p>
        )}
        <div className="scout-skill-chips" aria-label={publicSkillsLabel}>
          {publicSkills.map((s) => (
            <span className="scout-skill-chip" key={s.skillId}>
              {s.name}
            </span>
          ))}
        </div>
      </div>
    </a>
  );
}

export function ScoutView() {
  const { locale } = useLocale();
  const t = useT();
  const [selectedSkillId, setSelectedSkillId] = useState<string>("");
  const [searchInput, setSearchInput] = useState("");
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [selectedSkillName, setSelectedSkillName] = useState<string>("");

  const { data: availableData } = useQuery({
    queryFn: ({ signal }) => fetchAvailableSkills(signal),
    queryKey: ["available-skills"],
    staleTime: 10 * 60 * 1000,
  });

  const {
    data: results,
    isError,
    isFetching,
    refetch,
  } = useQuery({
    enabled: !!selectedSkillId,
    queryFn: ({ signal }) => fetchScoutResults(selectedSkillId, signal),
    queryKey: ["scout", selectedSkillId],
    staleTime: 60 * 1000,
  });

  const filteredSkills = (availableData?.skills ?? []).filter((s) =>
    s.name.toLowerCase().includes(searchInput.toLowerCase()),
  );

  const shownSkills = filteredSkills.slice(0, 12);
  const keys = useListboxKeys({
    count: shownSkills.length,
    idPrefix: "scout-skill",
    onClose: () => setDropdownOpen(false),
    onOpen: () => setDropdownOpen(true),
    onPick: (i) => selectSkill(shownSkills[i]!.skillId, shownSkills[i]!.name),
    open: dropdownOpen,
  });

  function selectSkill(skillId: string, skillName: string) {
    setSelectedSkillId(skillId);
    setSelectedSkillName(skillName);
    setSearchInput(skillName);
    setDropdownOpen(false);
  }

  const resultCountText = results
    ? locale === "ja"
      ? `${results.items.length}人 が「${results.skillName}」を公開中`
      : `${results.items.length} member(s) have made "${results.skillName}" public`
    : "";

  const noResultsText = results
    ? locale === "ja"
      ? `「${results.skillName}」${t(scoutT.noResults)}`
      : `${t(scoutT.noResults).replace("No members have", `No members have made "${results.skillName}"`)}`
    : "";

  return (
    <div className="app-shell">
      <AppRail />
      <main className="scout-page">
        <header className="scout-header">
          <p className="page-kicker">{t(scoutT.kicker)}</p>
          <h1>{t(scoutT.heading)}</h1>
          <p className="scout-header-sub">{t(scoutT.subheading)}</p>
        </header>

        <div className="scout-search-area">
          <div className="skill-search-wrap">
            <input
              {...keys.inputProps}
              aria-label={t(scoutT.selectLabel)}
              className="skill-search-input scout-skill-input"
              onBlur={() => setTimeout(() => setDropdownOpen(false), 150)}
              onChange={(e) => {
                setSearchInput(e.target.value);
                setDropdownOpen(true);
                keys.reset();
                if (e.target.value !== selectedSkillName) {
                  setSelectedSkillId("");
                }
              }}
              onFocus={() => setDropdownOpen(true)}
              placeholder={t(scoutT.placeholder)}
              type="text"
              value={searchInput}
            />
            {dropdownOpen && filteredSkills.length > 0 && (
              <ul
                aria-label={t(scoutT.candidatesLabel)}
                className="skill-dropdown"
                id={keys.listId}
                role="listbox"
              >
                {shownSkills.map((s, i) => (
                  <li
                    aria-selected={keys.isMarked(i)}
                    id={keys.optionId(i)}
                    className="skill-dropdown-item"
                    key={s.skillId}
                    onMouseDown={() => selectSkill(s.skillId, s.name)}
                    role="option"
                  >
                    {s.name}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {isFetching && <p className="scout-loading">{t(scoutT.searching)}</p>}

        {!isFetching && isError ? (
          <div className="scout-error" role="alert">
            <p>{t(scoutT.loadFailed)}</p>
            <button onClick={() => void refetch()} type="button">
              {t(scoutT.retry)}
            </button>
          </div>
        ) : null}

        {!isFetching && !isError && results && (
          <section className="scout-results">
            {results.items.length === 0 ? (
              <p className="scout-empty">{noResultsText}</p>
            ) : (
              <>
                <p className="scout-result-count">{resultCountText}</p>
                <div className="scout-cards">
                  {results.items.map((item) => (
                    <PersonCard
                      item={item}
                      key={item.person.personId}
                      publicSkillsLabel={t(scoutT.publicSkillsLabel)}
                    />
                  ))}
                </div>
              </>
            )}
          </section>
        )}

        {!selectedSkillId && !isFetching && (
          <p className="scout-prompt">{t(scoutT.prompt)}</p>
        )}
      </main>
    </div>
  );
}

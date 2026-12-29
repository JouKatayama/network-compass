"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useId, useState } from "react";

import { fetchSkills } from "../../lib/api/project-compatibility";
import {
  fetchBusinessNetworkingCandidates,
  type BusinessNetworkingPerson,
} from "../../lib/api/business-networking";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import { connect as connectT } from "../../lib/i18n/translations";
import { AppRail } from "../shared/app-rail";

function getInitials(name: string): string {
  return name
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function CandidateCard({
  person,
  profileLinkLabel,
  recordLinkLabel,
}: {
  person: BusinessNetworkingPerson;
  profileLinkLabel: string;
  recordLinkLabel: string;
}) {
  const initials = getInitials(person.displayName);
  return (
    <li>
      <article className="connect-candidate-card">
        <div
          aria-hidden="true"
          className="connect-candidate-avatar"
          style={
            person.avatarUrl
              ? { backgroundImage: `url(${person.avatarUrl})` }
              : undefined
          }
        >
          {!person.avatarUrl && <span>{initials}</span>}
        </div>
        <div className="connect-candidate-body">
          <p className="connect-candidate-name">{person.displayName}</p>
          {person.role && (
            <p className="connect-candidate-role">
              {[person.role, person.organizationName]
                .filter(Boolean)
                .join(" · ")}
            </p>
          )}
          {person.skillNames.length > 0 && (
            <div className="connect-candidate-skills">
              {person.skillNames.slice(0, 4).map((s) => (
                <span className="connect-skill-chip" key={s}>
                  {s}
                </span>
              ))}
            </div>
          )}
          <p className="connect-candidate-reason">{person.reasonText}</p>
          <div className="connect-candidate-actions">
            <Link
              className="connect-profile-link"
              href={`/people/${person.personId}`}
            >
              {profileLinkLabel}
            </Link>
            <Link
              className="connect-record-link"
              href={`/network?focus=${person.personId}`}
              title={recordLinkLabel}
            >
              {recordLinkLabel}
            </Link>
          </div>
        </div>
      </article>
    </li>
  );
}

function TierSection({
  tier,
  persons,
  label,
  desc,
  profileLinkLabel,
  recordLinkLabel,
}: {
  tier: string;
  persons: BusinessNetworkingPerson[];
  label: string;
  desc: string;
  profileLinkLabel: string;
  recordLinkLabel: string;
}) {
  if (persons.length === 0) return null;
  return (
    <section
      aria-labelledby={`connect-tier-${tier}`}
      className="connect-tier-section"
    >
      <div className="connect-tier-header">
        <h2 className="connect-tier-heading" id={`connect-tier-${tier}`}>
          {label}
        </h2>
        <p className="connect-tier-desc">{desc}</p>
      </div>
      <ul className="connect-candidate-list" aria-label={label}>
        {persons.map((p) => (
          <CandidateCard
            key={p.personId}
            person={p}
            profileLinkLabel={profileLinkLabel}
            recordLinkLabel={recordLinkLabel}
          />
        ))}
      </ul>
    </section>
  );
}

export function ConnectView() {
  const skillSelectId = useId();
  const { locale } = useLocale();
  const t = useT();
  const [selectedSkillId, setSelectedSkillId] = useState<string>("");

  const { data: skillsData } = useQuery({
    queryKey: ["skills"],
    queryFn: ({ signal }) => fetchSkills(signal),
    staleTime: 10 * 60 * 1000,
  });

  const { data, isError, isFetching, refetch } = useQuery({
    queryKey: ["business-networking", selectedSkillId],
    queryFn: ({ signal }) =>
      fetchBusinessNetworkingCandidates(selectedSkillId, signal),
    enabled: !!selectedSkillId,
    staleTime: 2 * 60 * 1000,
  });

  const totalCandidates = data
    ? data.direct.length + data.intro.length + data.nurture.length
    : 0;

  const resultsMetaText = data
    ? locale === "ja"
      ? `「${data.skillName}」で ${totalCandidates} 人が見つかりました`
      : `Found ${totalCandidates} people for "${data.skillName}"`
    : "";

  const profileLinkLabel = t(connectT.profileLink);
  const recordLinkLabel = t(connectT.recordLink);

  return (
    <div className="app-shell">
      <AppRail />
      <main className="connect-page">
        <header className="connect-header">
          <p className="page-kicker">{t(connectT.kicker)}</p>
          <h1>{t(connectT.heading)}</h1>
          <p className="connect-header-desc">{t(connectT.desc)}</p>
        </header>

        <div className="connect-skill-picker">
          <label className="connect-skill-label" htmlFor={skillSelectId}>
            {t(connectT.skillLabel)}
          </label>
          <select
            className="connect-skill-select"
            id={skillSelectId}
            onChange={(e) => setSelectedSkillId(e.target.value)}
            value={selectedSkillId}
          >
            <option value="">{t(connectT.skillPlaceholder)}</option>
            {skillsData?.skills.map((s) => (
              <option key={s.skillId} value={s.skillId}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        {!selectedSkillId && (
          <p className="connect-empty">{t(connectT.empty)}</p>
        )}

        {selectedSkillId && isFetching && (
          <div
            aria-busy="true"
            aria-label={t(connectT.loadingLabel)}
            className="connect-loading"
          >
            <div className="loading-orbit">
              <span />
              <span />
              <span />
              <span />
            </div>
            <p>{t(connectT.loading)}</p>
          </div>
        )}

        {selectedSkillId && !isFetching && isError ? (
          <div className="connect-error" role="alert">
            <p>{t(connectT.loadFailed)}</p>
            <button onClick={() => void refetch()} type="button">
              {t(connectT.retry)}
            </button>
          </div>
        ) : null}

        {data && !isFetching && !isError && (
          <>
            <p className="connect-results-meta" aria-live="polite">
              {resultsMetaText}
            </p>

            {totalCandidates === 0 ? (
              <p className="connect-empty">{t(connectT.noResults)}</p>
            ) : (
              <div className="connect-tiers">
                <TierSection
                  tier="direct"
                  persons={data.direct}
                  label={t(connectT.directLabel)}
                  desc={t(connectT.directDesc)}
                  profileLinkLabel={profileLinkLabel}
                  recordLinkLabel={recordLinkLabel}
                />
                <TierSection
                  tier="intro"
                  persons={data.intro}
                  label={t(connectT.introLabel)}
                  desc={t(connectT.introDesc)}
                  profileLinkLabel={profileLinkLabel}
                  recordLinkLabel={recordLinkLabel}
                />
                <TierSection
                  tier="nurture"
                  persons={data.nurture}
                  label={t(connectT.nurtureLabel)}
                  desc={t(connectT.nurtureDesc)}
                  profileLinkLabel={profileLinkLabel}
                  recordLinkLabel={recordLinkLabel}
                />
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

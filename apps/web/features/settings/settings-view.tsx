"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { fetchMe } from "../../lib/api/me";
import {
  addMySkill,
  fetchAvailableSkills,
  fetchMySkills,
  removeMySkill,
  toggleMySkillVisibility,
} from "../../lib/api/my-skills";
import {
  fetchProfileViews,
  setProfileViewSharing,
} from "../../lib/api/profile-views";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import {
  privacy as privacyT,
  settings as settingsT,
} from "../../lib/i18n/translations";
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

function formatRelative(isoString: string, locale: "ja" | "en"): string {
  const diff = Date.now() - new Date(isoString).getTime();
  const days = Math.floor(diff / 86400000);
  if (days === 0) return locale === "ja" ? "今日" : "Today";
  if (days === 1) return locale === "ja" ? "昨日" : "Yesterday";
  if (days < 7) return locale === "ja" ? `${days}日前` : `${days}d ago`;
  if (days < 30) {
    const weeks = Math.floor(days / 7);
    return locale === "ja" ? `${weeks}週間前` : `${weeks}wk ago`;
  }
  const months = Math.floor(days / 30);
  return locale === "ja" ? `${months}ヶ月前` : `${months}mo ago`;
}

export function SettingsView() {
  const queryClient = useQueryClient();
  const { locale } = useLocale();
  const t = useT();
  const [skillSearch, setSkillSearch] = useState("");
  const [dropdownOpen, setDropdownOpen] = useState(false);

  const { data: me } = useQuery({
    queryFn: ({ signal }) => fetchMe(signal),
    queryKey: ["me"],
    staleTime: 5 * 60 * 1000,
  });

  const { data: mySkillsData } = useQuery({
    queryFn: ({ signal }) => fetchMySkills(signal),
    queryKey: ["my-skills"],
  });

  const { data: availableData } = useQuery({
    queryFn: ({ signal }) => fetchAvailableSkills(signal),
    queryKey: ["available-skills"],
    staleTime: 10 * 60 * 1000,
  });

  const { data: profileViewsData } = useQuery({
    queryFn: ({ signal }) => fetchProfileViews(signal),
    queryKey: ["profile-views"],
    staleTime: 5 * 60 * 1000,
  });

  const {
    mutate: changeSharing,
    isPending: isChangingSharing,
    isError: sharingFailed,
  } = useMutation({
    mutationFn: (enabled: boolean) => setProfileViewSharing(enabled),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["profile-views"] });
    },
  });

  const mySkillIds = new Set(
    (mySkillsData?.skills ?? []).map((s) => s.skillId),
  );

  const filteredAvailable = (availableData?.skills ?? []).filter(
    (s) =>
      !mySkillIds.has(s.skillId) &&
      s.name.toLowerCase().includes(skillSearch.toLowerCase()),
  );

  const { mutate: addSkill, isPending: isAdding } = useMutation({
    mutationFn: (skillId: string) => addMySkill(skillId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-skills"] });
      void queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      setSkillSearch("");
      setDropdownOpen(false);
    },
  });

  const addable = filteredAvailable.slice(0, 12);
  const keys = useListboxKeys({
    count: addable.length,
    idPrefix: "settings-skill",
    onClose: () => setDropdownOpen(false),
    onOpen: () => setDropdownOpen(true),
    onPick: (i) => addSkill(addable[i]!.skillId),
    open: dropdownOpen,
  });

  const { mutate: removeSkill, isPending: isRemoving } = useMutation({
    mutationFn: (skillId: string) => removeMySkill(skillId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-skills"] });
      void queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      void queryClient.invalidateQueries({ queryKey: ["scout"] });
    },
  });

  const { mutate: toggleVisibility } = useMutation({
    mutationFn: ({
      skillId,
      isPublic,
    }: {
      skillId: string;
      isPublic: boolean;
    }) => toggleMySkillVisibility(skillId, isPublic),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-skills"] });
      void queryClient.invalidateQueries({ queryKey: ["scout"] });
    },
  });

  const initials = me ? getInitials(me.displayName) : "";

  const windowLabel = profileViewsData
    ? locale === "ja"
      ? `過去${profileViewsData.windowDays}日間`
      : `Past ${profileViewsData.windowDays} days`
    : "";

  return (
    <div className="app-shell">
      <AppRail />
      <main className="settings-page">
        <header className="settings-header">
          <p className="page-kicker">{t(settingsT.kicker)}</p>
          <h1>{t(settingsT.pageHeading)}</h1>
          <p className="settings-header-sub">{t(settingsT.subtitle)}</p>
          <a className="privacy-link" href="/settings/privacy">
            {t(privacyT.toPrivacy)}
          </a>
        </header>

        {/* Profile card */}
        <section aria-labelledby="profile-heading" className="settings-section">
          <h2 className="settings-section-heading" id="profile-heading">
            {t(settingsT.profileSection)}
          </h2>
          <div className="profile-card">
            <div
              aria-hidden="true"
              className="profile-card-avatar"
              style={
                me?.avatarUrl
                  ? { backgroundImage: `url(${me.avatarUrl})` }
                  : undefined
              }
            >
              {!me?.avatarUrl && <span>{initials || "—"}</span>}
            </div>
            <div className="profile-card-info">
              <p className="profile-card-name">{me?.displayName ?? "—"}</p>
              <p className="profile-card-role">
                {[me?.role, me?.organization?.name]
                  .filter(Boolean)
                  .join(" · ") || "—"}
              </p>
              {me?.location && (
                <p className="profile-card-location">{me.location}</p>
              )}
            </div>
          </div>
        </section>

        {/* Skills section */}
        <section aria-labelledby="skills-heading" className="settings-section">
          <h2 className="settings-section-heading" id="skills-heading">
            {t(settingsT.skillsSectionFull)}
          </h2>
          <p className="settings-section-desc">{t(settingsT.skillsDesc)}</p>

          {/* Current skills */}
          <div
            aria-label={t(settingsT.skillsListLabel)}
            className="skill-chips-container"
            role="list"
          >
            {(mySkillsData?.skills ?? []).length === 0 ? (
              <p className="skill-chips-empty">{t(settingsT.noSkills)}</p>
            ) : (
              (mySkillsData?.skills ?? []).map((skill) => (
                <div
                  className="skill-chip-item"
                  key={skill.skillId}
                  role="listitem"
                >
                  <span className="skill-chip-name">{skill.name}</span>
                  <button
                    aria-label={
                      skill.isPublic
                        ? locale === "ja"
                          ? `${skill.name}を非公開にする`
                          : `Make ${skill.name} private`
                        : locale === "ja"
                          ? `${skill.name}を公開する`
                          : `Make ${skill.name} public`
                    }
                    className={`skill-chip-visibility${skill.isPublic ? " is-public" : ""}`}
                    onClick={() =>
                      toggleVisibility({
                        skillId: skill.skillId,
                        isPublic: !skill.isPublic,
                      })
                    }
                    title={
                      skill.isPublic
                        ? t(settingsT.makePublicTitle)
                        : t(settingsT.makePrivateTitle)
                    }
                    type="button"
                  >
                    {skill.isPublic
                      ? t(settingsT.makePublic)
                      : t(settingsT.makePrivate)}
                  </button>
                  <button
                    aria-label={
                      locale === "ja"
                        ? `${skill.name}を削除`
                        : `Remove ${skill.name}`
                    }
                    className="skill-chip-remove"
                    disabled={isRemoving}
                    onClick={() => removeSkill(skill.skillId)}
                    type="button"
                  >
                    ×
                  </button>
                </div>
              ))
            )}
          </div>

          {/* Add skill */}
          <div className="skill-add-area">
            <div className="skill-search-wrap">
              <input
                {...keys.inputProps}
                aria-label={t(settingsT.addSkillSearch)}
                className="skill-search-input"
                disabled={isAdding}
                onBlur={() => setTimeout(() => setDropdownOpen(false), 150)}
                onChange={(e) => {
                  setSkillSearch(e.target.value);
                  setDropdownOpen(true);
                  keys.reset();
                }}
                onFocus={() => setDropdownOpen(true)}
                placeholder={t(settingsT.addSkillSearch)}
                type="text"
                value={skillSearch}
              />
              {dropdownOpen && filteredAvailable.length > 0 && (
                <ul
                  aria-label={t(settingsT.addableSkillsLabel)}
                  className="skill-dropdown"
                  id={keys.listId}
                  role="listbox"
                >
                  {addable.map((s, i) => (
                    <li
                      aria-selected={keys.isMarked(i)}
                      id={keys.optionId(i)}
                      className="skill-dropdown-item"
                      key={s.skillId}
                      onMouseDown={() => addSkill(s.skillId)}
                      role="option"
                    >
                      {s.name}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <p className="skill-add-hint">{t(settingsT.addHint)}</p>
          </div>
        </section>

        {/* Profile views section */}
        <section
          aria-labelledby="profile-views-heading"
          className="settings-section"
        >
          <h2 className="settings-section-heading" id="profile-views-heading">
            {t(settingsT.profileViewsSection)}
            {profileViewsData && (
              <span className="settings-window-label">{windowLabel}</span>
            )}
          </h2>
          <p className="settings-section-desc">
            {t(settingsT.profileViewsDesc)}
          </p>
          <div className="profile-views-sharing">
            <label>
              <input
                checked={profileViewsData?.sharingEnabled ?? false}
                disabled={isChangingSharing || profileViewsData === undefined}
                onChange={(event) => changeSharing(event.target.checked)}
                type="checkbox"
              />{" "}
              {t(settingsT.profileViewsSharingLabel)}
            </label>
            <p className="settings-section-desc">
              {t(settingsT.profileViewsSharingDesc)}
            </p>
            <p className="settings-section-desc">
              {t(settingsT.profileViewsSharingStopNote)}
            </p>
            {sharingFailed ? (
              <p className="settings-section-desc" role="alert">
                {t(settingsT.profileViewsSharingError)}
              </p>
            ) : null}
          </div>
          {profileViewsData && !profileViewsData.sharingEnabled ? (
            <p className="profile-views-empty">
              {t(settingsT.profileViewsOffNote)}
            </p>
          ) : null}
          {profileViewsData?.sharingEnabled ? (
            <div className="profile-views-list" role="list">
              {(profileViewsData?.viewers ?? []).length === 0 ? (
                <p className="profile-views-empty">
                  {t(settingsT.noViewsHistory)}
                </p>
              ) : (
                (profileViewsData?.viewers ?? []).map((entry, i) => {
                  const { viewer, viewedAt } = entry;
                  const initials2 = getInitials(viewer.displayName);
                  return (
                    <div
                      className="profile-view-item"
                      key={`${viewer.personId}-${i}`}
                      role="listitem"
                    >
                      <a
                        className="profile-view-person-link"
                        href={`/people/${viewer.personId}`}
                      >
                        <div
                          aria-hidden="true"
                          className="profile-view-avatar"
                          style={
                            viewer.avatarUrl
                              ? { backgroundImage: `url(${viewer.avatarUrl})` }
                              : undefined
                          }
                        >
                          {!viewer.avatarUrl && <span>{initials2}</span>}
                        </div>
                        <div className="profile-view-info">
                          <p className="profile-view-name">
                            {viewer.displayName}
                          </p>
                          <p className="profile-view-meta">
                            {[viewer.role, viewer.organization?.name]
                              .filter(Boolean)
                              .join(" · ") || "—"}
                          </p>
                        </div>
                      </a>
                      <span className="profile-view-time">
                        {formatRelative(viewedAt, locale)}
                      </span>
                    </div>
                  );
                })
              )}
            </div>
          ) : null}
        </section>

        {/* Privacy note */}
        <div className="settings-privacy-note" role="note">
          <svg
            aria-hidden="true"
            fill="none"
            height="14"
            viewBox="0 0 24 24"
            width="14"
          >
            <path
              d="M6 10V8a6 6 0 0 1 12 0v2m-13 0h14v11H5V10Z"
              stroke="currentColor"
              strokeWidth="1.5"
            />
            <path d="M12 14v3" stroke="currentColor" strokeWidth="1.5" />
          </svg>
          {t(settingsT.privacyNote)}
        </div>
      </main>
    </div>
  );
}

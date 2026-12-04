"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import { fetchMySkills } from "../../lib/api/my-skills";
import {
  fetchProfileViews,
  setProfileViewSharing,
} from "../../lib/api/profile-views";
import { fetchTciFeatures } from "../../lib/api/tci";
import { useT } from "../../lib/i18n/locale-context";
import { privacy as p } from "../../lib/i18n/translations";
import { AppRail } from "../shared/app-rail";

function Row({
  children,
  id,
  state,
  title,
  until,
  who,
  why,
}: {
  children?: ReactNode;
  id: string;
  state: ReactNode;
  title: string;
  until: string;
  who: string;
  why: string;
}) {
  const t = useT();
  return (
    <li
      aria-labelledby={`privacy-${id}`}
      className="privacy-row"
      data-testid="privacy-row"
    >
      <h2 id={`privacy-${id}`}>{title}</h2>
      <dl className="privacy-facts">
        <div>
          <dt>{t(p.whoLabel)}</dt>
          <dd>{who}</dd>
        </div>
        <div>
          <dt>{t(p.whyLabel)}</dt>
          <dd>{why}</dd>
        </div>
        <div>
          <dt>{t(p.untilLabel)}</dt>
          <dd>{until}</dd>
        </div>
        <div>
          <dt>{t(p.stateLabel)}</dt>
          <dd className="privacy-state" data-testid={`privacy-state-${id}`}>
            {state}
          </dd>
        </div>
      </dl>
      {children}
    </li>
  );
}

function SkillsRow() {
  const t = useT();
  const skills = useQuery({
    queryFn: ({ signal }) => fetchMySkills(signal),
    queryKey: ["my-skills"],
  });
  let state: ReactNode = t(p.loading);
  if (skills.isError)
    state = (
      <>
        <span role="alert">{t(p.loadFailed)}</span>{" "}
        <button onClick={() => void skills.refetch()} type="button">
          {t(p.retry)}
        </button>
      </>
    );
  else if (skills.data) {
    const all = skills.data.skills;
    const open = all.filter((s) => s.isPublic).length;
    state = all.length
      ? t(p.skillsCount)
          .replace("{n}", String(open))
          .replace("{m}", String(all.length - open))
      : t(p.skillsNone);
  }
  return (
    <Row
      id="skills"
      state={state}
      title={t(p.skillsTitle)}
      until={t(p.skillsUntil)}
      who={t(p.skillsWho)}
      why={t(p.skillsWhy)}
    >
      <a className="privacy-link" href="/settings#skills-heading">
        {t(p.skillsChange)}
      </a>
    </Row>
  );
}

function ViewsRow() {
  const t = useT();
  const client = useQueryClient();
  const [asking, setAsking] = useState(false);
  const views = useQuery({
    queryFn: ({ signal }) => fetchProfileViews(signal),
    queryKey: ["profile-views"],
    staleTime: 5 * 60 * 1000,
  });
  const change = useMutation({
    mutationFn: (enabled: boolean) => setProfileViewSharing(enabled),
    onSuccess: () => client.invalidateQueries({ queryKey: ["profile-views"] }),
  });
  const known = views.data !== undefined;
  const on = views.data?.sharingEnabled === true;
  let state: ReactNode = t(p.loading);
  if (views.isError)
    state = (
      <>
        <span role="alert">{t(p.loadFailed)}</span>{" "}
        <button onClick={() => void views.refetch()} type="button">
          {t(p.retry)}
        </button>
      </>
    );
  else if (known) state = on ? t(p.viewsOn) : t(p.viewsOff);
  return (
    <Row
      id="views"
      state={state}
      title={t(p.viewsTitle)}
      until={t(p.viewsUntil)}
      who={t(p.viewsWho)}
      why={t(p.viewsWhy)}
    >
      {known && !on ? (
        <button
          disabled={change.isPending}
          onClick={() => change.mutate(true)}
          type="button"
        >
          {t(p.viewsAgree)}
        </button>
      ) : null}
      {known && on && !asking ? (
        <button
          disabled={change.isPending}
          onClick={() => setAsking(true)}
          type="button"
        >
          {t(p.viewsWithdraw)}
        </button>
      ) : null}
      {known && on && asking ? (
        <div
          aria-label={t(p.viewsWithdraw)}
          className="privacy-confirm"
          role="group"
        >
          <p>{t(p.viewsConfirm)}</p>
          <button
            disabled={change.isPending}
            onClick={() => {
              change.mutate(false);
              setAsking(false);
            }}
            type="button"
          >
            {t(p.viewsConfirmYes)}
          </button>{" "}
          <button onClick={() => setAsking(false)} type="button">
            {t(p.viewsConfirmNo)}
          </button>
        </div>
      ) : null}
      {change.isError ? (
        <p className="privacy-error" role="alert">
          {t(p.viewsFailed)}
        </p>
      ) : null}
    </Row>
  );
}

function TciRow() {
  const t = useT();
  const features = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["tci-features"],
    staleTime: Infinity,
  });
  if (!features.data?.tci) return null;
  return (
    <Row
      id="tci"
      state={t(p.tciState)}
      title={t(p.tciTitle)}
      until={t(p.tciUntil)}
      who={t(p.tciWho)}
      why={t(p.tciWhy)}
    >
      <a className="privacy-link" href="/tci">
        {t(p.tciOpen)}
      </a>
    </Row>
  );
}

export function PrivacyView() {
  const t = useT();
  return (
    <div className="app-shell">
      <AppRail />
      <main className="privacy-page">
        <header className="privacy-header">
          <p className="page-kicker">{t(p.kicker)}</p>
          <h1>{t(p.heading)}</h1>
          <p className="privacy-intro">{t(p.intro)}</p>
          <a className="privacy-link" href="/settings">
            {t(p.back)}
          </a>
        </header>
        <ul className="privacy-list">
          <SkillsRow />
          <ViewsRow />
          <TciRow />
        </ul>
        <section aria-labelledby="privacy-absent" className="privacy-absent">
          <h2 id="privacy-absent">{t(p.absentTitle)}</h2>
          <ul>
            {p.absent.map((line) => (
              <li key={line.en}>{t(line)}</li>
            ))}
          </ul>
        </section>
      </main>
    </div>
  );
}

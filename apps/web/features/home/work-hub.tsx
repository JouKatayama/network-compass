"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import {
  useReducer,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import {
  fetchDfiFeatures,
  fetchRequests,
  getDfiActor,
  getDfiRole,
  subscribeDfiIdentity,
} from "../../lib/api/dfi";
import {
  fetchTciBrief,
  fetchTciFeatures,
  fetchTciProjects,
  getTciActor,
  subscribeTciIdentity,
} from "../../lib/api/tci";
import { useLocale, useT } from "../../lib/i18n/locale-context";
import { workHub } from "../../lib/i18n/translations";
import {
  dismissAction,
  dismissedActionIds,
  restoreAction,
} from "../../lib/next-action-dismissals";
import {
  blockLines,
  decisionActions,
  decisionCounts,
  orderActions,
  readingActions,
  type NextAction,
} from "./work-hub-model";

const SHOWN_ACTIONS = 5;

type Status = "disabled" | "loading" | "error" | "empty" | "ready";

function HubCard(props: {
  id: string;
  title: string;
  status: Status;
  message?: string;
  onRetry?: () => void;
  className?: string;
  headerExtra?: ReactNode;
  footer?: ReactNode;
  children?: ReactNode;
}) {
  const t = useT();
  const { id, status } = props;
  return (
    <section
      aria-labelledby={`${id}-heading`}
      className={`hub-card ${props.className ?? ""}`.trim()}
      data-status={status}
      data-testid={id}
    >
      <div className="hub-card-header">
        <h3 className="hub-card-heading" id={`${id}-heading`}>
          {props.title}
        </h3>
        {props.headerExtra}
      </div>
      {status === "loading" ? (
        <p className="hub-card-note" role="status">
          {t(workHub.loading)}
        </p>
      ) : null}
      {status === "error" ? (
        <>
          <p className="hub-card-error" role="alert">
            {props.message}
          </p>
          {props.onRetry ? (
            <button
              className="hub-card-retry"
              onClick={props.onRetry}
              type="button"
            >
              {t(workHub.retry)}
            </button>
          ) : null}
        </>
      ) : null}
      {status === "disabled" || status === "empty" ? (
        <p className="hub-card-note">{props.message}</p>
      ) : null}
      {status === "ready" ? props.children : null}
      {props.footer}
    </section>
  );
}

function useDueFormat() {
  const { locale } = useLocale();
  return (iso: string) => {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "—";
    return new Intl.DateTimeFormat(locale === "ja" ? "ja-JP" : "en-US", {
      day: "numeric",
      month: "numeric",
      timeZone: "Asia/Tokyo",
    }).format(date);
  };
}

/**
 * The top of the home screen. Each card asks for its own information and shows its own loading,
 * error, empty or switched-off state, so one slow or failing source never takes the others down.
 * Nothing is stored for the hub; the only thing remembered is, in this browser, what was set aside.
 */
export function WorkHub() {
  const t = useT();
  const formatDue = useDueFormat();
  const [chosen, setChosen] = useState<string | null>(null);
  const [setAside, setSetAside] = useState<readonly string[]>([]);
  const [, refresh] = useReducer((n: number) => n + 1, 0);

  const tciActor = useSyncExternalStore(
    subscribeTciIdentity,
    getTciActor,
    () => "",
  );
  const dfiWho = useSyncExternalStore(
    subscribeDfiIdentity,
    () => `${getDfiRole()}|${getDfiActor()}`,
    () => "",
  );

  // The same keys as the navigation uses, so the answer is shared and asked once.
  const tciFeature = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["features", "tci"],
    staleTime: 5 * 60 * 1000,
  });
  const dfiFeature = useQuery({
    queryFn: ({ signal }) => fetchDfiFeatures(signal),
    queryKey: ["features", "dfi"],
    staleTime: 5 * 60 * 1000,
  });
  const tciOn = tciFeature.data?.tci === true;
  const dfiOn = dfiFeature.data?.dfi === true;

  const projects = useQuery({
    enabled: tciOn && tciActor !== "",
    queryFn: ({ signal }) => fetchTciProjects(signal),
    queryKey: ["work-hub", "tci-projects", tciActor],
  });
  const projectList = projects.data?.projects ?? [];
  const projectId =
    projectList.find((p) => p.projectId === chosen)?.projectId ??
    projectList[0]?.projectId ??
    null;

  const brief = useQuery({
    enabled: tciOn && tciActor !== "" && projectId !== null,
    queryFn: ({ signal }) => fetchTciBrief(projectId as string, signal),
    queryKey: ["work-hub", "tci-brief", tciActor, projectId],
  });

  const requests = useQuery({
    enabled: dfiOn && dfiWho !== "",
    queryFn: ({ signal }) => fetchRequests(signal),
    queryKey: ["work-hub", "dfi-requests", dfiWho],
  });

  const tciChecking = tciFeature.isLoading;
  const dfiChecking = dfiFeature.isLoading;

  let contextStatus: Status;
  if (tciChecking) contextStatus = "loading";
  else if (!tciOn) contextStatus = "disabled";
  else if (tciActor === "") contextStatus = "loading";
  else if (projects.isError) contextStatus = "error";
  else if (projects.isLoading) contextStatus = "loading";
  else if (projectList.length === 0) contextStatus = "empty";
  else if (brief.isError) contextStatus = "error";
  else if (brief.isLoading || !brief.data) contextStatus = "loading";
  else contextStatus = "ready";

  let decisionStatus: Status;
  if (dfiChecking) decisionStatus = "loading";
  else if (!dfiOn) decisionStatus = "disabled";
  else if (dfiWho === "") decisionStatus = "loading";
  else if (requests.isError) decisionStatus = "error";
  else if (requests.isLoading || !requests.data) decisionStatus = "loading";
  else decisionStatus = "ready";

  const retryContext = () => {
    if (projects.isError) void projects.refetch();
    else void brief.refetch();
  };

  const briefData = contextStatus === "ready" ? (brief.data ?? null) : null;
  const requestData = decisionStatus === "ready" ? (requests.data ?? []) : [];

  const all = orderActions([
    ...decisionActions(requestData, projectId),
    ...readingActions(briefData),
  ]);
  const hidden = dismissedActionIds();
  const isSetAside = (id: string) => hidden.has(id) || setAside.includes(id);
  const waiting = all.filter((a) => !isSetAside(a.id));
  const putAside = all.filter((a) => isSetAside(a.id));
  const shown = waiting.slice(0, SHOWN_ACTIONS);

  const actionsLoading =
    contextStatus === "loading" || decisionStatus === "loading";
  const actionsPartial =
    contextStatus === "error" || decisionStatus === "error";
  let actionsStatus: Status;
  if (contextStatus === "disabled" && decisionStatus === "disabled") {
    actionsStatus = "disabled";
  } else if (actionsLoading && all.length === 0) {
    actionsStatus = "loading";
  } else if (actionsPartial && all.length === 0) {
    actionsStatus = "error";
  } else if (waiting.length === 0 && putAside.length === 0) {
    actionsStatus = "empty";
  } else {
    actionsStatus = "ready";
  }

  const counts = decisionCounts(requestData, projectId);
  const mustRead = briefData?.blocks.find((b) => b.kind === "must_read");
  const goal = blockLines(briefData, "goal_and_context");
  const role = blockLines(briefData, "my_assignments");
  const goalBlock = briefData?.blocks.find(
    (b) => b.kind === "goal_and_context",
  );
  const roleBlock = briefData?.blocks.find((b) => b.kind === "my_assignments");

  const reasonText = (a: NextAction) =>
    a.reason === "review_waiting"
      ? t(workHub.reasonReview)
      : a.reason === "needs_information"
        ? t(workHub.reasonInfo)
        : a.reason === "draft"
          ? t(workHub.reasonDraft)
          : t(workHub.reasonMustRead);

  const set = (id: string) => {
    dismissAction(id);
    setSetAside((ids) => [...ids, id]);
  };
  const restore = (id: string) => {
    restoreAction(id);
    setSetAside((ids) => ids.filter((x) => x !== id));
    refresh();
  };

  return (
    <section aria-labelledby="work-hub-heading" className="work-hub">
      <header className="work-hub-header">
        <div>
          <h2 id="work-hub-heading">{t(workHub.heading)}</h2>
          <p className="work-hub-subtitle">{t(workHub.subtitle)}</p>
        </div>
        {projectList.length > 1 ? (
          <label className="work-hub-project">
            <span>{t(workHub.project)}</span>
            <select
              onChange={(event) => setChosen(event.target.value)}
              value={projectId ?? ""}
            >
              {projectList.map((p) => (
                <option key={p.projectId} value={p.projectId}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </header>

      <div className="work-hub-grid">
        <HubCard
          className="hub-card--mission"
          id="hub-mission"
          message={
            contextStatus === "error"
              ? t(workHub.missionError)
              : contextStatus === "disabled"
                ? t(workHub.missionDisabled)
                : t(workHub.missionNone)
          }
          onRetry={retryContext}
          status={contextStatus}
          title={t(workHub.missionTitle)}
        >
          {briefData ? (
            <>
              <p className="hub-project-name">{briefData.projectName}</p>
              {goal && goal.length > 0 ? (
                <ul className="hub-lines">
                  {goal.slice(0, 2).map((line) => (
                    <li key={line.text}>
                      {line.text}
                      <small>
                        {t(workHub.missionSource)}: {line.source}
                      </small>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="hub-unconfirmed">
                  {goalBlock?.note ?? t(workHub.unconfirmed)}
                </p>
              )}
              <p className="hub-subheading">{t(workHub.missionRole)}</p>
              {role && role.length > 0 ? (
                <ul className="hub-lines">
                  {role.slice(0, 3).map((line) => (
                    <li key={line.text}>
                      {line.text}
                      <small>
                        {t(workHub.missionSource)}: {line.source}
                      </small>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="hub-unconfirmed">
                  {roleBlock?.note ?? t(workHub.unconfirmed)}
                </p>
              )}
            </>
          ) : null}
        </HubCard>

        <HubCard
          className="hub-card--actions"
          id="hub-actions"
          message={
            actionsStatus === "disabled"
              ? t(workHub.actionsDisabled)
              : actionsStatus === "error"
                ? t(workHub.actionsPartial)
                : t(workHub.actionsNone)
          }
          onRetry={() => {
            if (contextStatus === "error") retryContext();
            if (decisionStatus === "error") void requests.refetch();
          }}
          status={actionsStatus}
          title={t(workHub.actionsTitle)}
        >
          <p className="hub-card-note">{t(workHub.actionsHint)}</p>
          {actionsPartial ? (
            <p className="hub-card-error" role="alert">
              {t(workHub.actionsPartial)}
            </p>
          ) : null}
          {actionsLoading ? (
            <p className="hub-card-note" role="status">
              {t(workHub.actionsStillLoading)}
            </p>
          ) : null}
          {shown.length === 0 ? (
            <p className="hub-card-note">{t(workHub.actionsNone)}</p>
          ) : (
            <ul className="hub-actions">
              {shown.map((a) => (
                <li className="hub-action" key={a.id}>
                  <div className="hub-action-main">
                    <span className="hub-pill">
                      {a.kind === "decision"
                        ? t(workHub.kindDecision)
                        : t(workHub.kindReading)}
                    </span>
                    {a.overdue ? (
                      <span className="hub-pill hub-pill--alert">
                        {t(workHub.overdue)}
                      </span>
                    ) : null}
                    <Link className="hub-action-label" href={a.href}>
                      {a.label}
                    </Link>
                    <small className="hub-action-reason">
                      {reasonText(a)}
                      {a.due ? ` ・ ${t(workHub.due)} ${formatDue(a.due)}` : ""}
                      {a.source
                        ? ` ・ ${t(workHub.missionSource)}: ${a.source}`
                        : ""}
                    </small>
                  </div>
                  <button
                    aria-label={`${t(workHub.dismiss)}: ${a.label}`}
                    className="hub-dismiss"
                    onClick={() => set(a.id)}
                    type="button"
                  >
                    {t(workHub.dismiss)}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {waiting.length > shown.length ? (
            <p className="hub-card-note">
              {t(workHub.actionsMore)} ({waiting.length - shown.length})
            </p>
          ) : null}
          {putAside.length > 0 ? (
            <details className="hub-set-aside">
              <summary>
                {t(workHub.dismissedCount)}（{putAside.length}）
              </summary>
              <p className="hub-card-note">{t(workHub.dismissedNote)}</p>
              <ul className="hub-actions">
                {putAside.map((a) => (
                  <li className="hub-action" key={a.id}>
                    <span className="hub-action-label">{a.label}</span>
                    <button
                      aria-label={`${t(workHub.restore)}: ${a.label}`}
                      className="hub-dismiss"
                      onClick={() => restore(a.id)}
                      type="button"
                    >
                      {t(workHub.restore)}
                    </button>
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </HubCard>

        <HubCard
          footer={
            contextStatus === "ready" ? (
              <Link className="hub-card-link" href="/tci">
                {t(workHub.contextOpen)} →
              </Link>
            ) : null
          }
          id="hub-context"
          message={
            contextStatus === "error"
              ? t(workHub.missionError)
              : contextStatus === "disabled"
                ? t(workHub.missionDisabled)
                : t(workHub.missionNone)
          }
          onRetry={retryContext}
          status={contextStatus}
          title={t(workHub.contextTitle)}
        >
          <dl className="hub-counts">
            <div>
              <dt>{t(workHub.contextMustRead)}</dt>
              <dd>
                {mustRead && !mustRead.unknown
                  ? mustRead.items.length
                  : t(workHub.unconfirmed)}
              </dd>
            </div>
            <div>
              <dt>{t(workHub.contextUnconfirmed)}</dt>
              <dd>{briefData?.unknownFields.length ?? 0}</dd>
            </div>
          </dl>
        </HubCard>

        <HubCard
          footer={
            decisionStatus === "ready" ? (
              <Link className="hub-card-link" href="/dfi">
                {t(workHub.decisionOpen)} →
              </Link>
            ) : null
          }
          id="hub-decision"
          message={
            decisionStatus === "error"
              ? t(workHub.decisionError)
              : t(workHub.decisionDisabled)
          }
          onRetry={() => void requests.refetch()}
          status={decisionStatus}
          title={t(workHub.decisionTitle)}
        >
          <dl className="hub-counts">
            <div>
              <dt>{t(workHub.decisionToReview)}</dt>
              <dd>{counts.toReview}</dd>
            </div>
            <div>
              <dt>{t(workHub.decisionMine)}</dt>
              <dd>{counts.mineOpen}</dd>
            </div>
            <div>
              <dt>{t(workHub.decisionOverdue)}</dt>
              <dd>{counts.overdue}</dd>
            </div>
          </dl>
          <p className="hub-card-note">{t(workHub.decisionNote)}</p>
        </HubCard>

        <HubCard
          id="hub-network"
          status="ready"
          title={t(workHub.networkTitle)}
        >
          <p className="hub-card-note">{t(workHub.networkHint)}</p>
          <ul className="hub-links">
            <li>
              <Link href="/network">{t(workHub.networkLinkNetwork)} →</Link>
            </li>
            <li>
              <Link href="/people">{t(workHub.networkLinkDiscovery)} →</Link>
            </li>
            <li>
              <Link href="/connect">{t(workHub.networkLinkConnect)} →</Link>
            </li>
          </ul>
        </HubCard>
      </div>
    </section>
  );
}

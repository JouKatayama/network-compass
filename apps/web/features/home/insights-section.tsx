"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { fetchInsights, insightHref } from "../../lib/api/insights";
import { useT } from "../../lib/i18n/locale-context";
import { home } from "../../lib/i18n/translations";
import {
  DISMISS_DAYS,
  dismissedIds,
  dismissInsight,
} from "../../lib/insight-dismissals";

/**
 * Shown to the person alone. Nothing is recorded about seeing it or following it. Setting one
 * aside is remembered in this browser only; it is never sent anywhere.
 */
export function InsightsSection() {
  const t = useT();
  // Also kept here, so that the card goes away even if the browser refuses to store the mark.
  const [setAside, setSetAside] = useState<readonly string[]>([]);
  const { data } = useQuery({
    queryFn: ({ signal }) => fetchInsights(signal),
    queryKey: ["insights"],
    staleTime: 5 * 60 * 1000,
  });
  if (!data) return null;
  const hidden = dismissedIds();
  const items = data.items.filter(
    (item) => !hidden.has(item.insightId) && !setAside.includes(item.insightId),
  );
  if (items.length === 0) return null;
  return (
    <section
      aria-labelledby="insights-heading"
      className="rec-section insights-section"
    >
      <div className="rec-section-header">
        <h2 className="rec-section-heading" id="insights-heading">
          {t(home.insightsSection)}
        </h2>
      </div>
      <p className="insights-notice">{data.notice}</p>
      <p className="insights-notice">
        「今は表示しない」を選ぶと、このブラウザにだけ印が残ります。
        {DISMISS_DAYS}
        日たつと消え、まだ当てはまるときは、また表示されます。
      </p>
      <ul className="insights-list">
        {items.map((item) => {
          const href = insightHref(item.action);
          return (
            <li className="insight-card" key={item.insightId}>
              <h3 className="insight-headline">{item.headline}</h3>
              <p className="insight-basis">
                <span className="insight-basis-label">
                  なぜ表示されているか:{" "}
                </span>
                {item.basis}
              </p>
              <div className="insight-card-actions">
                {href ? (
                  <Link className="insight-action" href={href}>
                    {item.action.label} →
                  </Link>
                ) : null}
                <button
                  aria-label={`${item.headline}を今は表示しない`}
                  className="insight-dismiss"
                  onClick={() => {
                    dismissInsight(item.insightId);
                    setSetAside((ids) => [...ids, item.insightId]);
                  }}
                  type="button"
                >
                  今は表示しない
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { fetchInsights, insightHref } from "../../lib/api/insights";
import { useT } from "../../lib/i18n/locale-context";
import { home } from "../../lib/i18n/translations";

/** Shown to the person alone. Nothing is recorded about seeing it or following it. */
export function InsightsSection() {
  const t = useT();
  const { data } = useQuery({
    queryFn: ({ signal }) => fetchInsights(signal),
    queryKey: ["insights"],
    staleTime: 5 * 60 * 1000,
  });
  if (!data || data.items.length === 0) return null;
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
      <ul className="insights-list">
        {data.items.map((item) => {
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
              {href ? (
                <Link className="insight-action" href={href}>
                  {item.action.label} →
                </Link>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

import type { RunSupportRequest } from "../../lib/api/tste";
import { formatDateTime } from "./labels";

const STATUS: Record<string, { label: string; tone: string }> = {
  accepted: { label: "承諾済み", tone: "ok" },
  declined: { label: "辞退", tone: "violation" },
  pending: { label: "返事待ち", tone: "pending" },
};

/** Requests this team sent to experts. Only pseudonyms; acceptance is the expert's alone. */
export function SentRequestsPanel({
  requests,
}: {
  requests: RunSupportRequest[];
}) {
  if (requests.length === 0) return null;
  return (
    <section aria-labelledby="tste-sent-heading" className="tste-card">
      <h3 id="tste-sent-heading">送信済みの支援依頼</h3>
      <ul className="tste-plain-list">
        {requests.map((r) => {
          const status = STATUS[r.acceptanceStatus] ?? STATUS.pending!;
          return (
            <li key={r.requestId}>
              {r.expertPseudonym} → {r.roleTitle}
              <span className="tste-muted">
                週{r.hoursPerWeek}時間・{formatDateTime(r.createdAt)}
              </span>
              <span
                className={`tste-tag tste-tag--${status.tone === "ok" ? "ok" : "pending"}`}
              >
                {status.label}
              </span>
            </li>
          );
        })}
      </ul>
      <p className="tste-muted tste-note">
        承諾されたら「再計算」を押すと、確定した支援工数として反映されます。
      </p>
    </section>
  );
}

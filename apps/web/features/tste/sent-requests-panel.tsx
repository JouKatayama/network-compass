"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import {
  tsteErrorText,
  withdrawSupportRequest,
  type RunSupportRequest,
  type SupportPurpose,
} from "../../lib/api/tste";
import { SUPPORT_PURPOSE_LABEL, formatDateTime } from "./labels";

const STATUS: Record<string, { label: string; tone: string }> = {
  accepted: { label: "承諾済み", tone: "ok" },
  declined: { label: "辞退", tone: "violation" },
  pending: { label: "返事待ち", tone: "pending" },
};

const PURPOSES = Object.keys(SUPPORT_PURPOSE_LABEL) as SupportPurpose[];

/** What a request is for and by when, as one line. Nothing is said when nothing was chosen. */
export function requestDetail(r: {
  purpose?: SupportPurpose | null;
  neededBy?: string | null;
}): string {
  const parts = [
    r.purpose ? `目的: ${SUPPORT_PURPOSE_LABEL[r.purpose]}` : null,
    r.neededBy ? `${r.neededBy} までに` : null,
  ].filter((p): p is string => p !== null);
  return parts.join("・");
}

export interface RequestDetails {
  purpose: SupportPurpose | "";
  neededBy: string;
}

/**
 * What the requests about to be sent are for, and by when (UI-27). A fixed list and a date:
 * there is no free-text box, so a request never carries a private consultation.
 */
export function SupportRequestFields({
  value,
  onChange,
  minDate,
}: {
  value: RequestDetails;
  onChange: (next: RequestDetails) => void;
  minDate?: string;
}) {
  const chosen = Boolean(value.purpose || value.neededBy);
  return (
    <details className="tste-request-details" open={chosen || undefined}>
      <summary>
        依頼に目的と日付を添える（任意）
        {chosen
          ? `: ${requestDetail({ neededBy: value.neededBy || null, purpose: value.purpose || null })}`
          : ""}
      </summary>
      <fieldset className="tste-fieldset tste-request-fields">
        <legend>支援の依頼に添えること（任意）</legend>
        <label className="tste-field tste-field--inline">
          <span>目的</span>
          <select
            aria-label="依頼の目的"
            onChange={(e) =>
              onChange({
                ...value,
                purpose: e.target.value as RequestDetails["purpose"],
              })
            }
            value={value.purpose}
          >
            <option value="">指定しない</option>
            {PURPOSES.map((p) => (
              <option key={p} value={p}>
                {SUPPORT_PURPOSE_LABEL[p]}
              </option>
            ))}
          </select>
        </label>
        <label className="tste-field tste-field--inline">
          <span>必要な日</span>
          <input
            aria-label="必要な日"
            min={minDate}
            onChange={(e) => onChange({ ...value, neededBy: e.target.value })}
            type="date"
            value={value.neededBy}
          />
        </label>
        <p className="tste-muted tste-note">
          自由に書く欄はありません。相談の中身は、承諾のあとに本人どうしで決めてください。
        </p>
      </fieldset>
    </details>
  );
}

/** Requests this team sent to experts. Only pseudonyms; acceptance is the expert's alone. */
export function SentRequestsPanel({
  requests,
  runId,
}: {
  requests: RunSupportRequest[];
  runId?: string;
}) {
  const queryClient = useQueryClient();
  const withdraw = useMutation({
    mutationFn: (r: RunSupportRequest) =>
      withdrawSupportRequest(runId ?? "", r.requestId, r.revision),
    onSettled: () =>
      void queryClient.invalidateQueries({
        queryKey: ["tste-run-requests", runId],
      }),
  });
  if (requests.length === 0) return null;
  return (
    <section aria-labelledby="tste-sent-heading" className="tste-card">
      <h3 id="tste-sent-heading">送信済みの支援依頼</h3>
      {withdraw.isError ? (
        <p className="tste-error" role="alert">
          {tsteErrorText(withdraw.error, "依頼を取り消せませんでした。")}
        </p>
      ) : null}
      <ul className="tste-plain-list">
        {requests.map((r) => {
          const withdrawn = Boolean(r.withdrawnAt);
          const status = withdrawn
            ? { label: "取り消し済み", tone: "pending" }
            : (STATUS[r.acceptanceStatus] ?? STATUS.pending!);
          const detail = requestDetail(r);
          // Only the sender may take it back; anyone else is not offered the button.
          const canWithdraw =
            runId !== undefined &&
            r.sentByYou === true &&
            !withdrawn &&
            r.acceptanceStatus !== "declined";
          return (
            <li data-testid="tste-sent-request" key={r.requestId}>
              {r.expertPseudonym} → {r.roleTitle}
              <span className="tste-muted">
                週{r.hoursPerWeek}時間・{formatDateTime(r.createdAt)}
                {detail ? `・${detail}` : ""}
              </span>
              <span
                className={`tste-tag tste-tag--${status.tone === "ok" ? "ok" : "pending"}`}
              >
                {status.label}
              </span>
              {canWithdraw ? (
                <button
                  disabled={withdraw.isPending}
                  onClick={() => withdraw.mutate(r)}
                  type="button"
                >
                  取り消す
                </button>
              ) : null}
            </li>
          );
        })}
      </ul>
      <p className="tste-muted tste-note">
        承諾されたら「再計算」を押すと、確定した支援工数として反映されます。取り消した依頼は、記録として残りますが、工数には数えません。取り消しは、送った人だけができます。
      </p>
    </section>
  );
}

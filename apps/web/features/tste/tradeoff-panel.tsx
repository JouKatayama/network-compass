import type { ObjectiveMetrics } from "../../lib/api/tste";
import { formatPercent } from "./labels";

export interface MetricRow {
  label: string;
  value: string;
  ratio?: number;
  note?: string;
}

export function metricRows(m: ObjectiveMetrics): MetricRow[] {
  return [
    {
      label: "必須 Role の充足",
      ratio: m.criticalRoleCoverage,
      value: formatPercent(m.criticalRoleCoverage),
    },
    {
      label: "検証済みスキル充足率",
      ratio: m.verifiedSkillCoverage,
      value: formatPercent(m.verifiedSkillCoverage),
    },
    { label: "確認待ち・承認待ち", value: `${m.unconfirmedItems} 件` },
    {
      label: "ピーク稼働率",
      note: m.peakUtilization > 1 ? "空きを超過" : undefined,
      ratio: Math.min(m.peakUtilization, 1),
      value: formatPercent(m.peakUtilization),
    },
    { label: "兼務している人数", value: `${m.multiRolePeople} 人` },
    {
      label: "Stretch の Role",
      note: `公開された希望 ${m.disclosedStretchWishes} 件`,
      value: `${m.stretchRoles} 件`,
    },
    {
      label: "支援工数（h/週）",
      note: "承諾待ちは確定に含めない",
      value: `確定 ${m.supportHoursConfirmed} / 承諾待ち ${m.supportHoursPending}`,
    },
    { label: "拠点をまたぐ依存", value: `${m.crossLocationDependencies} 件` },
    { label: "拠点数", value: `${m.distinctLocations}` },
    {
      label: "最短のコアタイム重複",
      value:
        m.minCoreOverlapHours === null
          ? "—（1人のみ）"
          : `${m.minCoreOverlapHours} 時間`,
    },
  ];
}

export function TradeoffPanel({ metrics }: { metrics: ObjectiveMetrics }) {
  return (
    <section aria-labelledby="tste-tradeoff-heading" className="tste-card">
      <h3 id="tste-tradeoff-heading">目的別の指標</h3>
      <p className="tste-muted tste-note">
        案ごとの目的別の値です。人物の評価ではなく、統合スコアも算出しません。
      </p>
      <dl className="tste-metrics">
        {metricRows(metrics).map((row) => (
          <div className="tste-metric" key={row.label}>
            <dt>{row.label}</dt>
            <dd>
              <span className="tste-metric-value">{row.value}</span>
              {row.ratio !== undefined ? (
                <span aria-hidden="true" className="tste-meter">
                  <span style={{ width: `${Math.round(row.ratio * 100)}%` }} />
                </span>
              ) : null}
              {row.note ? (
                <span className="tste-muted tste-metric-note">{row.note}</span>
              ) : null}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  fetchTsteDatasets,
  fetchTsteKpi,
  tsteErrorText,
  type Indicator,
  type IndicatorKind,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { KIND_LABEL, KPI_DEFINITIONS, formatIndicator } from "./kpi-labels";
import { formatDateTime } from "./labels";
import { TsteNav, useCanUse } from "./tste-nav";

const SECTIONS: { kind: IndicatorKind; title: string; lead: string }[] = [
  {
    kind: "computed",
    lead: "最新の案（架空データ）から計算した値です。実際の配置の結果ではありません。",
    title: "最新の案から計算した値",
  },
  {
    kind: "recorded",
    lead: "このデモ環境に残っている操作の記録から数えた値です。母数（n）が小さいうちは、傾向として読まないでください。",
    title: "この環境の操作から数えた値",
  },
  {
    kind: "not_measured",
    lead: "測っていない指標です。数値は作りません。",
    title: "測っていない指標",
  },
];

function KindTag({ kind }: { kind: IndicatorKind }) {
  const { glyph, label } = KIND_LABEL[kind];
  return (
    <span className="tste-tag tste-tag--pending">
      <span aria-hidden="true">{glyph}</span> {label}
    </span>
  );
}

function Row({ indicator }: { indicator: Indicator }) {
  const definition = KPI_DEFINITIONS[indicator.indicatorId];
  const shown = formatIndicator(indicator);
  return (
    <tr>
      <th scope="row">{definition?.label ?? indicator.indicatorId}</th>
      <td className="tste-kpi-value">
        {shown ?? <span className="tste-muted">未計測</span>}
        {shown !== null && indicator.sampleSize !== null ? (
          <span className="tste-muted"> （n={indicator.sampleSize}）</span>
        ) : null}
      </td>
      <td className="tste-muted">
        {definition?.meaning ?? "（定義が未登録の指標です）"}
      </td>
    </tr>
  );
}

export function KpiOverview() {
  const [datasetChoice, setDatasetChoice] = useState<string | null>(null);
  const allowed = useCanUse("overview");
  const datasets = useQuery({
    enabled: allowed,
    queryFn: ({ signal }) => fetchTsteDatasets(signal),
    queryKey: ["tste-datasets"],
  });
  const datasetId = datasetChoice ?? datasets.data?.[0]?.datasetId ?? null;
  const kpi = useQuery({
    enabled: allowed && datasetId !== null,
    queryFn: ({ signal }) => fetchTsteKpi(datasetId ?? "", signal),
    queryKey: ["tste-kpi", datasetId],
    staleTime: 0,
  });
  const data = kpi.data;

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · 11 EXECUTIVE OVERVIEW</p>
            <h1>Executive Overview</h1>
            <TsteNav current="overview" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">
              Shadow Mode（実配置への書き込みなし）
            </span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        <section aria-label="この画面の読み方" className="tste-card">
          <p>
            この画面の数値は、架空データから計算した<strong>試算</strong>と、
            このデモ環境の操作の<strong>記録</strong>
            です。業務上の成果・実績ではありません。測っていない指標は、数値を作らず
            <strong>未計測</strong>と表示します。
          </p>
          <p className="tste-muted tste-note">
            表示するのは件数・割合・時間の集計だけです。個人名・Role
            の中身・自由記述は含みません。
          </p>
        </section>

        {allowed ? (
          <>
            <section aria-label="対象" className="tste-card tste-context">
              <label className="tste-field">
                <span>データセット</span>
                <select
                  onChange={(e) => setDatasetChoice(e.target.value)}
                  value={datasetId ?? ""}
                >
                  {(datasets.data ?? []).map((d) => (
                    <option key={d.datasetId} value={d.datasetId}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </label>
              {data ? (
                <p className="tste-muted">
                  {data.basedOnRunId && data.basedOnRunAt
                    ? `最新の案: ${data.basedOnRunId}（${formatDateTime(data.basedOnRunAt)}）。`
                    : "まだ案が生成されていないため、試算はありません。"}{" "}
                  このデータセットの案の生成: {data.runsRecorded} 回。
                </p>
              ) : null}
            </section>

            {kpi.isError || datasets.isError ? (
              <p className="tste-error" role="alert">
                {tsteErrorText(
                  kpi.error ?? datasets.error,
                  "読み込みに失敗しました。",
                )}
              </p>
            ) : null}
            {kpi.isLoading ? (
              <p className="tste-muted" role="status">
                読み込み中…
              </p>
            ) : null}

            {data
              ? SECTIONS.map((section, index) => {
                  const rows = data.indicators.filter(
                    (i) => i.kind === section.kind,
                  );
                  const headingId = `tste-kpi-${section.kind}`;
                  return (
                    <section
                      aria-labelledby={headingId}
                      className="tste-card"
                      key={section.kind}
                    >
                      <h3 id={headingId}>
                        <KindTag kind={section.kind} /> {section.title}
                      </h3>
                      <p className="tste-muted tste-note">{section.lead}</p>
                      <div className="tste-table-wrap">
                        <table className="tste-table">
                          <caption className="sr-only">
                            {section.title}の指標
                          </caption>
                          <thead>
                            <tr>
                              <th scope="col">指標</th>
                              <th scope="col">値</th>
                              <th scope="col">
                                {index === 2 ? "測るために必要なこと" : "意味"}
                              </th>
                            </tr>
                          </thead>
                          <tbody>
                            {rows.map((indicator) => (
                              <Row
                                indicator={indicator}
                                key={indicator.indicatorId}
                              />
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  );
                })
              : null}
          </>
        ) : null}

        <p className="tste-muted tste-note">
          この画面は集計を示すだけで、配置の変更や確定は行いません。
        </p>
      </main>
    </div>
  );
}

import type { Indicator, IndicatorId, IndicatorKind } from "../../lib/api/tste";

export const KIND_LABEL: Record<
  IndicatorKind,
  { glyph: string; label: string }
> = {
  computed: { glyph: "◇", label: "試算" },
  not_measured: { glyph: "—", label: "未計測" },
  recorded: { glyph: "●", label: "記録" },
};

type Format = "count" | "percent" | "items" | "duration";

interface Definition {
  label: string;
  meaning: string;
  format: Format;
  unit?: string;
}

/** What each indicator means and, when nothing is measured, what would be needed to measure it. */
export const KPI_DEFINITIONS: Record<IndicatorId, Definition> = {
  decision_lead_time_seconds: {
    format: "duration",
    label: "決裁までの時間（中央値）",
    meaning:
      "案の生成から、その案への最初の決裁の記録まで。案（run）ごとの値の中央値。このデモ環境の操作にかかった時間で、実案件の判断時間ではありません。",
  },
  decisions_recorded: {
    format: "count",
    label: "決裁の記録数",
    meaning:
      "この環境に記録された決裁（推薦・保留・却下・条件変更）の数。利用の多さであって、成果ではありません。",
    unit: "件",
  },
  financial_benefit: {
    format: "count",
    label: "実現した財務効果",
    meaning:
      "Finance と算定方法を合意したうえでの、実際に減った外注・残業・再作業費。工数の削減（Capacity Freed）は、利益と分けて扱います。",
  },
  member_buy_in: {
    format: "count",
    label: "本人の納得度",
    meaning:
      "本人が自分で答えた回答だけを使います。推測はしません。回答を集める仕組みは未実装です。",
  },
  purposes_covered: {
    format: "count",
    label: "カバーした目的の数",
    meaning:
      "最新の案が対象にした目的（Delivery・Balanced・Growth など）の種類数。同じ構成になった目的も、それぞれ数えます。",
    unit: "種類",
  },
  rework: {
    format: "count",
    label: "Role の認識ズレによる手戻り",
    meaning:
      "実案件の記録が必要です。実データの接続は、正式承認（G3）の後です。",
  },
  scenarios_offered: {
    format: "count",
    label: "提案できた案の数",
    meaning: "最新の run で、必須条件を満たして提示できた案の数。",
    unit: "案",
  },
  scenarios_with_unfilled_critical_role: {
    format: "count",
    label: "必須 Role が埋まらない案の数",
    meaning:
      "最新の案のうち、必須 Role に担当がいない案の数。必須条件に違反する案は出さないため、通常は 0 です。0 でなければ原因の確認が必要です。",
    unit: "案",
  },
  support_acceptance_share: {
    format: "percent",
    label: "支援依頼の承諾率",
    meaning:
      "回答済みの依頼のうち、承諾された割合。未回答の依頼と、取り下げた依頼・承諾を取り消した依頼は含めません。",
  },
  support_response_time_seconds: {
    format: "duration",
    label: "支援依頼に回答があるまでの時間（中央値）",
    meaning: "依頼の送信から回答まで。回答済みの依頼だけが対象です。",
  },
  time_to_productivity: {
    format: "count",
    label: "立ち上がり期間",
    meaning:
      "実案件の記録が必要です。実データの接続は、正式承認（G3）の後です。",
  },
  time_to_staff: {
    format: "count",
    label: "配置調整にかかる時間（現行プロセスとの比較）",
    meaning:
      "現行プロセスの基準値と、同じ条件での計測が必要です（OQ-09）。基準値がない間は比較できません。",
  },
  unconfirmed_items: {
    format: "items",
    label: "確認待ち・承認待ちの項目数（案ごとの範囲）",
    meaning: "実行前に確認が必要な項目の数。最新の案の、最小〜最大。",
    unit: "件",
  },
  usefulness_share: {
    format: "count",
    label: "「判断に役立った」と答えた PL / Staffing の比率",
    meaning:
      "質問と回収の仕組みが未実装です。仮の目安（70% 以上）は合意前の値で、実績ではありません。",
  },
  verified_skill_coverage: {
    format: "percent",
    label: "検証済みスキル充足率（案ごとの範囲）",
    meaning:
      "必要なスキルのうち、期限内の確認済みの根拠で満たしている割合。最新の案の、最小〜最大。",
  },
};

const percent = (value: number) => `${Math.round(value * 100)}%`;

export function formatDuration(seconds: number): string {
  const whole = Math.round(seconds);
  if (whole < 60) return `${whole} 秒`;
  const minutes = Math.floor(whole / 60);
  if (whole < 3600) return `${minutes} 分 ${whole % 60} 秒`;
  return `${Math.floor(minutes / 60)} 時間 ${minutes % 60} 分`;
}

function one(format: Format, value: number, unit: string): string {
  switch (format) {
    case "percent":
      return percent(value);
    case "duration":
      return formatDuration(value);
    default:
      return `${value}${unit ? ` ${unit}` : ""}`;
  }
}

/** The text for a measured indicator, or null when nothing was measured (shown as 未計測). */
export function formatIndicator(indicator: Indicator): string | null {
  const definition = KPI_DEFINITIONS[indicator.indicatorId];
  const format = definition?.format ?? "count";
  const unit = definition?.unit ?? "";
  if (indicator.value !== null) return one(format, indicator.value, unit);
  if (indicator.minimum !== null && indicator.maximum !== null) {
    const low = one(format, indicator.minimum, "");
    const high = one(format, indicator.maximum, "");
    const range = low === high ? low : `${low}〜${high}`;
    return unit && format !== "percent" ? `${range} ${unit}` : range;
  }
  return null;
}

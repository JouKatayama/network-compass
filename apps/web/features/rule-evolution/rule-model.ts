// UI-28 Rule Evolution: a person drafts a change to a team rule as a proposal, set beside the rule in
// force. The rules are fixed synthetic samples. Nothing is changed, approved or started here: the
// draft is copied and taken to the formal route. No effect is given as a number (none is measured).

export interface RuleItem {
  id: string;
  label: string;
  current: string;
}

export interface RuleSample {
  id: string;
  title: string;
  items: readonly RuleItem[];
}

export const SAMPLES: readonly RuleSample[] = [
  {
    id: "rule-01",
    items: [
      {
        current: "メンバー → チームリード → 部門の責任者の 3 段階",
        id: "flow",
        label: "承認の流れ",
      },
      {
        current: "申請書・見積書・比較表の 3 点",
        id: "docs",
        label: "必要な資料",
      },
      { current: "金額にかかわらず、すべての購入", id: "scope", label: "対象" },
      {
        current: "部門の責任者が週に 1 回まとめて確認",
        id: "timing",
        label: "確認の頻度",
      },
    ],
    title: "サンプルルール 01: 備品の購入の承認",
  },
  {
    id: "rule-02",
    items: [
      {
        current: "毎週月曜の定例で、全員が口頭で報告",
        id: "how",
        label: "進捗の共有の仕方",
      },
      { current: "60 分", id: "length", label: "定例の長さ" },
      {
        current: "議事録は持ち回りで、当日中に共有",
        id: "notes",
        label: "記録",
      },
    ],
    title: "サンプルルール 02: 週次の進捗の共有",
  },
  {
    id: "rule-03",
    items: [
      {
        current: "変更はすべて、2 人以上のレビューを受ける",
        id: "reviewers",
        label: "レビューの人数",
      },
      {
        current: "レビューの依頼から 3 営業日以内",
        id: "due",
        label: "レビューの期限",
      },
      {
        current: "文書の誤字の修正も同じ手順",
        id: "minor",
        label: "軽い変更の扱い",
      },
    ],
    title: "サンプルルール 03: 設計の変更のレビュー",
  },
];

/** Where a trial may run: synthetic sample projects only, never the whole organisation. */
export const TRIAL_SCOPES = [
  { id: "sample-a", label: "サンプル案件 A のみ" },
  { id: "sample-b", label: "サンプル案件 B のみ" },
] as const;

export type TrialScope = (typeof TRIAL_SCOPES)[number]["id"];

/** The way a proposal goes. Only the first step happens on this screen. */
export const STAGES: readonly string[] = [
  "提案の下書き（この画面）",
  "関係者のレビュー",
  "正式な承認（権限を持つ人が、正式な手続きで）",
  "限定した試行",
  "結果の確認（母数と期間をつけて）",
  "標準にするかの提案",
];

export const TEXT_MAX = 400;

export type Proposal = Record<string, string>;

export interface Change {
  item: RuleItem;
  proposed: string;
}

/** The items whose proposed wording differs from the rule in force. Blank means unchanged. */
export function changes(sample: RuleSample, proposal: Proposal): Change[] {
  const out: Change[] = [];
  for (const item of sample.items) {
    const proposed = (proposal[item.id] ?? "").trim();
    if (proposed && proposed !== item.current) out.push({ item, proposed });
  }
  return out;
}

export interface Details {
  reason: string;
  expected: string;
  scope: TrialScope | "";
  from: string;
  to: string;
  measure: string;
  stopWhen: string;
}

export const EMPTY_DETAILS: Details = {
  expected: "",
  from: "",
  measure: "",
  reason: "",
  scope: "",
  stopWhen: "",
  to: "",
};

/** What is still missing before a draft can be made, in words. Empty when ready. */
export function missing(
  sample: RuleSample,
  proposal: Proposal,
  d: Details,
): string[] {
  const out: string[] = [];
  if (changes(sample, proposal).length === 0) out.push("変える項目");
  if (!d.reason.trim()) out.push("変えたい理由");
  if (!d.scope) out.push("試す範囲");
  if (d.from && d.to && d.to < d.from)
    out.push("正しい期間（終わりが始まりより前）");
  return out;
}

/** The proposal, to copy and take to the formal route. Fixed wording; no AI. */
export function composeDraft(
  sample: RuleSample,
  proposal: Proposal,
  d: Details,
): string {
  const scope = TRIAL_SCOPES.find((s) => s.id === d.scope)?.label ?? "";
  const out = [
    "ルールの見直しの提案（下書き）です。",
    "",
    `【対象のルール】${sample.title}（合成のサンプル）`,
    "",
    "【変える項目】",
  ];
  for (const c of changes(sample, proposal)) {
    out.push(
      `・${c.item.label}`,
      `  今: ${c.item.current}`,
      `  案: ${c.proposed}`,
    );
  }
  out.push("", "【変えたい理由】", d.reason.trim());
  out.push(
    "",
    "【見込み】",
    d.expected.trim() || "未記入",
    "（効果は未計測。数字は試行の後に、母数と期間をつけて書く）",
  );
  const period = [d.from, d.to].filter(Boolean).join(" 〜 ") || "未定";
  out.push("", "【試し方】", `範囲: ${scope}`, `期間: ${period}`);
  if (d.measure.trim()) out.push(`確かめること: ${d.measure.trim()}`);
  if (d.stopWhen.trim()) out.push(`止める条件: ${d.stopWhen.trim()}`);
  out.push(
    "",
    "承認されるまで、今のルールのままです。この下書きは何も変えていません。",
  );
  return out.join("\n");
}

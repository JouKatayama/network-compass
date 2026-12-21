// UI-18 AI Output Review: a person reads an AI-made draft and says, in their own words, what they
// checked and what is still open. Nothing grades the draft or the person: there is no score, no
// "AI says this is true", no approval. The drafts are fixed synthetic samples; nothing is saved.

export type ViewpointId =
  | "purpose"
  | "evidence"
  | "assumptions"
  | "constraints"
  | "counter"
  | "alternatives";

export type CheckState = "unchecked" | "checked" | "unresolved";

export interface Viewpoint {
  id: ViewpointId;
  label: string;
  question: string;
}

export const VIEWPOINTS: readonly Viewpoint[] = [
  {
    id: "purpose",
    label: "目的",
    question: "何のための出力か。頼んだことに答えているか",
  },
  {
    id: "evidence",
    label: "根拠",
    question: "言い切っている所に、確かめられる出典があるか",
  },
  {
    id: "assumptions",
    label: "前提",
    question: "書かれていない前提はないか。それは今も成り立つか",
  },
  {
    id: "constraints",
    label: "制約",
    question: "ルール・権限・期限・費用の制約を外していないか",
  },
  {
    id: "counter",
    label: "反証",
    question: "当てはまらない場合や、逆の事例はないか",
  },
  {
    id: "alternatives",
    label: "代替案",
    question: "ほかのやり方と比べたか。比べなかったなら、その理由",
  },
];

export const CHECK_STATES: readonly CheckState[] = [
  "unchecked",
  "checked",
  "unresolved",
];

export const STATE_LABEL: Record<CheckState, string> = {
  checked: "確認済み",
  unchecked: "未確認",
  unresolved: "未解決",
};

export interface Sample {
  id: string;
  title: string;
  /** The draft, one paragraph per entry. */
  body: readonly string[];
  references: readonly string[];
}

export const SAMPLES: readonly Sample[] = [
  {
    body: [
      "経費の確認を、申請者・チームリード・経理の 3 段階から、申請者と経理の 2 段階にする案です。",
      "チームリードの確認を外しても、経理の確認で同じ誤りが見つかるため、問題はありません。",
      "来月から全部署で始めるのがよいでしょう。",
    ],
    id: "sample-01",
    references: ["サンプル参照 A（合成の手順書）"],
    title: "サンプル資料 01: 確認の手順を見直す案",
  },
  {
    body: [
      "先週の定例の要点です。リリースは予定どおり進めることで全員が合意しました。",
      "テスト環境の不具合は解消済みです。",
      "次回までに、各自が担当範囲の確認を終えます。",
    ],
    id: "sample-02",
    references: ["サンプル参照 B（合成の議事メモ）"],
    title: "サンプル資料 02: 会議の要約",
  },
  {
    body: [
      "新しい問い合わせ窓口は、チャットだけにするのが最もよい方法です。",
      "電話の窓口は使われていないため、なくしても困る人はいません。",
      "開始の前に、案内のページを作ります。",
    ],
    id: "sample-03",
    references: [],
    title: "サンプル資料 03: 窓口の案",
  },
];

export const NOTE_MAX = 400;

export type States = Record<ViewpointId, CheckState>;
export type Notes = Record<ViewpointId, string>;

export const INITIAL_STATES: States = {
  alternatives: "unchecked",
  assumptions: "unchecked",
  constraints: "unchecked",
  counter: "unchecked",
  evidence: "unchecked",
  purpose: "unchecked",
};

export const EMPTY_NOTES: Notes = {
  alternatives: "",
  assumptions: "",
  constraints: "",
  counter: "",
  evidence: "",
  purpose: "",
};

/** How many viewpoints are in each state. A count of the person's own marks, not a grade. */
export function tally(states: States): Record<CheckState, number> {
  const out: Record<CheckState, number> = {
    checked: 0,
    unchecked: 0,
    unresolved: 0,
  };
  for (const v of VIEWPOINTS) out[states[v.id]] += 1;
  return out;
}

export interface RequestInput {
  sample: Sample;
  states: States;
  notes: Notes;
  explanation: string;
  ask: string;
}

/** A request can be drafted only once the person has explained the output in their own words. */
export function canDraft(input: Pick<RequestInput, "explanation">): boolean {
  return input.explanation.trim().length > 0;
}

function section(
  title: string,
  state: CheckState,
  { states, notes }: RequestInput,
): string[] {
  const rows = VIEWPOINTS.filter((v) => states[v.id] === state).map((v) => {
    const note = notes[v.id].trim().replace(/\s+/g, " ");
    return note ? `・${v.label}: ${note}` : `・${v.label}`;
  });
  return rows.length ? ["", `【${title}】`, ...rows] : [];
}

/** The review request, to copy and send to a reviewer yourself. Fixed wording; no AI. */
export function composeRequest(input: RequestInput): string {
  const out = [
    "レビューのお願いです。",
    "",
    "【対象】",
    `${input.sample.title}（AI が作った下書き・合成のサンプル）`,
    "",
    "【私の説明】",
    input.explanation.trim(),
    ...section("まだ解決していない点", "unresolved", input),
    ...section("まだ確かめていない点", "unchecked", input),
    ...section("確かめた点", "checked", input),
  ];
  const ask = input.ask.trim();
  if (ask) out.push("", "【見てほしいこと】", ask);
  out.push(
    "",
    "採否の判断は、権限を持つ人が正式な手続きで行います。よろしくお願いします。",
  );
  return out.join("\n");
}

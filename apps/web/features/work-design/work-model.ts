// UI-32 Human-AI Work Design: a team sketches who does each step of a routine piece of work, a
// person or a tool, and who answers for it. The work is a fixed synthetic sample that handles no
// information about people's careers, evaluation or placement. Nothing is ranked, scored, saved or
// started: the result is a draft to discuss, and whether to try it is decided by the formal approver.

export type Allocation =
  "human_led" | "ai_assisted" | "automation" | "human_final";

export const ALLOCATIONS: readonly Allocation[] = [
  "human_led",
  "ai_assisted",
  "automation",
  "human_final",
];

export const ALLOCATION_LABEL: Record<Allocation, string> = {
  ai_assisted: "AI が支援",
  automation: "自動化の候補",
  human_final: "人の最終判断",
  human_led: "人が主導",
};

export const ALLOCATION_HINT: Record<Allocation, string> = {
  ai_assisted: "人が行い、下書きや確認に道具を使う",
  automation: "決まった手順を道具に任せる候補。試す前に承認が要る",
  human_final: "道具の出力を使っても、決めるのは権限を持つ人",
  human_led: "人が考えて行う",
};

export interface Task {
  id: string;
  phase: string;
  name: string;
  /** What the step works with, in words. */
  data: string;
  /** Why the step may not be handed to a tool, if so. Checked here, not just stated. */
  noAutomation: string | null;
}

export interface Sample {
  id: string;
  title: string;
  purpose: string;
  tasks: readonly Task[];
}

const DECISION = "正式な判断を含むため、自動化の候補にはできません";
const CONTACT =
  "問い合わせた人の連絡先を扱うため、データの承認までは自動化の候補にできません";

export const SAMPLES: readonly Sample[] = [
  {
    id: "work-01",
    purpose: "社内の問い合わせに、決まった期限内に答える",
    tasks: [
      {
        data: "問い合わせの本文",
        id: "w1-1",
        name: "問い合わせの種類を分ける",
        noAutomation: null,
        phase: "受付",
      },
      {
        data: "問い合わせた人の連絡先",
        id: "w1-2",
        name: "受け付けたことを知らせる",
        noAutomation: CONTACT,
        phase: "受付",
      },
      {
        data: "過去の回答集（合成）",
        id: "w1-3",
        name: "回答の下書きを作る",
        noAutomation: null,
        phase: "回答",
      },
      {
        data: "回答の下書き",
        id: "w1-4",
        name: "回答を確かめて送る",
        noAutomation: DECISION,
        phase: "回答",
      },
      {
        data: "対応の件数と種類",
        id: "w1-5",
        name: "月ごとに傾向をまとめる",
        noAutomation: null,
        phase: "振り返り",
      },
    ],
    title: "サンプル業務 01: 社内の問い合わせ対応",
  },
  {
    id: "work-02",
    purpose: "設計書の抜けと矛盾を、着手の前に見つける",
    tasks: [
      {
        data: "設計書（合成）",
        id: "w2-1",
        name: "書式と必須の項目を確かめる",
        noAutomation: null,
        phase: "準備",
      },
      {
        data: "設計書と要件の一覧（合成）",
        id: "w2-2",
        name: "要件との対応を確かめる",
        noAutomation: null,
        phase: "レビュー",
      },
      {
        data: "設計書",
        id: "w2-3",
        name: "設計の妥当性を議論する",
        noAutomation: null,
        phase: "レビュー",
      },
      {
        data: "指摘の一覧",
        id: "w2-4",
        name: "指摘をまとめて合否を決める",
        noAutomation: DECISION,
        phase: "結論",
      },
    ],
    title: "サンプル業務 02: 設計書のレビュー",
  },
  {
    id: "work-03",
    purpose: "案件の資料を、後から探せるように整える",
    tasks: [
      {
        data: "資料の名前と日付",
        id: "w3-1",
        name: "名前の付け方をそろえる",
        noAutomation: null,
        phase: "整理",
      },
      {
        data: "資料の本文（合成）",
        id: "w3-2",
        name: "資料の要点を一行で書く",
        noAutomation: null,
        phase: "整理",
      },
      {
        data: "資料の一覧",
        id: "w3-3",
        name: "古い版を残すか消すかを決める",
        noAutomation: DECISION,
        phase: "保守",
      },
    ],
    title: "サンプル業務 03: 案件の資料の整理",
  },
];

export type Plan = Record<string, Allocation | null>;

export function emptyPlan(sample: Sample): Plan {
  return Object.fromEntries(sample.tasks.map((t) => [t.id, null]));
}

/** Whether a task may go to a column. Automation is refused where the sample says why. */
export function allowed(task: Task, allocation: Allocation): boolean {
  return allocation !== "automation" || task.noAutomation === null;
}

export interface Trial {
  from: string;
  to: string;
  check: string;
  stopWhen: string;
}

export const EMPTY_TRIAL: Trial = { check: "", from: "", stopWhen: "", to: "" };
export const TEXT_MAX = 400;

export interface DraftInput {
  sample: Sample;
  plan: Plan;
  /** Task ids the person wants to keep doing themselves. */
  keep: ReadonlySet<string>;
  trial: Trial;
}

/** A period that ends before it starts is refused rather than guessed at. */
export function trialError(trial: Trial): string | null {
  if (trial.from && trial.to && trial.to < trial.from)
    return "終わりの日が、始まりの日より前です。";
  return null;
}

/** A draft is possible once every task has a column. */
export function complete(sample: Sample, plan: Plan): boolean {
  return sample.tasks.every((t) => plan[t.id] != null);
}

/** The draft to discuss, in task order under each column. Fixed wording; no AI. */
export function composeDraft({
  sample,
  plan,
  keep,
  trial,
}: DraftInput): string {
  const out = [
    `【対象】${sample.title}（合成のサンプル）`,
    `【目的】${sample.purpose}`,
    "",
    "【今】すべての作業を人が行っている",
  ];
  for (const a of ALLOCATIONS) {
    const tasks = sample.tasks.filter((t) => plan[t.id] === a);
    if (!tasks.length) continue;
    out.push("", `【${ALLOCATION_LABEL[a]}】`);
    for (const t of tasks)
      out.push(`・${t.name}（${t.phase}。扱うもの: ${t.data}）`);
  }
  const kept = sample.tasks.filter((t) => keep.has(t.id));
  if (kept.length) {
    out.push("", "【自分で続けたい作業】");
    for (const t of kept) out.push(`・${t.name}`);
  }
  const period = [trial.from, trial.to].filter(Boolean).join(" 〜 ");
  const plan_ = [
    period ? `期間: ${period}` : "",
    trial.check.trim() ? `確かめること: ${trial.check.trim()}` : "",
    trial.stopWhen.trim() ? `止める条件: ${trial.stopWhen.trim()}` : "",
  ].filter(Boolean);
  out.push("", "【試し方】", ...(plan_.length ? plan_ : ["未定"]));
  out.push(
    "",
    "試すかどうかは、正式な承認者が判断します。この下書きは提案で、何も始めていません。",
  );
  return out.join("\n");
}

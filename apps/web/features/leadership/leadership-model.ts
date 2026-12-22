// UI-19 People Leadership: templates a lead fills in to prepare a conversation with a member. There
// is no team or member score, no inferred mood or stress, and no record of anyone: the lead writes
// only their own preparation, and the member's own notes and relationships are never read.

export type TemplateId = "one_on_one" | "delegation" | "feedback" | "support";

export interface Field {
  id: string;
  label: string;
  kind: "line" | "lines" | "date";
}

export interface Template {
  id: TemplateId;
  label: string;
  /** The first line of the note. */
  heading: string;
  fields: readonly Field[];
  points: readonly string[];
}

export const TEMPLATES: readonly Template[] = [
  {
    fields: [
      { id: "agenda", kind: "lines", label: "自分から話したいこと" },
      { id: "ask", kind: "lines", label: "相手に聞きたいこと" },
      { id: "share", kind: "lines", label: "共有したい情報" },
      { id: "last", kind: "lines", label: "前回に決めたこと" },
      { id: "mine", kind: "lines", label: "次までに自分がすること" },
    ],
    heading: "1on1 の準備（自分用）",
    id: "one_on_one",
    label: "1on1 の準備",
    points: [
      "相手が話したいことを先に聞く。議題は相手が足してよい",
      "相手の私的な事情は、聞いても書き残さない",
      "健康の相談は、会社の公式窓口を案内する",
    ],
  },
  {
    fields: [
      { id: "purpose", kind: "line", label: "目的（なぜ必要か）" },
      { id: "scope", kind: "lines", label: "任せる範囲" },
      { id: "border", kind: "lines", label: "相談してほしい境目" },
      { id: "checkpoint", kind: "line", label: "途中で確かめる時点" },
      { id: "deadline", kind: "date", label: "期限" },
    ],
    heading: "任せる仕事の目的と範囲",
    id: "delegation",
    label: "目的と任せる範囲",
    points: [
      "やり方より先に、目的と完了の形を伝える",
      "どこから先は相談してほしいかを、先に決めておく",
      "途中の確認は、評価ではなく手戻りを減らすため",
    ],
  },
  {
    fields: [
      { id: "situation", kind: "line", label: "場面（いつ・どこで）" },
      { id: "action", kind: "lines", label: "見えた行動" },
      { id: "effect", kind: "lines", label: "その影響" },
      { id: "next", kind: "lines", label: "これから期待すること" },
    ],
    heading: "フィードバックの下書き",
    id: "feedback",
    label: "具体的なフィードバック",
    points: [
      "人柄ではなく、見えた行動とその影響を書く",
      "推測した気持ちや性格は書かない",
      "これは人事評価の記録ではない",
    ],
  },
  {
    fields: [
      { id: "help", kind: "lines", label: "自分がする支援" },
      { id: "when", kind: "date", label: "いつまでに" },
      { id: "review", kind: "line", label: "うまくいったかを一緒に見直す時点" },
    ],
    heading: "支援の約束",
    id: "support",
    label: "支援の約束",
    points: [
      "約束は、相手と話して合意してから書く",
      "できない約束はしない。できなくなったら先に伝える",
    ],
  },
];

export const FIELD_MAX = 400;

export type Values = Record<string, string>;

function lines(text: string): string[] {
  return text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
}

export function hasContent(t: Template, values: Values): boolean {
  return t.fields.some((f) => lines(values[f.id] ?? "").length > 0);
}

/** The note, in the template's order, leaving out empty fields. Fixed wording; no AI. */
export function composeNote(t: Template, values: Values): string {
  const out = [t.heading];
  for (const f of t.fields) {
    const rows = lines(values[f.id] ?? "");
    if (!rows.length) continue;
    if (f.kind === "lines" && rows.length > 1) {
      out.push("", `【${f.label}】`, ...rows.map((r) => `・${r}`));
    } else {
      out.push("", `【${f.label}】${rows.join(" ")}`);
    }
  }
  return out.join("\n");
}

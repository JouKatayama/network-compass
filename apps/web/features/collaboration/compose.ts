// UI-24: a fixed template turns separate fields into a draft to copy. No AI, no server, no
// storage: what is typed stays in this tab until it is cleared or the page is left.

export type TemplateId = "share" | "request" | "consult" | "clarify";
export type Audience = "member" | "manager" | "stakeholder";
export type FieldId =
  | "purpose"
  | "facts"
  | "outcome"
  | "deadline"
  | "questions"
  | "alternatives"
  | "unknowns";

export type Fields = Record<FieldId, string>;

export const FIELD_MAX = 400;

export const EMPTY_FIELDS: Fields = {
  alternatives: "",
  deadline: "",
  facts: "",
  outcome: "",
  purpose: "",
  questions: "",
  unknowns: "",
};

export const AUDIENCES: readonly Audience[] = [
  "member",
  "manager",
  "stakeholder",
];

export const AUDIENCE_LABEL: Record<Audience, string> = {
  manager: "上司",
  member: "チームのメンバー",
  stakeholder: "関係者",
};

export interface Template {
  id: TemplateId;
  label: string;
  /** The first line of the draft. */
  opening: string;
  /** The fields this template uses, in the order they appear in the draft. */
  fields: readonly FieldId[];
  /** What the template reminds the writer of. Fixed text, not advice about anyone. */
  points: readonly string[];
}

export const TEMPLATES: readonly Template[] = [
  {
    fields: ["purpose", "facts", "unknowns", "outcome", "deadline"],
    id: "share",
    label: "情報の共有",
    opening: "共有です。",
    points: [
      "事実と、まだ確かでないことを分けて書く",
      "読んだ人に何をしてほしいかを書く",
    ],
  },
  {
    fields: ["purpose", "facts", "outcome", "deadline", "questions"],
    id: "request",
    label: "依頼",
    opening: "お願いがあります。",
    points: [
      "何を・いつまでに、を 1 つずつ書く",
      "断ってよいことが伝わるようにする",
    ],
  },
  {
    fields: [
      "purpose",
      "facts",
      "alternatives",
      "questions",
      "deadline",
      "unknowns",
    ],
    id: "consult",
    label: "判断の相談",
    opening: "判断について相談させてください。",
    points: [
      "選べる案を並べ、どれを選ぶかは相手に委ねる",
      "決めてほしい期限を書く",
    ],
  },
  {
    fields: ["purpose", "outcome", "questions", "unknowns", "deadline"],
    id: "clarify",
    label: "指示の確認",
    opening: "いただいた指示について、確認させてください。",
    points: ["自分の理解を書いてから質問する", "わからない点を 1 つずつ挙げる"],
  },
];

export const FIELD_LABEL: Record<FieldId, string> = {
  alternatives: "選べる案",
  deadline: "期限",
  facts: "事実",
  outcome: "期待する結果",
  purpose: "目的",
  questions: "質問",
  unknowns: "まだ確かでないこと",
};

const GREETING: Record<Audience, string> = {
  manager: "お疲れさまです。",
  member: "お疲れさまです。",
  stakeholder: "お世話になっております。",
};

/** Lines typed in a field, without blanks. */
function lines(text: string): string[] {
  return text
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l.length > 0);
}

/**
 * The draft for a template, from the fields that were filled in. Empty fields are left out; a
 * field with several lines becomes a bulleted list. The same input always gives the same draft.
 */
export function composeDraft(
  template: Template,
  audience: Audience,
  fields: Fields,
): string {
  const out = [GREETING[audience], template.opening];
  for (const id of template.fields) {
    const value = fields[id].trim();
    if (!value) continue;
    const parts = lines(value);
    if (id === "deadline") {
      out.push("", `【${FIELD_LABEL[id]}】${value}`);
    } else if (parts.length === 1) {
      out.push("", `【${FIELD_LABEL[id]}】`, parts[0]!);
    } else {
      out.push("", `【${FIELD_LABEL[id]}】`, ...parts.map((p) => `・${p}`));
    }
  }
  out.push("", "よろしくお願いします。");
  return out.join("\n");
}

/** True when at least one field the template uses has something in it. */
export function hasContent(template: Template, fields: Fields): boolean {
  return template.fields.some((id) => fields[id].trim().length > 0);
}

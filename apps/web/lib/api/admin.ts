// UI-36 Administration: what this deployment is set to, read only. Every switch here is an
// environment variable read on the server; nothing on this screen changes one. Nobody is counted:
// roles are listed with what they may do, never with how many people hold them.

import type { DfiRole } from "./dfi";
import type { TsteRole } from "./generated/types.gen";

export type FeatureId =
  | "tci"
  | "dfi"
  | "dfiAnalytics"
  | "journal"
  | "growth"
  | "capabilityGraph"
  | "tsteExtended"
  | "tsteReviewCycles";

export interface FeatureInfo {
  id: FeatureId;
  label: string;
  /** The environment variable that turns it on (the API has a switch of the same name). */
  env: string;
  /** The web endpoint that says whether it is on, and the key in its answer. */
  url: string;
  key: string;
}

export const FEATURES: readonly FeatureInfo[] = [
  {
    env: "NETWORK_COMPASS_TCI",
    id: "tci",
    key: "tci",
    label: "チーム・案件（Team Context）",
    url: "/api/tci/features",
  },
  {
    env: "NETWORK_COMPASS_DFI",
    id: "dfi",
    key: "dfi",
    label: "判断・業務継続（Decision Flow）",
    url: "/api/dfi/features",
  },
  {
    env: "NETWORK_COMPASS_DFI_ANALYTICS",
    id: "dfiAnalytics",
    key: "analytics",
    label: "判断の流れの集計（Decision Flow が有効なときだけ）",
    url: "/api/dfi/features",
  },
  {
    env: "NETWORK_COMPASS_JOURNAL",
    id: "journal",
    key: "journal",
    label: "学びのジャーナル",
    url: "/api/journal/features",
  },
  {
    env: "NETWORK_COMPASS_GROWTH",
    id: "growth",
    key: "growth",
    label: "成長のスタジオ",
    url: "/api/growth/features",
  },
  {
    env: "NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH",
    id: "capabilityGraph",
    key: "capabilityGraph",
    label: "チーム設計の根拠ネットワーク",
    url: "/api/tste/features",
  },
  {
    env: "NETWORK_COMPASS_TSTE_V3_SCENARIOS",
    id: "tsteExtended",
    key: "v3Scenarios",
    label: "チーム設計の S4〜S6（Opportunity・Resilience・Re:Align）",
    url: "/api/tste/features",
  },
  {
    env: "NETWORK_COMPASS_TSTE_REVIEW_CYCLES",
    id: "tsteReviewCycles",
    key: "reviewCycles",
    label: "チーム設計の週のレビュー調整",
    url: "/api/tste/features",
  },
];

export type FeatureStates = Record<FeatureId, boolean>;

/** Reads each switch once per endpoint. Anything that cannot be read counts as off. */
export async function fetchFeatureStates(
  signal?: AbortSignal,
): Promise<FeatureStates> {
  const urls = [...new Set(FEATURES.map((f) => f.url))];
  const bodies = new Map<string, Record<string, unknown>>();
  await Promise.all(
    urls.map(async (url) => {
      try {
        const res = await fetch(url, { signal });
        if (res.ok)
          bodies.set(url, (await res.json()) as Record<string, unknown>);
      } catch {
        // off
      }
    }),
  );
  const states = {} as FeatureStates;
  for (const f of FEATURES) states[f.id] = bodies.get(f.url)?.[f.key] === true;
  return states;
}

export interface RoleInfo<R extends string = string> {
  role: R;
  label: string;
  may: string;
}

export interface ContextRoles {
  id: "tste" | "dfi" | "tci" | "journal" | "growth";
  label: string;
  roles: readonly RoleInfo[];
}

// Said in words from each context's permission table (app/<context>/domain/governance.py).
const TSTE_ROLES: readonly RoleInfo<TsteRole>[] = [
  {
    label: "PL",
    may: "案の作成と比較、支援の依頼、判断の記録、書き出し、集計の閲覧（Staffing と同じ）",
    role: "pl",
  },
  {
    label: "Staffing",
    may: "案の作成と比較、支援の依頼、判断の記録、書き出し、集計の閲覧（PL と同じ）",
    role: "staffing",
  },
  {
    label: "メンバー",
    may: "本人の公開する情報の管理、届いた支援依頼への回答、判断の確認",
    role: "member",
  },
  {
    label: "T&O / HR",
    may: "案件と集計の閲覧（人ごと・案ごとの中身は見えない）",
    role: "tno_hr",
  },
  { label: "管理者", may: "データセットと監査の閲覧", role: "admin" },
];

const DFI_ROLES: readonly RoleInfo<DfiRole>[] = [
  {
    label: "メンバー",
    may: "判断の依頼と自分の依頼の修正、ルールの閲覧",
    role: "member",
  },
  {
    label: "PL",
    may: "メンバーの操作に加え、判断のレビュー、代行の閲覧、集計の閲覧、作業の計画",
    role: "pl",
  },
  {
    label: "同僚レビュー担当",
    may: "メンバーの操作に加え、判断のレビュー、代行の閲覧",
    role: "peer_reviewer",
  },
  {
    label: "スポンサー",
    may: "メンバーの操作に加え、判断のレビュー、代行の閲覧、集計の閲覧",
    role: "sponsor",
  },
  { label: "管理者", may: "監査の閲覧（依頼の中身は見えない）", role: "admin" },
];

const MEMBER_ONLY = (own: string): readonly RoleInfo[] => [
  { label: "メンバー", may: own, role: "member" },
  {
    label: "管理者",
    may: "監査の閲覧（誰の操作かは出ない）",
    role: "admin",
  },
];

export const ROLES: readonly ContextRoles[] = [
  { id: "tste", label: "チーム設計", roles: TSTE_ROLES },
  { id: "dfi", label: "判断・業務継続", roles: DFI_ROLES },
  {
    id: "tci",
    label: "チーム・案件",
    roles: MEMBER_ONLY(
      "所属する案件の文脈と資料の推薦の閲覧、反応、本人の設定と最初の 30 日の計画",
    ),
  },
  {
    id: "journal",
    label: "学びのジャーナル",
    roles: MEMBER_ONLY("本人の記録の読み書き・書き出し・削除"),
  },
  {
    id: "growth",
    label: "成長のスタジオ",
    roles: MEMBER_ONLY("本人の記録の読み書き・書き出し・削除"),
  },
];

/** Outside systems the product does not connect to. None is approved; none is shown as linked. */
export const NOT_CONNECTED: readonly string[] = [
  "人事・配置の仕組み（書き込みも読み取りもしない）",
  "Teams・メール・カレンダー（本文も予定も取り込まない）",
  "学習の記録の仕組み",
  "通知の配信（プッシュ・メール・Teams）",
];

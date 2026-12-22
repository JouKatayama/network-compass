"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchTciFeatures } from "../../lib/api/tci";

interface Category {
  name: string;
  state: string;
  note: string;
  href?: string;
}

// UI-26 lists the assets a member may reuse in their own projects, inside Team Context (D38). It
// is reachable only where Team Context is on; anything unreadable counts as off.
function assets(tciOn: boolean): Category {
  return tciOn
    ? {
        href: "/tci/assets",
        name: "資産",
        note: "参加している案件で再利用できる資産だけを、チーム・案件の画面で見られます。",
        state: "別の画面",
      }
    : {
        name: "資産",
        note: "参加している案件の資産は、チーム・案件の機能が有効な環境で見られます。この環境では有効になっていません。",
        state: "この環境では無効",
      };
}

const CATEGORIES = (tciOn: boolean): Category[] => [
  {
    name: "人",
    note: "この画面で、名前とスキルで探せます。",
    state: "できます",
  },
  {
    href: "/scout",
    name: "公開スキル",
    note: "スキルを選んで、公開している人を探します。",
    state: "別の画面",
  },
  {
    name: "コミュニティ",
    note: "コミュニティを探す機能は、まだありません。",
    state: "未実装",
  },
  {
    name: "知識",
    note: "知識を探す機能は、まだありません。案件の資料は、チーム・案件で、出典つきで見られます。",
    state: "未実装",
  },
  assets(tciOn),
  { name: "案件", note: "案件を探す機能は、まだありません。", state: "未実装" },
];

export function DiscoveryCategories() {
  const features = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["tci-features"],
    staleTime: Infinity,
  });
  const tciOn = features.data?.tci === true;
  return (
    <section
      aria-labelledby="discovery-categories"
      className="explore-categories"
    >
      <h2 id="discovery-categories">探せるもの</h2>
      <ul>
        {CATEGORIES(tciOn).map((c) => (
          <li data-testid="discovery-category" key={c.name}>
            <strong>{c.name}</strong>
            <span className="explore-category-state">（{c.state}）</span>{" "}
            {c.href ? <a href={c.href}>{c.note}</a> : c.note}
          </li>
        ))}
      </ul>
      <p className="explore-category-note">
        探すのは、公開されている情報の範囲だけです。スキルでの絞り込みは、本人が公開しているスキルだけが対象です。件数は、あなたに見える分だけを数えます。人気や閲覧数での並びは、ありません。
      </p>
    </section>
  );
}

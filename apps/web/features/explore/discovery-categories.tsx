const CATEGORIES: {
  name: string;
  state: string;
  note: string;
  href?: string;
}[] = [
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
  {
    name: "資産",
    note: "資産の登録が承認されていないため、探せません。",
    state: "未実装",
  },
  { name: "案件", note: "案件を探す機能は、まだありません。", state: "未実装" },
];

export function DiscoveryCategories() {
  return (
    <section
      aria-labelledby="discovery-categories"
      className="explore-categories"
    >
      <h2 id="discovery-categories">探せるもの</h2>
      <ul>
        {CATEGORIES.map((c) => (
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

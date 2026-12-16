"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  fetchTciAssets,
  fetchTciFeatures,
  tciErrorText,
  type AssetKind,
  type LibraryAsset,
} from "../../lib/api/tci";
import { AppRail } from "../shared/app-rail";
import { IdentitySwitch, useActor } from "./tci-workspace";

// UI-26: the assets a member may reuse in their own projects. The list comes from the server
// already narrowed to what this person may use; nothing here hides, ranks or counts anything else.
// No use counts, favourites or popularity: the order is project, kind, name.

type Filter = "all" | AssetKind;

const KIND_ORDER: readonly AssetKind[] = ["document", "template", "agent"];
const KIND_LABEL: Record<AssetKind, string> = {
  agent: "Agent",
  document: "資料",
  template: "テンプレート",
};

export const NO_FILE_REASON = "合成環境のため実ファイルはありません";
export const AGENT_NOTE =
  "Agent は作業の下書きを助けるものです。人の資格や判断の代わりではありません。";

/** How many of the shown items are of each kind. Counts only what is listed for this person. */
export function kindCounts(
  items: readonly LibraryAsset[],
): Record<Filter, number> {
  const counts: Record<Filter, number> = {
    agent: 0,
    all: items.length,
    document: 0,
    template: 0,
  };
  for (const item of items) counts[item.kind] += 1;
  return counts;
}

function AssetCard({ asset }: { asset: LibraryAsset }) {
  return (
    <li className="tste-card tci-asset" data-testid="tci-asset">
      <div className="tci-block-head">
        <h3>{asset.name}</h3>
        <span className="tste-tag">{asset.itemLabel}</span>
      </div>
      <dl className="tci-asset-facts">
        <dt>案件</dt>
        <dd>{asset.projectName}</dd>
        <dt>利用条件</dt>
        <dd>この案件の参加者が、案件の中で再利用できます</dd>
        <dt>管理者</dt>
        <dd className="tci-unconfirmed" data-testid="tci-asset-owner">
          情報未確認
        </dd>
        <dt>版・更新</dt>
        <dd>
          版 {asset.evidence.version}・更新 {asset.evidence.updatedAt}
        </dd>
        <dt>期限</dt>
        <dd data-testid="tci-asset-expiry">
          {asset.expiresAt ? `${asset.expiresAt} まで` : "期限の定めなし"}
        </dd>
        <dt>出典</dt>
        <dd>{asset.evidence.title}</dd>
      </dl>
      {asset.kind === "agent" ? (
        <p className="tste-muted tste-note" data-testid="tci-asset-agent-note">
          {AGENT_NOTE}
        </p>
      ) : null}
      <div className="tste-actions-row">
        <button
          aria-describedby={`tci-asset-nofile-${asset.assetId}`}
          disabled
          type="button"
        >
          ダウンロード
        </button>
        <span className="tste-muted" id={`tci-asset-nofile-${asset.assetId}`}>
          {NO_FILE_REASON}
        </span>
      </div>
    </li>
  );
}

function Library() {
  const actor = useActor();
  const [filter, setFilter] = useState<Filter>("all");
  const library = useQuery({
    queryFn: ({ signal }) => fetchTciAssets(signal),
    queryKey: ["tci-assets", actor],
    staleTime: 0,
  });
  if (library.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (library.isError)
    return (
      <p className="tste-error" role="alert">
        {tciErrorText(library.error, "使える資産を読み込めませんでした。")}
      </p>
    );
  const data = library.data;
  if (!data) return null;
  const counts = kindCounts(data.items);
  const shown =
    filter === "all" ? data.items : data.items.filter((a) => a.kind === filter);
  return (
    <>
      <div
        aria-label="種類で絞り込む"
        className="tste-actions-row tci-asset-filter"
        role="group"
      >
        {(["all", ...KIND_ORDER] as const).map((f) => (
          <button
            aria-pressed={filter === f}
            data-testid={`tci-asset-filter-${f}`}
            key={f}
            onClick={() => setFilter(f)}
            type="button"
          >
            {f === "all" ? "すべて" : KIND_LABEL[f]}（{counts[f]}）
          </button>
        ))}
      </div>
      {data.items.length === 0 ? (
        <p className="tste-card" data-testid="tci-asset-empty">
          いま参加している案件で、再利用できる資産はありません。
        </p>
      ) : shown.length === 0 ? (
        <p className="tste-muted" data-testid="tci-asset-empty-kind">
          この種類の資産はありません。
        </p>
      ) : (
        <ul className="tste-plain-list tci-asset-list">
          {shown.map((asset) => (
            <AssetCard asset={asset} key={asset.assetId} />
          ))}
        </ul>
      )}
      <p className="tste-muted tste-note">
        {data.asOf} 時点・規則 {data.policyVersion}。{data.disclaimer}
      </p>
    </>
  );
}

export function AssetLibraryView() {
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["tci-features"],
    staleTime: Infinity,
  });
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM CONTEXT · 使える資産</p>
            <h1>自分の案件で使える資産</h1>
            <IdentitySwitch />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>

        {enabled.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}

        {enabled.data && !enabled.data.tci ? (
          <p className="tste-card" role="note">
            この環境では、チームの文脈は、まだ有効になっていません。
          </p>
        ) : null}

        {enabled.data?.tci ? (
          <>
            <p className="tste-muted tste-note" data-testid="tci-asset-scope">
              参加している案件で、再利用が認められ、期限内で、出典が確かな資産だけを出します。使えないものは、ここには出ず、数にも入りません。並びは案件・種類・名前の順で、よく使われている順ではありません。
            </p>
            <Library />
          </>
        ) : null}
      </main>
    </div>
  );
}

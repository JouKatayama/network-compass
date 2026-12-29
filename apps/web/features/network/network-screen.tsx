"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type RefObject,
} from "react";
import { useSearchParams } from "next/navigation";
import type { ReactNode } from "react";

import type {
  GraphPersonNodeSchema,
  GraphProjectionSchema,
  PersonDetailSchema,
  PersonSearchResultSchema,
} from "../../lib/api/generated";
import {
  expandNetworkProjection,
  fetchNetworkProjection,
} from "../../lib/api/network";
import { AppRail } from "../shared/app-rail";
import { buildNetworkGraph } from "./graph/build-network-graph";
import { calculateDeterministicLayout } from "./graph/deterministic-layout";
import { calculateExpandedLayout } from "./graph/expanded-layout";
import { keepAddedPeople } from "./graph/keep-added-people";
import { NetworkGraphCanvas } from "./graph/network-graph-canvas";
import {
  addSearchResultToProjection,
  HARD_VISIBLE_LIMIT,
} from "./graph/search-projection";
import type {
  EdgeFilterCategory,
  NetworkGraphController,
  VisibleHopMode,
} from "./graph/types";
import { EDGE_STATE_COLORS } from "./graph/semantic-values";
import { PeopleSearch } from "./people-search";
import { PersonDetailDrawer } from "./person-detail-drawer";

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg aria-hidden="true" fill="none" viewBox="0 0 24 24">
      {children}
    </svg>
  );
}

function NetworkLoading() {
  const [slowLoad, setSlowLoad] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlowLoad(true), 10_000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div
      aria-busy="true"
      aria-label="ネットワークを読み込み中"
      className="graph-state loading-state"
    >
      <div className="loading-orbit">
        <span />
        <span />
        <span />
        <span />
      </div>
      <p>つながりを整理しています</p>
      {slowLoad ? (
        <small style={{ color: "#f87171" }}>
          読み込みが長時間かかっています。バックエンド(port
          8000)が起動しているか確認してください。 ブラウザのF12→Networkタブで
          /api/network のリクエスト状態を確認できます。
        </small>
      ) : (
        <small>あなたのネットワークを安全に読み込んでいます</small>
      )}
    </div>
  );
}

function NetworkError({ retry }: { retry(): void }) {
  return (
    <div className="graph-state error-state" role="alert">
      <div className="state-icon">!</div>
      <h2>ネットワークを表示できませんでした</h2>
      <p>接続を確認して、もう一度お試しください。</p>
      <button className="primary-button" onClick={retry} type="button">
        再読み込み
      </button>
    </div>
  );
}

function NetworkEmpty({ retry }: { retry(): void }) {
  return (
    <div className="graph-state empty-state">
      <div className="state-icon">◌</div>
      <h2>あなたのNetworkはここから始まります</h2>
      <p>表示できるつながりが増えると、ここに人との関係が広がります。</p>
      <button className="secondary-button" onClick={retry} type="button">
        更新する
      </button>
    </div>
  );
}

const EDGE_FILTER_ITEMS: Array<{
  category: EdgeFilterCategory;
  label: string;
  color: string;
}> = [
  { category: "CLOSE", label: "近いつながり", color: EDGE_STATE_COLORS.CLOSE },
  {
    category: "ACTIVE",
    label: "活発なつながり",
    color: EDGE_STATE_COLORS.ACTIVE,
  },
  { category: "WEAK", label: "薄いつながり", color: EDGE_STATE_COLORS.WEAK },
  { category: "DORMANT", label: "休眠中", color: EDGE_STATE_COLORS.DORMANT },
  { category: "NEW", label: "新しい", color: EDGE_STATE_COLORS.NEW },
  {
    category: "RECONNECTED",
    label: "再会",
    color: EDGE_STATE_COLORS.RECONNECTED,
  },
  { category: "POTENTIAL_PATH", label: "潜在パス", color: "#91a0b9" },
];

function RelationshipLegend({
  hiddenEdgeCategories,
  onToggleEdgeCategory,
}: {
  hiddenEdgeCategories: ReadonlySet<EdgeFilterCategory>;
  onToggleEdgeCategory(category: EdgeFilterCategory): void;
}) {
  return (
    <section
      aria-labelledby="relationship-legend-title"
      className="context-card legend-card"
    >
      <div className="context-card-heading">
        <span>表示の見かた</span>
        <span aria-hidden="true" className="card-heading-line" />
      </div>
      <h2 className="sr-only" id="relationship-legend-title">
        関係性の凡例
      </h2>
      <p className="legend-filter-hint">クリックでエッジを表示/非表示</p>
      <ul className="legend-list legend-list--filter">
        {EDGE_FILTER_ITEMS.map(({ category, label, color }) => {
          const visible = !hiddenEdgeCategories.has(category);
          return (
            <li key={category}>
              <button
                aria-pressed={visible}
                className="legend-filter-btn"
                onClick={() => onToggleEdgeCategory(category)}
                type="button"
              >
                <span
                  className="legend-edge-dot"
                  style={{ background: visible ? color : undefined }}
                />
                <span>{label}</span>
              </button>
            </li>
          );
        })}
      </ul>
      <ul className="legend-list legend-list--nodes">
        <li>
          <span className="legend-node legend-node-focal" />
          <span>あなた</span>
        </li>
        <li>
          <span className="legend-node legend-node-onehop" />
          <span>1-hop（直接のつながり）</span>
        </li>
        <li>
          <span className="legend-node legend-node-twohop" />
          <span>2-hop（潜在的なつながり）</span>
        </li>
        <li>
          <span className="legend-org-icon" aria-hidden="true">
            <svg fill="none" height="14" viewBox="0 0 24 24" width="14">
              <path
                d="M3 21h18M3 10h18M5 6l7-3 7 3M4 10v11M20 10v11M8 14v3m4-3v3m4-3v3"
                stroke="currentColor"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="1.5"
              />
            </svg>
          </span>
          <span>部署・組織</span>
        </li>
      </ul>
    </section>
  );
}

function ClusterContext({ projection }: { projection: GraphProjectionSchema }) {
  return (
    <section
      aria-labelledby="cluster-title"
      className="context-card cluster-card"
    >
      <div className="context-card-heading">
        <span>所属のまとまり</span>
        <span aria-hidden="true" className="card-heading-line" />
      </div>
      <h2 className="sr-only" id="cluster-title">
        所属のまとまり
      </h2>
      <p className="cluster-note">
        色のにじみは所属を示します。境界ではありません。
      </p>
      <ul className="cluster-list">
        {projection.clusters.map((cluster, index) => (
          <li key={cluster.id}>
            <span
              className={`cluster-swatch cluster-swatch-${(index % 6) + 1}`}
            />
            <span>{cluster.label}</span>
            <b>{cluster.memberCount}</b>
          </li>
        ))}
      </ul>
    </section>
  );
}

function CameraControls({
  controller,
}: {
  controller: RefObject<NetworkGraphController | null>;
}) {
  return (
    <div aria-label="グラフ表示操作" className="camera-controls" role="group">
      <button
        aria-label="拡大"
        onClick={() => controller.current?.zoomIn()}
        type="button"
      >
        ＋
      </button>
      <button
        aria-label="縮小"
        onClick={() => controller.current?.zoomOut()}
        type="button"
      >
        −
      </button>
      <span />
      <button
        aria-label="全体を表示"
        onClick={() => controller.current?.fit()}
        type="button"
      >
        <Icon>
          <path d="M8 3H3v5m13-5h5v5M8 21H3v-5m13 5h5v-5" />
        </Icon>
      </button>
      <button
        className="center-control"
        onClick={() => controller.current?.centerOnFocal()}
        type="button"
      >
        <Icon>
          <circle cx="12" cy="12" r="6" />
          <circle cx="12" cy="12" fill="currentColor" r="1.5" />
          <path d="M12 2v3m0 14v3M2 12h3m14 0h3" />
        </Icon>
        自分を中心に
      </button>
    </div>
  );
}

const RELATIONSHIP_STATE_LABELS: Record<string, string> = {
  ACTIVE: "今もつながっている",
  CLOSE: "近いつながり",
  DORMANT: "久しぶりのつながり",
  NEW: "新しいつながり",
  RECONNECTED: "再びつながった",
  WEAK: "ときどき思い出すつながり",
};

function NetworkStats({ projection }: { projection: GraphProjectionSchema }) {
  const oneHopNodes = projection.nodes.filter(
    (n) => n.personId !== projection.focalPersonId && !n.isPotential,
  );
  const activeCount = oneHopNodes.filter((n) =>
    ["ACTIVE", "CLOSE", "NEW"].includes(n.relationshipState ?? ""),
  ).length;
  const reconnectedCount = oneHopNodes.filter(
    (n) => n.relationshipState === "RECONNECTED",
  ).length;
  const dormantCount = oneHopNodes.filter((n) =>
    ["DORMANT", "WEAK"].includes(n.relationshipState ?? ""),
  ).length;

  const topClusters = [...projection.clusters]
    .sort((a, b) => b.memberCount - a.memberCount)
    .slice(0, 5);
  const maxClusterCount = topClusters[0]?.memberCount ?? 1;

  return (
    <div className="network-stats-row">
      <div className="network-stat-card">
        <h3>ネットワークの概要</h3>
        <div className="stat-overview">
          <div className="stat-overview-item">
            <b>{projection.meta.totalNetworkSize}</b>
            <span>人</span>
            <small>総ネットワーク</small>
          </div>
          <div className="stat-overview-item">
            <b>{projection.meta.oneHopCount}</b>
            <span>人</span>
            <small>直接のつながり(1-hop)</small>
          </div>
          <div className="stat-overview-item">
            <b>{projection.meta.twoHopCount}</b>
            <span>人</span>
            <small>潜在的なつながり(2-hop)</small>
          </div>
        </div>
      </div>

      <div className="network-stat-card">
        <h3>部門別の分布(1-hop)</h3>
        <ul className="stat-cluster-list">
          {topClusters.map((cluster, i) => (
            <li key={cluster.id}>
              <span
                className={`stat-cluster-dot stat-cluster-dot-${(i % 6) + 1}`}
              />
              <span className="stat-cluster-label">{cluster.label}</span>
              <div className="stat-cluster-bar-wrap">
                <div
                  className="stat-cluster-bar"
                  style={{
                    width: `${Math.round((cluster.memberCount / maxClusterCount) * 100)}%`,
                  }}
                />
              </div>
              <b>{cluster.memberCount}人</b>
            </li>
          ))}
        </ul>
      </div>

      <div className="network-stat-card">
        <h3>ステータス別(1-hop)</h3>
        <div className="stat-status-row">
          <div className="stat-status-item stat-status-active">
            <b>{activeCount}</b>
            <span>人</span>
            <small>つながりたい人</small>
          </div>
          <div className="stat-status-item stat-status-reconnect">
            <b>{reconnectedCount}</b>
            <span>人</span>
            <small>再びつながりたい人</small>
          </div>
          <div className="stat-status-item stat-status-dormant">
            <b>{dormantCount}</b>
            <span>人</span>
            <small>久しぶりのつながり</small>
          </div>
        </div>
      </div>
    </div>
  );
}

function HoverSummary({ node }: { node: GraphPersonNodeSchema }) {
  return (
    <div aria-live="polite" className="graph-hover-summary">
      <p>{node.isPotential ? "2-hop先の人" : "あなたのつながり"}</p>
      <b>{node.displayName}</b>
      <span>{node.shortRole ?? "役割情報は限定的です"}</span>
      <small>
        {node.relationshipState
          ? RELATIONSHIP_STATE_LABELS[node.relationshipState]
          : "つながり方を確認できます"}
        ・クリックで詳細
      </small>
    </div>
  );
}

function NetworkReady({
  focus,
  projection: initialProjection,
}: {
  /** A person named by the link that opened the page (?focus=…), opened in the drawer. */
  focus?: string | null;
  projection: GraphProjectionSchema;
}) {
  const queryClient = useQueryClient();
  const [hopMode, setHopMode] = useState<VisibleHopMode>("TWO_HOP");
  const [hiddenEdgeCategories, setHiddenEdgeCategories] = useState<
    ReadonlySet<EdgeFilterCategory>
  >(new Set());
  const [projection, setProjection] = useState(initialProjection);
  const [positions, setPositions] = useState(() =>
    calculateDeterministicLayout(
      initialProjection.nodes,
      initialProjection.edges,
      initialProjection.focalPersonId,
    ),
  );
  const [hoveredPersonId, setHoveredPersonId] = useState<string | null>(null);
  // A link from Home or Connect names the person to open (FR-NET-01.8, 02.13, 11.4). The
  // drawer asks the server, which answers only for someone this user may see.
  const [selectedPersonId, setSelectedPersonId] = useState<string | null>(() =>
    focus && focus !== initialProjection.focalPersonId ? focus : null,
  );
  const [emphasizedPathPersonIds, setEmphasizedPathPersonIds] = useState<
    ReadonlySet<string>
  >(new Set());
  const [announcement, setAnnouncement] = useState("");
  const [limitNotice, setLimitNotice] = useState<string | null>(null);
  const graphController = useRef<NetworkGraphController>(null);
  const focusBeforeDrawer = useRef<HTMLElement | null>(null);
  const model = useMemo(
    () => buildNetworkGraph(projection, hopMode, positions),
    [hopMode, positions, projection],
  );
  const visibleCount = model.graph.order;
  const nodeById = useMemo(
    () => new Map(projection.nodes.map((node) => [node.personId, node])),
    [projection.nodes],
  );
  const personNameById = useMemo(
    () =>
      new Map(
        projection.nodes.map((node) => [node.personId, node.displayName]),
      ),
    [projection.nodes],
  );

  const selectPerson = useCallback(
    (personId: string) => {
      if (personId === projection.focalPersonId) return;
      const focusedElement = document.activeElement;
      if (
        !selectedPersonId &&
        focusedElement instanceof HTMLElement &&
        focusedElement !== document.body
      ) {
        focusBeforeDrawer.current = focusedElement;
      }
      setSelectedPersonId(personId);
      setHoveredPersonId(null);
      setEmphasizedPathPersonIds(new Set());
      setAnnouncement(
        `${personNameById.get(personId) ?? "選択した人"}の詳細を開きました`,
      );
    },
    [personNameById, projection.focalPersonId, selectedPersonId],
  );

  const handleDetail = useCallback((detail: PersonDetailSchema | null) => {
    setEmphasizedPathPersonIds(new Set(detail?.connectionPaths[0] ?? []));
  }, []);

  const expansionMutation = useMutation({
    mutationFn: (personId: string) =>
      expandNetworkProjection({
        expandedFromPersonIds: projection.meta.expandedFromPersonIds ?? [],
        selectedPersonId: personId,
      }),
    onError: () => {
      setAnnouncement(
        "つながりを広げられませんでした。もう一度お試しください。",
      );
    },
    onSuccess: (expandedProjection, personId) => {
      const addedCount =
        expandedProjection.nodes.length - projection.nodes.length;
      setPositions((current) =>
        calculateExpandedLayout(
          current,
          expandedProjection.nodes,
          expandedProjection.edges,
          personId,
        ),
      );
      setProjection(expandedProjection);
      setHopMode("TWO_HOP");
      setAnnouncement(
        addedCount > 0
          ? `${addedCount}人のつながりを追加しました。既存の位置は維持されています。`
          : "この人から追加できる新しいつながりはありませんでした。",
      );
    },
  });

  const selectSearchResult = useCallback(
    (result: PersonSearchResultSchema) => {
      const augmented = addSearchResultToProjection(projection, result);
      if (augmented.projection !== projection) {
        setPositions((current) =>
          calculateExpandedLayout(
            current,
            augmented.projection.nodes,
            augmented.projection.edges,
            augmented.anchorPersonId,
          ),
        );
        setProjection(augmented.projection);
        setHopMode("TWO_HOP");
      }
      setLimitNotice(
        augmented.atLimit
          ? `表示できるのは${HARD_VISIBLE_LIMIT}人までのため、${result.person.displayName}さんは地図に足していません。詳細は開いています。`
          : null,
      );
      selectPerson(result.person.personId);
      window.setTimeout(
        () => graphController.current?.focusPerson(result.person.personId),
        60,
      );
    },
    [projection, selectPerson],
  );

  const graphSelectedPersonId =
    selectedPersonId && model.graph.hasNode(selectedPersonId)
      ? selectedPersonId
      : null;
  const hoveredNode = hoveredPersonId
    ? nodeById.get(hoveredPersonId)
    : undefined;
  const expandedPersonIds = new Set(
    projection.meta.expandedFromPersonIds ?? [],
  );
  const limitedProfileCount = projection.nodes.filter(
    (node) =>
      node.personId !== projection.focalPersonId && node.shortRole === null,
  ).length;

  const toggleEdgeCategory = useCallback((category: EdgeFilterCategory) => {
    setHiddenEdgeCategories((prev) => {
      const next = new Set(prev);
      if (next.has(category)) {
        next.delete(category);
      } else {
        next.add(category);
      }
      return next;
    });
  }, []);

  const closeDetail = () => {
    setSelectedPersonId(null);
    setEmphasizedPathPersonIds(new Set());
    setAnnouncement("詳細を閉じました。グラフの位置は変わっていません。");
    window.setTimeout(() => {
      const previous = focusBeforeDrawer.current;
      if (previous?.isConnected) previous.focus();
      else graphController.current?.focusCanvas?.();
      focusBeforeDrawer.current = null;
    }, 0);
  };

  const refreshAfterInteractionCapture = useCallback(async () => {
    const fetchedProjection = await fetchNetworkProjection();
    queryClient.setQueryData(["current-network"], fetchedProjection);
    const refreshedProjection = keepAddedPeople(fetchedProjection, projection);
    setPositions((current) =>
      calculateExpandedLayout(
        current,
        refreshedProjection.nodes,
        refreshedProjection.edges,
        selectedPersonId ?? refreshedProjection.focalPersonId,
      ),
    );
    setProjection(refreshedProjection);
    setAnnouncement(
      "接点を保存し、選択中の人物とネットワークを更新しました。既存の位置は維持されています。",
    );
  }, [projection, queryClient, selectedPersonId]);

  return (
    <>
      <div className="network-toolbar">
        <PeopleSearch onSelect={selectSearchResult} />
        <div
          className="hop-switch"
          role="group"
          aria-label="表示するつながりの範囲"
        >
          <button
            aria-pressed={hopMode === "ONE_HOP"}
            onClick={() => setHopMode("ONE_HOP")}
            type="button"
          >
            1-hop
          </button>
          <button
            aria-pressed={hopMode === "TWO_HOP"}
            onClick={() => setHopMode("TWO_HOP")}
            type="button"
          >
            2-hopまで
          </button>
        </div>
        <div
          aria-label={`${visibleCount}人を表示。全体${projection.meta.totalNetworkSize}人`}
          aria-live="polite"
          className="network-count"
        >
          <Icon>
            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
            <circle cx="9" cy="7" r="4" />
            <path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
          </Icon>
          <span>{visibleCount}人を表示</span>
          <span className="network-count-sep">/</span>
          <span>全体{projection.meta.totalNetworkSize}人</span>
        </div>
      </div>
      <div className="network-workspace">
        <section aria-labelledby="network-canvas-title" className="graph-panel">
          <h2 className="sr-only" id="network-canvas-title">
            つながりのグラフ
          </h2>
          <div className="graph-atmosphere" />
          <NetworkGraphCanvas
            emphasizedPathPersonIds={emphasizedPathPersonIds}
            hiddenEdgeCategories={hiddenEdgeCategories}
            hoveredPersonId={hoveredPersonId}
            model={model}
            onHoverPerson={setHoveredPersonId}
            onSelectPerson={selectPerson}
            ref={graphController}
            selectedPersonId={graphSelectedPersonId}
          />
          <div className="network-notices">
            {limitedProfileCount > 0 ? (
              <p className="network-notice" role="status">
                一部のプロフィール情報は限定的です。分かっている事実だけを表示しています。
              </p>
            ) : null}
            {limitNotice ? (
              <p className="network-notice" role="status">
                {limitNotice}
              </p>
            ) : null}
            {visibleCount >= 60 ? (
              <p className="network-notice large-network-notice" role="status">
                {visibleCount}
                人を表示しています。必要に応じて1-hop表示で見通しを整えられます。
              </p>
            ) : null}
          </div>
          {hoveredNode && !hoveredNode.isPotential ? (
            <HoverSummary node={hoveredNode} />
          ) : hoveredNode ? (
            <HoverSummary node={hoveredNode} />
          ) : null}
          <CameraControls controller={graphController} />
          <div className="canvas-hint">
            <span />
            ドラッグで移動 ・ スクロールで拡大縮小
          </div>
        </section>
        {selectedPersonId ? (
          <PersonDetailDrawer
            expanded={expandedPersonIds.has(selectedPersonId)}
            expansionError={
              expansionMutation.isError &&
              expansionMutation.variables === selectedPersonId
            }
            expanding={
              expansionMutation.isPending &&
              expansionMutation.variables === selectedPersonId
            }
            key={selectedPersonId}
            onClose={closeDetail}
            onDetail={handleDetail}
            onExpand={() => expansionMutation.mutate(selectedPersonId)}
            onInteractionCaptured={refreshAfterInteractionCapture}
            personId={selectedPersonId}
            personNameById={personNameById}
          />
        ) : (
          <aside aria-label="グラフの補足情報" className="network-context">
            <RelationshipLegend
              hiddenEdgeCategories={hiddenEdgeCategories}
              onToggleEdgeCategory={toggleEdgeCategory}
            />
            <ClusterContext projection={projection} />
            <div className="privacy-note">
              <Icon>
                <path d="M6 10V8a6 6 0 0 1 12 0v2m-13 0h14v11H5V10Z" />
                <path d="M12 14v3" />
              </Icon>
              <span>
                <b>あなただけのネットワーク</b>
                <small>関係性の表示は他の人には見えません</small>
              </span>
            </div>
          </aside>
        )}
      </div>
      <NetworkStats projection={projection} />
      <p aria-live="polite" className="sr-only">
        {announcement}
      </p>
      <p className="sr-only">
        あなたを含む{visibleCount}人を表示しています。1-hopは
        {projection.meta.oneHopCount}人、2-hopは{projection.meta.twoHopCount}
        人です。
      </p>
    </>
  );
}

export function NetworkScreen() {
  const params = useSearchParams();
  const focus = params?.get("focus") || null;
  const networkQuery = useQuery({
    queryFn: ({ signal }) => fetchNetworkProjection(signal),
    queryKey: ["current-network"],
  });

  return (
    <div className="app-shell">
      <AppRail />
      <main className="network-page">
        <header className="network-header">
          <div>
            <p className="page-kicker">PERSONAL NETWORK</p>
            <h1>My Network</h1>
            <p>人とのつながりを、思い出しやすい形で。</p>
          </div>
          <div className="header-status">
            <span />
            プライベート表示
          </div>
        </header>
        {networkQuery.isPending ? <NetworkLoading /> : null}
        {networkQuery.isError ? (
          <NetworkError retry={() => void networkQuery.refetch()} />
        ) : null}
        {networkQuery.data &&
        !networkQuery.data.nodes.some(
          (node) => node.personId !== networkQuery.data.focalPersonId,
        ) ? (
          <NetworkEmpty retry={() => void networkQuery.refetch()} />
        ) : null}
        {networkQuery.data &&
        networkQuery.data.nodes.some(
          (node) => node.personId !== networkQuery.data.focalPersonId,
        ) ? (
          <NetworkReady focus={focus} projection={networkQuery.data} />
        ) : null}
      </main>
    </div>
  );
}

import type { GraphProjectionSchema } from "../../../lib/api/generated";
import { HARD_VISIBLE_LIMIT } from "./search-projection";

// After a refresh (for example once a contact is saved) the server sends the initial
// projection again. The people the user added by expanding or searching must stay on the
// map (FR-NET-02.10): keep them, with the lines between them, up to the hard limit.
export function keepAddedPeople(
  refreshed: GraphProjectionSchema,
  current: GraphProjectionSchema,
): GraphProjectionSchema {
  const refreshedIds = new Set(refreshed.nodes.map((node) => node.personId));
  const room = Math.max(0, HARD_VISIBLE_LIMIT - refreshed.nodes.length);
  const kept = current.nodes
    .filter((node) => !refreshedIds.has(node.personId))
    .slice(0, room);
  if (kept.length === 0) {
    return {
      ...refreshed,
      meta: {
        ...refreshed.meta,
        expandedFromPersonIds: current.meta.expandedFromPersonIds ?? [],
      },
    };
  }

  const nodes = [...refreshed.nodes, ...kept];
  const visibleIds = new Set(nodes.map((node) => node.personId));
  const edgeKey = (source: string, target: string, type: string) =>
    `${source}|${target}|${type}`;
  const refreshedEdgeKeys = new Set(
    refreshed.edges.map((edge) =>
      edgeKey(edge.sourcePersonId, edge.targetPersonId, edge.edgeType),
    ),
  );
  const keptEdges = current.edges.filter(
    (edge) =>
      visibleIds.has(edge.sourcePersonId) &&
      visibleIds.has(edge.targetPersonId) &&
      !refreshedEdgeKeys.has(
        edgeKey(edge.sourcePersonId, edge.targetPersonId, edge.edgeType),
      ),
  );
  const refreshedClusterIds = new Set(
    refreshed.clusters.map((cluster) => cluster.id),
  );
  const keptClusterIds = new Set(kept.map((node) => node.clusterId));
  const keptClusters = current.clusters.filter(
    (cluster) =>
      keptClusterIds.has(cluster.id) && !refreshedClusterIds.has(cluster.id),
  );

  return {
    ...refreshed,
    clusters: [...refreshed.clusters, ...keptClusters],
    edges: [...refreshed.edges, ...keptEdges],
    meta: {
      ...refreshed.meta,
      expandedFromPersonIds: current.meta.expandedFromPersonIds ?? [],
      oneHopCount: nodes.filter((node) => node.hop === 1).length,
      twoHopCount: nodes.filter((node) => node.hop === 2).length,
      visibleNodeCount: nodes.length,
    },
    nodes,
  };
}

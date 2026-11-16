import Graph from "graphology";

import type { GraphProjectionSchema } from "../../../lib/api/generated";
import { calculateDeterministicLayout } from "./deterministic-layout";
import {
  FOCAL_NODE_COLOR,
  POTENTIAL_NODE_COLOR,
  clusterColor,
  edgeColorByRelationshipState,
  edgeWidth,
  nodeSize,
} from "./semantic-values";
import type {
  NetworkEdgeAttributes,
  NetworkGraph,
  NetworkGraphAttributes,
  NetworkGraphModel,
  NetworkNodeAttributes,
  VisibleHopMode,
} from "./types";


export function buildNetworkGraph(
  projection: GraphProjectionSchema,
  hopMode: VisibleHopMode,
  preservedPositions?: ReadonlyMap<string, { x: number; y: number }>,
): NetworkGraphModel {
  const positions =
    preservedPositions &&
    projection.nodes.every((node) => preservedPositions.has(node.personId))
      ? preservedPositions
      : calculateDeterministicLayout(
          projection.nodes,
          projection.edges,
          projection.focalPersonId,
        );
  const visibleNodes = projection.nodes.filter(
    (node) => hopMode === "TWO_HOP" || node.hop <= 1,
  );
  const visibleNodeIds = new Set(visibleNodes.map((node) => node.personId));
  const graph = new Graph<
    NetworkNodeAttributes,
    NetworkEdgeAttributes,
    NetworkGraphAttributes
  >({ multi: true, type: "undirected" }) as NetworkGraph;
  graph.setAttribute("focalPersonId", projection.focalPersonId);

  for (const node of visibleNodes) {
    const isFocal = node.personId === projection.focalPersonId;
    const position = positions.get(node.personId) ?? { x: 0, y: 0 };
    graph.addNode(node.personId, {
      avatarUrl: node.avatarUrl,
      clusterId: node.clusterId,
      color: isFocal
        ? FOCAL_NODE_COLOR
        : node.isPotential
          ? POTENTIAL_NODE_COLOR
          : clusterColor(node.clusterId),
      displayName: node.displayName,
      forceLabel: isFocal,
      hidden: false,
      highlighted: false,
      hop: node.hop,
      isFocal,
      isPotential: node.isPotential,
      label: isFocal ? "あなた" : node.displayName,
      relevance: node.relevance,
      relationshipState: node.relationshipState ?? null,
      shortRole: node.shortRole,
      size: nodeSize(node.relevance, isFocal, node.isPotential),
      type: "circle",
      x: position.x,
      y: position.y,
      zIndex: isFocal ? 3 : node.hop === 1 ? 2 : 1,
    });
  }

  projection.edges.forEach((edge, index) => {
    if (
      !visibleNodeIds.has(edge.sourcePersonId) ||
      !visibleNodeIds.has(edge.targetPersonId)
    ) {
      return;
    }
    const potential = edge.edgeType === "POTENTIAL_PATH";
    graph.addUndirectedEdgeWithKey(
      `${edge.edgeType}:${edge.sourcePersonId}:${edge.targetPersonId}:${index}`,
      edge.sourcePersonId,
      edge.targetPersonId,
      {
        color: edgeColorByRelationshipState(
          edge.relationshipState ?? null,
          edge.edgeType,
        ),
        edgeType: edge.edgeType,
        filteredOut: false,
        hidden: true,
        opacity: edge.opacity,
        relationshipState: edge.relationshipState ?? null,
        size: edgeWidth(edge.width),
        style: edge.style,
        type: "line",
        width: edge.width,
        zIndex: potential ? 0 : 1,
      },
    );
  });

  const allPositions = [...positions.values()];
  const xValues = allPositions.map((position) => position.x);
  const yValues = allPositions.map((position) => position.y);

  return {
    bounds: {
      x: [Math.min(...xValues, -1) - 0.5, Math.max(...xValues, 1) + 0.5],
      y: [Math.min(...yValues, -1) - 0.5, Math.max(...yValues, 1) + 0.5],
    },
    clusterLabels: new Map(
      projection.clusters.map((cluster) => [cluster.id, cluster.label]),
    ),
    graph,
    positions,
  };
}

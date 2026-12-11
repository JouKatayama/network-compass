"use client";

import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  type CSSProperties,
} from "react";
import type Sigma from "sigma";

import { attachCanvasLayers } from "./canvas-layers";
import {
  captureCameraState,
  createCameraController,
  restoreCameraState,
} from "./camera-controller";
import { attachGraphInteractionEvents } from "./interaction-controller";
import type {
  EdgeFilterCategory,
  NetworkEdgeAttributes,
  NetworkGraphAttributes,
  NetworkGraphController,
  NetworkGraphInteraction,
  NetworkGraphModel,
  NetworkNodeAttributes,
  NetworkCameraState,
} from "./types";

type NetworkSigma = Sigma<
  NetworkNodeAttributes,
  NetworkEdgeAttributes,
  NetworkGraphAttributes
>;

type NetworkGraphCanvasProps = {
  emphasizedPathPersonIds: ReadonlySet<string>;
  hiddenEdgeCategories: ReadonlySet<EdgeFilterCategory>;
  hoveredPersonId: string | null;
  model: NetworkGraphModel;
  onHoverPerson(personId: string | null): void;
  onSelectPerson(personId: string): void;
  selectedPersonId: string | null;
};

const containerStyle: CSSProperties = { height: "100%", width: "100%" };

export const NetworkGraphCanvas = forwardRef<
  NetworkGraphController,
  NetworkGraphCanvasProps
>(function NetworkGraphCanvas(
  {
    emphasizedPathPersonIds,
    hiddenEdgeCategories,
    hoveredPersonId,
    model,
    onHoverPerson,
    onSelectPerson,
    selectedPersonId,
  },
  ref,
) {
  const containerRef = useRef<HTMLDivElement>(null);
  const controllerRef = useRef<NetworkGraphController | null>(null);
  const rendererRef = useRef<NetworkSigma | null>(null);
  const cameraStateRef = useRef<NetworkCameraState | null>(null);
  const onHoverRef = useRef(onHoverPerson);
  const onSelectRef = useRef(onSelectPerson);
  const interactionRef = useRef<NetworkGraphInteraction>({
    emphasizedPathPersonIds,
    hoveredPersonId,
    selectedPersonId,
  });

  useEffect(() => {
    onHoverRef.current = onHoverPerson;
    onSelectRef.current = onSelectPerson;
  }, [onHoverPerson, onSelectPerson]);

  useEffect(() => {
    interactionRef.current = {
      emphasizedPathPersonIds,
      hoveredPersonId,
      selectedPersonId,
    };
    rendererRef.current?.refresh();
  }, [emphasizedPathPersonIds, hoveredPersonId, selectedPersonId]);

  useEffect(() => {
    const renderer = rendererRef.current;
    if (!renderer) return;
    const graph = renderer.getGraph();
    graph.forEachEdge((edge, attributes) => {
      const category =
        attributes.edgeType === "POTENTIAL_PATH"
          ? ("POTENTIAL_PATH" as const)
          : attributes.relationshipState;
      const filteredOut =
        category !== null && hiddenEdgeCategories.has(category);
      if (attributes.filteredOut !== filteredOut) {
        graph.setEdgeAttribute(edge, "filteredOut", filteredOut);
      }
    });
    renderer.refresh();
  }, [hiddenEdgeCategories]);

  useImperativeHandle(
    ref,
    () => ({
      centerOnFocal: () => controllerRef.current?.centerOnFocal(),
      fit: () => controllerRef.current?.fit(),
      focusCanvas: () => containerRef.current?.focus(),
      focusPerson: (personId) => controllerRef.current?.focusPerson(personId),
      zoomIn: () => controllerRef.current?.zoomIn(),
      zoomOut: () => controllerRef.current?.zoomOut(),
    }),
    [],
  );

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let disposed = false;
    let renderer: NetworkSigma | null = null;
    let detachLayers: (() => void) | null = null;
    let detachInteractions: (() => void) | null = null;
    let detachPhotoOverlay: (() => void) | null = null;

    async function initialize() {
      const { default: SigmaConstructor } = await import("sigma");
      if (disposed) return;
      renderer = new SigmaConstructor(model.graph, container!, {
        allowInvalidContainer: true,
        defaultEdgeType: "line",
        defaultNodeType: "circle",
        enableCameraPanning: true,
        enableCameraRotation: false,
        enableCameraZooming: true,
        hideEdgesOnMove: false,
        hideLabelsOnMove: true,
        labelColor: { color: "#eef3ff" },
        defaultDrawNodeHover: (context, data, settings) => {
          if (!data.label) return;
          const size = settings.labelSize;
          const font = settings.labelFont;
          const weight = settings.labelWeight;
          context.font = `${weight} ${size}px ${font}`;
          // White bubble (same shape as Sigma default)
          context.fillStyle = "#FFF";
          context.shadowOffsetX = 0;
          context.shadowOffsetY = 0;
          context.shadowBlur = 8;
          context.shadowColor = "#000";
          const PADDING = 2;
          const textWidth = context.measureText(data.label).width;
          const boxWidth = Math.round(textWidth + 5);
          const boxHeight = Math.round(size + 2 * PADDING);
          const radius = Math.max(data.size, size / 2) + PADDING;
          const angleRadian = Math.asin(boxHeight / 2 / radius);
          const xDeltaCoord = Math.sqrt(
            Math.abs(Math.pow(radius, 2) - Math.pow(boxHeight / 2, 2)),
          );
          context.beginPath();
          context.moveTo(data.x + xDeltaCoord, data.y + boxHeight / 2);
          context.lineTo(data.x + radius + boxWidth, data.y + boxHeight / 2);
          context.lineTo(data.x + radius + boxWidth, data.y - boxHeight / 2);
          context.lineTo(data.x + xDeltaCoord, data.y - boxHeight / 2);
          context.arc(data.x, data.y, radius, angleRadian, -angleRadian);
          context.closePath();
          context.fill();
          context.shadowBlur = 0;
          // Dark text readable on white background (overrides global labelColor)
          context.fillStyle = "#1a2035";
          context.fillText(
            data.label,
            data.x + data.size + 3,
            data.y + size / 3,
          );
        },
        labelDensity: 0.6,
        labelFont: "Inter, ui-sans-serif, system-ui, sans-serif",
        labelGridCellSize: 100,
        labelRenderedSizeThreshold: 3,
        labelSize: 12,
        labelWeight: "600",
        maxCameraRatio: 3.2,
        minCameraRatio: 0.24,
        nodeReducer: (node, attributes) => {
          const interaction = interactionRef.current;
          const selected = interaction.selectedPersonId;
          const hovered = interaction.hoveredPersonId === node;
          const inPath = interaction.emphasizedPathPersonIds.has(node);
          const related =
            selected !== null &&
            model.graph.hasNode(selected) &&
            (node === selected || model.graph.areNeighbors(node, selected));
          const faded = selected !== null && !related && !inPath;
          return {
            ...attributes,
            color: hovered
              ? "#c0aeff"
              : node === selected || inPath
                ? "#b59cff"
                : faded
                  ? "#344054"
                  : attributes.color,
            forceLabel: attributes.forceLabel || hovered || related || inPath,
            highlighted: hovered,
            label:
              container!.clientWidth < 640 &&
              !attributes.isFocal &&
              attributes.hop !== 1 &&
              !hovered &&
              node !== selected
                ? ""
                : attributes.label ||
                  (hovered || related || inPath ? attributes.displayName : ""),
            size:
              attributes.size *
              (node === selected ? 1.28 : hovered || inPath ? 1.16 : 1),
            zIndex:
              hovered || node === selected || inPath ? 12 : attributes.zIndex,
          };
        },
        renderEdgeLabels: false,
        renderLabels: true,
        stagePadding: 48,
        zIndex: true,
      });
      rendererRef.current = renderer;
      renderer.setCustomBBox(model.bounds);
      detachLayers = attachCanvasLayers(
        renderer,
        model.clusterLabels,
        () => interactionRef.current,
      );
      controllerRef.current = createCameraController(renderer);
      restoreCameraState(renderer, cameraStateRef.current);
      detachInteractions = attachGraphInteractionEvents(renderer, {
        onHoverPerson: (personId) => onHoverRef.current(personId),
        onSelectPerson: (personId) => onSelectRef.current(personId),
      });

      // SVG photo overlay — avoids canvas CORS taint issues entirely
      const svgNs = "http://www.w3.org/2000/svg";
      const photoSvg = document.createElementNS(svgNs, "svg") as SVGSVGElement;
      photoSvg.setAttribute("aria-hidden", "true");
      photoSvg.style.position = "absolute";
      photoSvg.style.inset = "0";
      photoSvg.style.width = "100%";
      photoSvg.style.height = "100%";
      photoSvg.style.pointerEvents = "none";
      photoSvg.style.overflow = "visible";
      photoSvg.style.zIndex = "5";
      container!.appendChild(photoSvg);

      type PhotoEls = {
        clip: SVGCircleElement;
        img: SVGImageElement;
        ring: SVGCircleElement;
      };
      const photoNodes = new Map<string, PhotoEls>();

      const updatePhotos = () => {
        if (disposed) return;
        const r = renderer;
        if (!r) return;
        const graph = r.getGraph();
        const cameraRatio = r.getCamera().ratio;
        const interaction = interactionRef.current;
        const selected = interaction.selectedPersonId;

        graph.forEachNode((node, attributes) => {
          if (!attributes.avatarUrl) return;
          const { x, y } = r.graphToViewport(attributes);
          // Sigma 3 default: zoomToSizeRatioFunction = Math.sqrt
          const radius = attributes.size / Math.sqrt(cameraRatio);

          let els = photoNodes.get(node);
          if (!els) {
            const clipId = `nc-clip-${node}`;
            const clipPath = document.createElementNS(svgNs, "clipPath");
            clipPath.id = clipId;
            const clip = document.createElementNS(
              svgNs,
              "circle",
            ) as SVGCircleElement;
            clipPath.appendChild(clip);
            photoSvg.appendChild(clipPath);

            const img = document.createElementNS(
              svgNs,
              "image",
            ) as SVGImageElement;
            img.setAttribute("clip-path", `url(#${clipId})`);
            img.setAttribute("preserveAspectRatio", "xMidYMid slice");
            img.setAttribute("href", attributes.avatarUrl);
            photoSvg.appendChild(img);

            const ring = document.createElementNS(
              svgNs,
              "circle",
            ) as SVGCircleElement;
            ring.setAttribute("fill", "none");
            photoSvg.appendChild(ring);

            els = { clip, img, ring };
            photoNodes.set(node, els);
          }

          const isFaded =
            selected !== null &&
            selected !== node &&
            !interaction.emphasizedPathPersonIds.has(node) &&
            !(graph.hasNode(selected) && graph.areNeighbors(node, selected));

          const { clip, img, ring } = els;
          clip.setAttribute("cx", String(x));
          clip.setAttribute("cy", String(y));
          clip.setAttribute("r", String(radius));

          img.setAttribute("x", String(x - radius));
          img.setAttribute("y", String(y - radius));
          img.setAttribute("width", String(radius * 2));
          img.setAttribute("height", String(radius * 2));
          img.setAttribute("opacity", isFaded ? "0.18" : "1");

          const isHovered = interaction.hoveredPersonId === node;
          const ringColor = attributes.isFocal
            ? "#ffffff"
            : selected === node || interaction.emphasizedPathPersonIds.has(node)
              ? "#b59cff"
              : isHovered
                ? "#c0aeff"
                : attributes.color;
          const ringWidth = attributes.isFocal
            ? "2.5"
            : isHovered
              ? "2.5"
              : "1.5";

          ring.setAttribute("cx", String(x));
          ring.setAttribute("cy", String(y));
          ring.setAttribute("r", String(radius));
          ring.setAttribute("stroke", ringColor);
          ring.setAttribute("stroke-width", ringWidth);
          ring.setAttribute("opacity", isFaded ? "0.18" : "0.8");
        });
      };

      renderer.on("afterRender", updatePhotos);
      renderer.on("resize", updatePhotos);

      detachPhotoOverlay = () => {
        renderer?.off("afterRender", updatePhotos);
        renderer?.off("resize", updatePhotos);
        photoSvg.remove();
      };
    }
    void initialize();

    return () => {
      disposed = true;
      if (renderer) cameraStateRef.current = captureCameraState(renderer);
      rendererRef.current = null;
      controllerRef.current = null;
      detachInteractions?.();
      detachLayers?.();
      detachPhotoOverlay?.();
      renderer?.kill();
    };
  }, [model]);

  return (
    <div
      aria-label="あなたを中心とした人のつながりのグラフ。ドラッグで移動、ホイールで拡大縮小できます。"
      className="network-graph-canvas"
      data-testid="network-graph-canvas"
      ref={containerRef}
      role="img"
      style={containerStyle}
      tabIndex={0}
    />
  );
});

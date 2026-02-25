import React, { useState, useEffect, useRef, useMemo } from 'react';

interface NetworkNode {
  id: string;
  name: string;
  level: number;
  value: number;
  x: number;
  y: number;
  connections: number;
  originalIndex?: number;
}

interface NetworkLink {
  source: string;
  target: string;
  value: number;
}

interface NetworkGraphProps {
  data?: {
    nodes: Array<{ name: string; level: number }>;
    links: Array<{ source: number; target: number; value: number }>;
  };
  isLoading?: boolean;
  isFetching?: boolean;
  height?: number;
  /**
   * Width in pixels. If undefined, the graph expands to fill the container using 100% width and
   * resizes automatically.
   */
  width?: number;
  /**
   * Callback fired when a node is selected. Returns the field/value pair that can be used to
   * further filter journey data ( field corresponds to the journeySteps entry at the node level ).
   */
  onNodeClick?: (filter: { field: string; value: string }) => void;
  journeySteps?: string[];
  /**
   * Current filter state to determine which nodes are active filters
   */
  currentFilters?: {
    intents?: string[];
    sub_intents?: string[];
    call_mediums?: string[];
    tags?: string[];
    reasons?: string[];
    resolution_statuses?: string[];
    statuses?: string[];
    sentiments?: string[];
  };
  volumeThreshold?: number;
  topNPerLevel?: number;
}

export const NetworkGraph = ({
  data,
  isLoading = false,
  isFetching = false,
  height = 600,
  width,
  onNodeClick,
  journeySteps = ['intent', 'call_medium', 'tag', 'resolution_status'],
  currentFilters,
  volumeThreshold = 1,
  topNPerLevel = 100,
}: NetworkGraphProps) => {
  const [nodes, setNodes] = useState<NetworkNode[]>([]);
  const [links, setLinks] = useState<NetworkLink[]>([]);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [tooltipPosition, setTooltipPosition] = useState({ x: 0, y: 0 });
  const [showTooltip, setShowTooltip] = useState(false);
  const [tooltipContent, setTooltipContent] = useState<
    (NetworkNode & { percentage?: string }) | null
  >(null);

  // New state for handling large datasets
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [nodesPerPage, setNodesPerPage] = useState<number>(50);

  // Full-width handling ---------------------------------------------------
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState<number | undefined>(width);

  // Observe container resize to keep the graph responsive
  useEffect(() => {
    if (width !== undefined) {
      // Fixed width passed; no need to listen for resize
      setContainerWidth(width);
      return;
    }

    const updateWidth = () => {
      if (containerRef.current) {
        // Get the full available width of the container
        const containerRect = containerRef.current.getBoundingClientRect();
        setContainerWidth(containerRect.width);
      }
    };

    updateWidth();

    const observer = new ResizeObserver(updateWidth);
    if (containerRef.current) observer.observe(containerRef.current);

    window.addEventListener('resize', updateWidth);

    return () => {
      observer.disconnect();
      window.removeEventListener('resize', updateWidth);
    };
  }, [width]);

  // Fallback to 1200px until measured
  const graphWidth = containerWidth ?? 1200;

  // Helper function to convert string to sentence case
  const stringToSentenceCase = (str: string) => {
    return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase().replace(/_/g, ' ');
  };

  // Color palette for different levels
  const colors = [
    '#ff6b6b', // red
    '#4ecdc4', // teal
    '#45b7d1', // blue
    '#96ceb4', // mint
    '#ffeaa7', // yellow
    '#dda0dd', // plum
    '#98d8c8', // mint green
    '#f7dc6f', // light yellow
    '#bb8fce', // light purple
    '#85c1e9', // light blue
    '#f8c471', // orange
    '#82e0aa', // light green
  ];

  // Helper function to darken a color
  const darkenColor = (color: string, amount: number = 0.3) => {
    // Convert hex to RGB
    const hex = color.replace('#', '');
    const r = parseInt(hex.substr(0, 2), 16);
    const g = parseInt(hex.substr(2, 2), 16);
    const b = parseInt(hex.substr(4, 2), 16);

    // Darken by reducing RGB values
    const darkR = Math.max(0, Math.floor(r * (1 - amount)));
    const darkG = Math.max(0, Math.floor(g * (1 - amount)));
    const darkB = Math.max(0, Math.floor(b * (1 - amount)));

    // Convert back to hex
    return `#${darkR.toString(16).padStart(2, '0')}${darkG.toString(16).padStart(2, '0')}${darkB.toString(16).padStart(2, '0')}`;
  };

  // Helper function to build level-to-field mapping based on journeySteps
  const buildLevelToFieldMapping = (forFilters: boolean = true) => {
    const mapping: Record<number, string> = {};
    journeySteps.forEach((step, level) => {
      if (forFilters) {
        // For filter fields (plural, matching currentFilters structure)
        switch (step) {
          case 'intent':
            mapping[level] = 'intents';
            break;
          case 'sub_intents':
            mapping[level] = 'sub_intents';
            break;
          case 'call_medium':
            mapping[level] = 'call_mediums';
            break;
          case 'tag':
            mapping[level] = 'tags';
            break;
          case 'resolution_status':
            mapping[level] = 'resolution_statuses';
            break;
          case 'status':
            mapping[level] = 'statuses';
            break;
          case 'sentiment':
            mapping[level] = 'sentiments';
            break;
          default:
            // For any unrecognized steps, try to map them directly
            const fieldKey = `${step}s`;
            mapping[level] = fieldKey;
            break;
        }
      } else {
        // For field names (singular, used in onNodeClick)
        switch (step) {
          case 'intent':
            mapping[level] = 'intent';
            break;
          case 'sub_intents':
            mapping[level] = 'sub_intents';
            break;
          case 'call_medium':
            mapping[level] = 'call_medium';
            break;
          case 'tag':
            mapping[level] = 'tag';
            break;
          case 'resolution_status':
            mapping[level] = 'resolution_status';
            break;
          case 'status':
            mapping[level] = 'status';
            break;
          case 'sentiment':
            mapping[level] = 'sentiment';
            break;
          default:
            mapping[level] = step;
            break;
        }
      }
    });
    return mapping;
  };

  // Process and filter data based on thresholds and pagination
  const processedData = useMemo(() => {
    if (!data || !data.nodes || !data.links) {
      return {
        nodes: [],
        links: [],
        totalNodes: 0,
        filteredNodes: 0,
        totalLinks: 0,
        filteredLinks: 0,
      };
    }

    // Calculate node values from links - corrected approach
    const nodeValues = new Map<number, number>();

    // Create a mapping from node names to indices
    const nodeNameToIndex = new Map<string, number>();
    data.nodes.forEach((node, index) => {
      nodeNameToIndex.set(node.name, index);
      nodeValues.set(index, 0);
    });

    // Filter out nodes with 0 values right at the start
    const validNodeIndices = new Set<number>();
    data.nodes.forEach((node, index) => {
      // Calculate node value based on incoming/outgoing links
      let nodeValue = 0;

      if (node.level === 0) {
        // Level 0 nodes: sum outgoing link values
        data.links.forEach((link) => {
          let sourceIndex: number | undefined;
          if (typeof link.source === 'string') {
            sourceIndex = nodeNameToIndex.get(link.source);
          } else {
            sourceIndex = link.source;
          }

          if (sourceIndex === index) {
            nodeValue += link.value;
          }
        });

        // Fallback: if no outgoing links, give minimum value or sum incoming
        if (nodeValue === 0) {
          data.links.forEach((link) => {
            let targetIndex: number | undefined;
            if (typeof link.target === 'string') {
              targetIndex = nodeNameToIndex.get(link.target);
            } else {
              targetIndex = link.target;
            }

            if (targetIndex === index) {
              nodeValue += link.value;
            }
          });

          // If still 0, give minimum value to ensure visibility
          if (nodeValue === 0) {
            nodeValue = 1;
          }
        }
      } else {
        // Other levels: sum incoming link values
        data.links.forEach((link) => {
          let targetIndex: number | undefined;
          if (typeof link.target === 'string') {
            targetIndex = nodeNameToIndex.get(link.target);
          } else {
            targetIndex = link.target;
          }

          if (targetIndex === index) {
            nodeValue += link.value;
          }
        });
      }

      // Only include nodes with values > 0
      if (nodeValue > 0) {
        validNodeIndices.add(index);
        nodeValues.set(index, nodeValue);
      }
    });

    // Filter data to only include valid nodes
    const filteredNodes = data.nodes.filter((_, index) => validNodeIndices.has(index));
    const filteredLinks = data.links.filter((link) => {
      let sourceIndex: number | undefined;
      let targetIndex: number | undefined;

      if (typeof link.source === 'string') {
        sourceIndex = nodeNameToIndex.get(link.source);
      } else {
        sourceIndex = link.source;
      }

      if (typeof link.target === 'string') {
        targetIndex = nodeNameToIndex.get(link.target);
      } else {
        targetIndex = link.target;
      }

      return (
        sourceIndex !== undefined &&
        targetIndex !== undefined &&
        validNodeIndices.has(sourceIndex) &&
        validNodeIndices.has(targetIndex)
      );
    });

    // Now work with the filtered data
    const hasActiveFilters =
      currentFilters &&
      Object.values(currentFilters).some((filter) => Array.isArray(filter) && filter.length > 0);

    // Filter nodes by volume threshold and top N per level
    const filteredNodesByThreshold = filteredNodes.filter((node, index) => {
      const nodeValue = nodeValues.get(index) || 0;
      return nodeValue >= volumeThreshold;
    });

    // Group nodes by level and get top N per level
    const nodesByLevel = new Map<number, Array<{ node: any; value: number; index: number }>>();
    filteredNodesByThreshold.forEach((node, index) => {
      const nodeValue = nodeValues.get(index) || 0;
      if (!nodesByLevel.has(node.level)) {
        nodesByLevel.set(node.level, []);
      }
      nodesByLevel.get(node.level)!.push({ node, value: nodeValue, index });
    });

    // Get top N nodes per level
    const topNFilteredNodes: Array<{ node: any; index: number }> = [];
    nodesByLevel.forEach((levelNodes) => {
      const sortedNodes = levelNodes.sort((a, b) => b.value - a.value).slice(0, topNPerLevel);
      topNFilteredNodes.push(
        ...sortedNodes.map((item) => ({
          node: item.node,
          index: item.index,
        })),
      );
    });

    // Get all links between the filtered nodes
    let finalLinks = filteredLinks.filter((link) => {
      let sourceIndex: number | undefined;
      let targetIndex: number | undefined;

      if (typeof link.source === 'string') {
        sourceIndex = nodeNameToIndex.get(link.source);
      } else {
        sourceIndex = link.source;
      }

      if (typeof link.target === 'string') {
        targetIndex = nodeNameToIndex.get(link.target);
      } else {
        targetIndex = link.target;
      }

      return (
        sourceIndex !== undefined &&
        targetIndex !== undefined &&
        topNFilteredNodes.some((item) => item.index === sourceIndex) &&
        topNFilteredNodes.some((item) => item.index === targetIndex)
      );
    });

    // --------------------------------------------------
    // Determine which nodes are actively filtered by the user
    // --------------------------------------------------
    const activeFilterNodeIndices = new Set<number>();
    const activeFilterLevels = new Set<number>();

    if (currentFilters) {
      // Create a dynamic field mapping based on journeySteps order
      const levelToFieldMapping = buildLevelToFieldMapping(true);

      data.nodes.forEach((node, idx) => {
        // Use dynamic level-based mapping instead of hardcoded mapping
        const filterField = levelToFieldMapping[node.level];

        if (
          filterField &&
          Array.isArray(currentFilters[filterField as keyof typeof currentFilters]) &&
          currentFilters[filterField as keyof typeof currentFilters]!.length > 0
        ) {
          if (currentFilters[filterField as keyof typeof currentFilters]!.includes(node.name)) {
            activeFilterNodeIndices.add(idx);
            activeFilterLevels.add(node.level);
          }
        }
      });
    }

    let finalNodes: Array<{ node: any; index: number }>;

    if (hasActiveFilters) {
      // --------------------------------------------------
      // Path mode starting from the actively filtered nodes
      // --------------------------------------------------
      const pathNodeIndices = new Set(activeFilterNodeIndices);
      const visitedLevels = new Set<number>();

      // First, identify which levels we're starting from
      activeFilterNodeIndices.forEach((index) => {
        const node = data.nodes[index];
        if (node) {
          visitedLevels.add(node.level);
        }
      });

      // Expand to include all nodes in the path, but only forward (higher levels)
      // This prevents nodes from appearing at multiple levels
      let expanded = true;
      while (expanded) {
        expanded = false;
        data.links.forEach((link) => {
          let sourceIndex: number | undefined;
          let targetIndex: number | undefined;

          if (typeof link.source === 'string') {
            sourceIndex = nodeNameToIndex.get(link.source);
          } else {
            sourceIndex = link.source;
          }

          if (typeof link.target === 'string') {
            targetIndex = nodeNameToIndex.get(link.target);
          } else {
            targetIndex = link.target;
          }

          if (sourceIndex !== undefined && targetIndex !== undefined) {
            const sourceNode = data.nodes[sourceIndex];
            const targetNode = data.nodes[targetIndex];

            if (sourceNode && targetNode) {
              // Only expand forward (source level < target level) to maintain journey flow
              if (sourceNode.level < targetNode.level) {
                // If source is in our path, add the target (but only if it has a meaningful value)
                if (pathNodeIndices.has(sourceIndex) && !pathNodeIndices.has(targetIndex)) {
                  const targetValue = nodeValues.get(targetIndex) || 0;
                  // Only include nodes with values > 0
                  if (targetValue > 0) {
                    pathNodeIndices.add(targetIndex);
                    visitedLevels.add(targetNode.level);
                    expanded = true;
                  }
                }
              }
            }
          }
        });
      }

      // Get all nodes in the path, ensuring they're at their correct level
      // CRITICAL: For levels that have active filters, ONLY show the filtered nodes
      // For other levels, apply top N per level filtering to prevent clutter
      finalNodes = data.nodes
        .filter((_, index) => {
          if (pathNodeIndices.has(index)) {
            const node = data.nodes[index];
            const nodeValue = nodeValues.get(index) || 0;

            // Never show nodes with 0 values
            if (nodeValue === 0) {
              return false;
            }

            // If this level has active filters, only show the filtered nodes
            if (activeFilterLevels.has(node.level)) {
              return activeFilterNodeIndices.has(index);
            }
            // For other levels, apply volume threshold first, then we'll filter by top N below
            return nodeValue >= volumeThreshold;
          }
          return false;
        })
        .map((node, arrayIndex) => ({
          node,
          index: data.nodes.indexOf(node),
        }));

      // Apply top N per level filtering to non-filtered levels to prevent clutter
      const nodesByLevel = new Map<number, Array<{ node: any; value: number; index: number }>>();

      // Group nodes by level and calculate their values
      finalNodes.forEach((item) => {
        const node = item.node;
        const nodeValue = nodeValues.get(item.index) || 0;
        if (!nodesByLevel.has(node.level)) {
          nodesByLevel.set(node.level, []);
        }
        nodesByLevel.get(node.level)!.push({ node, value: nodeValue, index: item.index });
      });

      // Apply top N per level filtering to non-filtered levels
      const topNFilteredNodes: Array<{ node: any; index: number }> = [];
      nodesByLevel.forEach((levelNodes, level) => {
        if (activeFilterLevels.has(level)) {
          // For filtered levels, keep all filtered nodes (but still exclude 0 values)
          const filteredNodesAtLevel = levelNodes.filter(
            (item) => activeFilterNodeIndices.has(item.index) && item.value > 0,
          );
          topNFilteredNodes.push(...filteredNodesAtLevel);
        } else {
          // For non-filtered levels, apply top N per level AND volume threshold
          const volumeFilteredNodes = levelNodes.filter((item) => item.value >= volumeThreshold);
          const sortedNodes = volumeFilteredNodes
            .sort((a, b) => b.value - a.value)
            .slice(0, topNPerLevel);
          topNFilteredNodes.push(
            ...sortedNodes.map((item) => ({
              node: item.node,
              index: item.index,
            })),
          );
        }
      });

      finalNodes = topNFilteredNodes;

      // Final safety check: ensure no 0-value nodes make it through
      finalNodes = finalNodes.filter((item) => {
        const nodeValue = nodeValues.get(item.index) || 0;
        return nodeValue > 0;
      });

      // Get all links between path nodes - but also include links to/from volume-filtered nodes
      // This ensures we don't lose connections due to volume filtering
      const finalNodeIndices = new Set(finalNodes.map((item) => item.index));
      finalLinks = data.links.filter((link) => {
        let sourceIndex: number | undefined;
        let targetIndex: number | undefined;

        if (typeof link.source === 'string') {
          sourceIndex = nodeNameToIndex.get(link.source);
        } else {
          sourceIndex = link.source;
        }

        if (typeof link.target === 'string') {
          targetIndex = nodeNameToIndex.get(link.target);
        } else {
          targetIndex = link.target;
        }

        return (
          sourceIndex !== undefined &&
          targetIndex !== undefined &&
          finalNodeIndices.has(sourceIndex) &&
          finalNodeIndices.has(targetIndex)
        );
      });
    } else {
      // No active filters - just show filtered nodes based on volume threshold
      finalNodes = topNFilteredNodes;
      // finalLinks is already set above
    }

    return {
      nodes: finalNodes.map((item) => ({ ...item.node, originalIndex: item.index })),
      links: finalLinks,
      totalNodes: data.nodes.length,
      totalLinks: data.links.length,
      filteredNodes: finalNodes.length,
      filteredLinks: finalLinks.length,
    };
  }, [data, volumeThreshold, topNPerLevel, currentFilters]);

  // Transform data and create layout
  useEffect(() => {
    if (!processedData || !processedData.nodes || !processedData.links || !graphWidth) {
      setNodes([]);
      setLinks([]);
      return;
    }

    // Create network nodes with calculated positions
    const networkNodes: NetworkNode[] = processedData.nodes
      .map((node, index) => {
        const incomingLinks = processedData.links.filter(
          (link) => link.target === node.originalIndex,
        );
        const outgoingLinks = processedData.links.filter(
          (link) => link.source === node.originalIndex,
        );

        // For level 0 nodes (first level), use outgoing links value
        // For other levels, use incoming links value (which represents the flow from previous level)
        const totalValue =
          node.level === 0
            ? outgoingLinks.reduce((sum, link) => sum + link.value, 0)
            : incomingLinks.reduce((sum, link) => sum + link.value, 0);

        // Position nodes in a grid-like layout based on level
        // Handle gaps in levels when filtering by creating a proper level mapping
        const visibleLevels = Array.from(new Set(processedData.nodes.map((n) => n.level))).sort(
          (a, b) => a - b,
        );
        const levelWidth = graphWidth / visibleLevels.length;
        const nodesInLevel = processedData.nodes.filter((n) => n.level === node.level).length;

        // Calculate the actual index of this node within its level (0-based)
        const nodesAtSameLevel = processedData.nodes.filter((n) => n.level === node.level);
        const nodeIndexInLevel = nodesAtSameLevel.findIndex(
          (n) => n.originalIndex === node.originalIndex,
        );

        // Position nodes based on their position in the visible levels array
        const levelIndex = visibleLevels.indexOf(node.level);
        const x = levelIndex * levelWidth + levelWidth / 2;
        const y = (height / (nodesInLevel + 1)) * (nodeIndexInLevel + 1);

        return {
          id: `node-${node.originalIndex}`,
          name: node.name,
          level: node.level,
          value: totalValue,
          x: Math.max(50, Math.min(graphWidth - 50, x)),
          y: Math.max(50, Math.min(height - 50, y)),
          connections: incomingLinks.length + outgoingLinks.length,
        };
      })
      // Filter out nodes where totalValue is 0 (no meaningful data)
      .filter((n) => n.value > 0);

    // Create network links
    const networkLinks: NetworkLink[] = processedData.links
      .filter((link) => link.value > 0)
      .map((link) => ({
        source: `node-${link.source}`,
        target: `node-${link.target}`,
        value: link.value,
      }));

    setNodes(networkNodes);
    setLinks(networkLinks);
  }, [processedData, graphWidth, height, journeySteps.length]);

  // Get node radius based on value
  const getNodeRadius = (node: NetworkNode) => {
    if (nodes.length === 0) return 10;
    const minRadius = 8;
    const maxRadius = 40;
    const maxValue = Math.max(...nodes.map((n) => n.value)) || 1;
    return minRadius + (node.value / maxValue) * (maxRadius - minRadius);
  };

  // Get connected node IDs
  const getConnectedNodes = (nodeId: string) => {
    return links
      .filter((link) => link.source === nodeId || link.target === nodeId)
      .map((link) => (link.source === nodeId ? link.target : link.source));
  };

  // Check if a node is an active filter
  const isNodeActiveFilter = (node: NetworkNode) => {
    if (!currentFilters) return false;

    // Use the same level-based mapping for consistency
    const levelToFieldMapping = buildLevelToFieldMapping(true);

    const filterField = levelToFieldMapping[node.level];
    if (!filterField || !currentFilters[filterField as keyof typeof currentFilters]) return false;

    return currentFilters[filterField as keyof typeof currentFilters]?.includes(node.name) || false;
  };

  // Handle node click
  const handleNodeClick = (node: NetworkNode, event: React.MouseEvent) => {
    event.stopPropagation();
    setSelectedNode(selectedNode === node.id ? null : node.id);

    // Hide tooltip when node is clicked
    setShowTooltip(false);
    setTooltipContent(null);

    // Use level-based mapping for consistency
    const levelToFieldMapping = buildLevelToFieldMapping(false);

    const field = levelToFieldMapping[node.level] ?? `level_${node.level}`;
    onNodeClick?.({ field, value: node.name });
  };

  // Handle node hover
  const handleNodeHover = (node: NetworkNode, event: React.MouseEvent) => {
    setHoveredNode(node.id);
    setTooltipContent(node);
    setShowTooltip(true);

    // Calculate percentage within the same level
    const nodesInSameLevel = nodes.filter((n) => n.level === node.level);
    const levelTotalValue = nodesInSameLevel.reduce((sum, n) => sum + n.value, 0);
    const percentage =
      levelTotalValue > 0 ? ((node.value / levelTotalValue) * 100).toFixed(1) : '0';
    setTooltipContent({ ...node, percentage });

    // Position tooltip next to the node
    const rect = event.currentTarget.getBoundingClientRect();
    const containerRect = containerRef.current?.getBoundingClientRect();

    if (containerRect) {
      const tooltipX = event.clientX - containerRect.left;
      const tooltipY = event.clientY - containerRect.top;

      // Calculate tooltip dimensions (approximate)
      const tooltipWidth = 200;
      const tooltipHeight = 120;
      const offset = 15;

      // Adjust position to prevent going off-screen
      let adjustedX = tooltipX + offset;
      let adjustedY = tooltipY - tooltipHeight / 2;

      // Check right edge
      if (adjustedX + tooltipWidth > containerRect.width) {
        adjustedX = tooltipX - tooltipWidth - offset;
      }

      // Check left edge
      if (adjustedX < 0) {
        adjustedX = offset;
      }

      // Check bottom edge
      if (adjustedY + tooltipHeight > containerRect.height) {
        adjustedY = containerRect.height - tooltipHeight - offset;
      }

      // Check top edge
      if (adjustedY < 0) {
        adjustedY = offset;
      }

      setTooltipPosition({
        x: adjustedX,
        y: adjustedY,
      });
    }
  };

  // Handle mouse leave
  const handleMouseLeave = () => {
    setHoveredNode(null);
    setShowTooltip(false);
    setTooltipContent(null);
  };

  const connectedToHovered = hoveredNode ? getConnectedNodes(hoveredNode) : [];
  const connectedToSelected = selectedNode ? getConnectedNodes(selectedNode) : [];

  return (
    <div className="mb-12 overflow-hidden h-full w-full relative">
      <div
        ref={containerRef}
        className={`relative rounded-lg border transition-all duration-500 ease-in-out w-full ${
          isLoading ? 'opacity-75' : 'opacity-100'
        }`}
        style={{ height }}
      >
        <svg width="100%" height={height} className="w-full h-full">
          {/* Gradients for link colouring */}
          <defs>
            {links.map((link, index) => {
              const sourceNode = nodes.find((n) => n.id === link.source);
              const targetNode = nodes.find((n) => n.id === link.target);
              if (!sourceNode || !targetNode) return null;
              const sourceColor = colors[sourceNode.level % colors.length];
              const targetColor = colors[targetNode.level % colors.length];

              return (
                <linearGradient
                  key={`grad-${index}`}
                  id={`grad-${index}`}
                  gradientUnits="userSpaceOnUse"
                  x1={sourceNode.x}
                  y1={sourceNode.y}
                  x2={targetNode.x}
                  y2={targetNode.y}
                >
                  <stop offset="0%" stopColor={sourceColor} />
                  <stop offset="100%" stopColor={targetColor} />
                </linearGradient>
              );
            })}
          </defs>
          {/* Links */}
          <g>
            {links.map((link, index) => {
              const sourceNode = nodes.find((n) => n.id === link.source);
              const targetNode = nodes.find((n) => n.id === link.target);

              if (!sourceNode || !targetNode) return null;

              const isHighlighted =
                hoveredNode === link.source ||
                hoveredNode === link.target ||
                selectedNode === link.source ||
                selectedNode === link.target;

              const strokeWidth = Math.max(1, Math.min(5, link.value / 20));

              return (
                <line
                  key={`link-${index}`}
                  x1={sourceNode.x}
                  y1={sourceNode.y}
                  x2={targetNode.x}
                  y2={targetNode.y}
                  stroke={isHighlighted ? `url(#grad-${index})` : `url(#grad-${index})`}
                  strokeWidth={isHighlighted ? strokeWidth * 2 : strokeWidth}
                  strokeOpacity={isHighlighted ? 0.8 : 0.4}
                  className="transition-all duration-300"
                />
              );
            })}
          </g>

          {/* Nodes */}
          <g>
            {nodes.map((node) => {
              const radius = getNodeRadius(node);
              const isHovered = hoveredNode === node.id;
              const isSelected = selectedNode === node.id;
              const isConnected =
                connectedToHovered.includes(node.id) || connectedToSelected.includes(node.id);
              const isActiveFilter = isNodeActiveFilter(node);
              const nodeColor = colors[node.level % colors.length];

              return (
                <g key={node.id}>
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={radius}
                    fill={nodeColor}
                    fillOpacity={isHovered || isSelected || isConnected ? 0.9 : 0.7}
                    stroke={
                      isActiveFilter
                        ? darkenColor(nodeColor) // Darken the node's color for active filters
                        : isSelected
                          ? '#333'
                          : isHovered
                            ? '#666'
                            : 'white'
                    }
                    strokeWidth={
                      isActiveFilter
                        ? 4 // Thicker stroke for active filters
                        : isSelected
                          ? 3
                          : isHovered
                            ? 2
                            : 1
                    }
                    className="cursor-pointer transition-all duration-300 hover:fill-opacity-90"
                    onMouseEnter={(e) => handleNodeHover(node, e)}
                    onMouseLeave={handleMouseLeave}
                    onClick={(e) => handleNodeClick(node, e)}
                  />

                  {/* Always render node labels so every circle is named */}
                  {
                    <text
                      x={node.x}
                      y={node.y + radius + 15}
                      textAnchor="middle"
                      fontSize={radius > 18 ? '12' : '10'}
                      className="pointer-events-none font-medium transition-all duration-300 fill-primary"
                    >
                      {stringToSentenceCase(node.name)}
                    </text>
                  }
                </g>
              );
            })}
          </g>
        </svg>

        {/* Journey Steps Key - moved inside the border */}
        <div className="absolute bottom-2 left-2 flex gap-2 flex-wrap mt-8">
          {journeySteps.map((step, index) => (
            <div key={index} className="flex align-middle items-center gap-1 px-2 py-1">
              <div
                className="w-3 h-3 rounded-full"
                style={{ backgroundColor: colors[index % colors.length] }}
              />
              <div className="text-xs font-medium text-primary">{stringToSentenceCase(step)}</div>
              {index + 1 !== journeySteps.length && (
                <div className="text-primary ml-3 -mr-1 text-xs">{'→'}</div>
              )}
            </div>
          ))}
        </div>

        {/* Total Tickets Display - bottom right corner */}
        <div className="absolute bottom-2 right-2 px-3 py-1 bg-background/80 backdrop-blur-sm rounded-lg border border-border/40">
          <div className="text-xs font-medium text-primary">
            Total Tickets:{' '}
            {nodes
              .filter((node) => node.level === 0)
              .reduce((sum, node) => sum + node.value, 0)
              .toLocaleString()}
          </div>
        </div>

        {/* Custom Tooltip */}
        {showTooltip && tooltipContent && (
          <div
            className="absolute pointer-events-none z-50 rounded-lg border border-border/40 bg-background p-2 shadow-xl backdrop-blur-sm"
            style={{
              left: tooltipPosition.x,
              top: tooltipPosition.y,
              maxWidth: '200px',
            }}
          >
            <div className="mb-2 text-xs font-medium text-muted-foreground">
              {stringToSentenceCase(tooltipContent.name)}
            </div>
            <div className="flex items-center gap-2 py-1">
              <div
                className="h-2 w-2 rounded-full"
                style={{
                  backgroundColor: colors[tooltipContent.level % colors.length],
                }}
              />
              <span className="text-xs font-medium">Value:</span>
              <span className="text-xs text-muted-foreground">
                {tooltipContent.value.toLocaleString()}
              </span>
            </div>
            <div className="flex items-center gap-2 py-1">
              <div className="h-2 w-2 rounded-full bg-transparent" />
              <span className="text-xs font-medium">Percentage:</span>
              <span className="text-xs text-muted-foreground">{tooltipContent.percentage}%</span>
            </div>
            <div className="flex items-center gap-2 py-1">
              <div className="h-2 w-2 rounded-full bg-transparent" />
              <span className="text-xs font-medium">Connections:</span>
              <span className="text-xs text-muted-foreground">{tooltipContent.connections}</span>
            </div>
            <div className="flex items-center gap-2 py-1">
              <div className="h-2 w-2 rounded-full bg-transparent" />
              <span className="text-xs font-medium">Level:</span>
              <span className="text-xs text-muted-foreground">{tooltipContent.level}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

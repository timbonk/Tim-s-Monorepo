import React, { useState } from 'react';
import { Sankey, Rectangle, ResponsiveContainer } from 'recharts';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { NoResults } from '@/components/charts/components/NoResults';
import { ChartTooltip } from '@/components/charts/components/ChartTooltip';
import { SankeyData } from '../types';
import { AVAILABLE_JOURNEY_STEPS } from '../constants';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';

interface SankeyChartProps {
  data?: SankeyData;
  isLoading?: boolean;
  height?: number;
  journeySteps?: string[];
}

export const SankeyChart = ({
  data,
  isLoading = false,
  height = 400,
  journeySteps = ['intent', 'call_medium', 'tag', 'resolution_status'],
}: SankeyChartProps) => {
  const [hoveredNode, setHoveredNode] = useState<number | null>(null);
  const [hoveredLink, setHoveredLink] = useState<number | null>(null);
  const [tooltipPosition, setTooltipPosition] = useState({ x: 0, y: 0 });
  const [tooltipData, setTooltipData] = useState<any[]>([]);

  // Transform the data into the format Recharts Sankey expects
  const sankeyData = React.useMemo(() => {
    if (!data || !data.nodes || !data.links || data.nodes.length === 0) {
      console.log('No sankey data available');
      return { nodes: [], links: [] };
    }

    console.log('Original sankey data:', data);

    // Transform nodes to include name property and ensure proper indexing
    const nodes = data.nodes.map((node, index) => ({
      name: node.name,
      level: node.level,
      // Add node index to ensure proper referencing
      nodeId: index,
    }));

    // Transform links to match Recharts format - ensure source/target are valid indices
    const links = data.links
      .filter(
        (link) =>
          link.source >= 0 &&
          link.target >= 0 &&
          link.source < nodes.length &&
          link.target < nodes.length &&
          link.value > 0,
      )
      .map((link) => ({
        source: link.source,
        target: link.target,
        value: link.value,
      }));

    console.log('Transformed sankey data:', { nodes, links });

    return { nodes, links };
  }, [data]);

  // Color palette matching the design
  const colors = [
    '#4aa1e5', // light blue
    '#4db6ac', // teal
    '#66bb6a', // green
    '#ba68c8', // purple
    '#ffb74d', // orange
    '#e57373', // red
    '#7986cb', // indigo
    '#90a4ae', // blue grey
    '#9575cd', // deep purple
    '#4fc3f7', // light blue
    '#a1887f', // brown
    '#ff8a65', // deep orange
  ];

  // Get section headers based on journey steps
  const getSectionHeaders = () => {
    const headers: { level: number; label: string }[] = [];
    journeySteps.forEach((step, index) => {
      headers.push({
        level: index,
        label: AVAILABLE_JOURNEY_STEPS.find((s) => s.value === step)?.label || step,
      });
    });
    return headers;
  };

  // Get journey path for a node with ticket counts
  const getJourneyPathWithCounts = (nodeIndex: number): { step: string; count: number }[] => {
    const node = sankeyData.nodes[nodeIndex];
    if (!node) return [];

    // For any node, just return the node itself with its total value
    // Calculate total value by summing all links that either start or end at this node
    const incomingLinks = sankeyData.links.filter((link) => link.target === nodeIndex);
    const outgoingLinks = sankeyData.links.filter((link) => link.source === nodeIndex);

    // Use incoming links for the count (what flows into this node)
    // If no incoming links (level 0), use outgoing links
    const totalCount =
      incomingLinks.length > 0
        ? incomingLinks.reduce((sum, link) => sum + link.value, 0)
        : outgoingLinks.reduce((sum, link) => sum + link.value, 0);

    return [
      {
        step: node.name,
        count: totalCount,
      },
    ];
  };

  // Get journey path for a link with ticket counts
  const getLinkJourneyPathWithCounts = (linkIndex: number): { step: string; count: number }[] => {
    const link = sankeyData.links[linkIndex];
    if (!link) return [];

    const sourceNode = sankeyData.nodes[link.source];
    const targetNode = sankeyData.nodes[link.target];

    if (!sourceNode || !targetNode) return [];

    // For a link, show the connection with the link's value
    return [
      {
        step: sourceNode.name,
        count: link.value,
      },
      {
        step: targetNode.name,
        count: link.value,
      },
    ];
  };

  // Convert journey path to ChartTooltip format - single dot with complete path
  const convertToTooltipData = (journeyPath: { step: string; count: number }[]) => {
    if (journeyPath.length === 0) return [];

    // For single step (node hover), show just the node
    if (journeyPath.length === 1) {
      const item = journeyPath[0];
      return [
        {
          name: stringToSentenceCase(item.step),
          value: item.count,
          color: colors[0],
          dataKey: 'single_step',
          payload: {
            single_step: item.count,
          },
        },
      ];
    }

    // For multiple steps (link hover), show the connection
    const pathDescription = journeyPath.map((item) => stringToSentenceCase(item.step)).join(' → ');

    const finalCount = journeyPath[journeyPath.length - 1]?.count || 0;

    return [
      {
        name: pathDescription,
        value: finalCount,
        color: colors[0],
        dataKey: 'journey_path',
        payload: {
          journey_path: finalCount,
        },
      },
    ];
  };

  // Custom node component without labels
  const CustomNode: React.FC<any> = (props) => {
    const { x, y, width, height, index, payload } = props;
    const nodeColor = colors[index % colors.length];
    const isHovered = hoveredNode === index;
    const journeyPath = getJourneyPathWithCounts(index);

    // Increase minimum width for better visibility and connection points
    const nodeWidth = Math.max(width, 15);
    const nodeHeight = Math.max(height, 20);

    return (
      <g
        onMouseEnter={(e) => {
          e.stopPropagation();
          setHoveredNode(index);
          setHoveredLink(null); // Clear link hover when hovering node
          const rect = e.currentTarget.getBoundingClientRect();
          setTooltipPosition({
            x: rect.left + rect.width / 2,
            y: rect.top,
          });
          setTooltipData(convertToTooltipData(journeyPath));
        }}
        onMouseLeave={(e) => {
          e.stopPropagation();
          setHoveredNode(null);
          setTooltipData([]);
        }}
      >
        <Rectangle
          x={x}
          y={y}
          width={nodeWidth}
          height={nodeHeight}
          fill={nodeColor}
          fillOpacity={isHovered ? 0.8 : 1}
          stroke={isHovered ? '#ffffff' : nodeColor}
          strokeWidth={isHovered ? 2 : 0}
        />
      </g>
    );
  };

  // Custom link with hover effects
  const CustomLink: React.FC<any> = (props) => {
    const { sourceX, targetX, sourceY, targetY, linkWidth, index, payload } = props;
    const nodeColor = colors[(index + 1) % colors.length];
    const isHovered = hoveredLink === index;
    const journeyPath = getLinkJourneyPathWithCounts(index);

    // Create a curved path using cubic bezier
    const path = `
      M${sourceX},${sourceY + linkWidth / 2}
      C${(sourceX + targetX) / 2},${sourceY + linkWidth / 2}
       ${(sourceX + targetX) / 2},${targetY + linkWidth / 2}
       ${targetX},${targetY + linkWidth / 2}
      L${targetX},${targetY - linkWidth / 2}
      C${(sourceX + targetX) / 2},${targetY - linkWidth / 2}
       ${(sourceX + targetX) / 2},${sourceY - linkWidth / 2}
       ${sourceX},${sourceY - linkWidth / 2}
      Z
    `;

    return (
      <g
        onMouseEnter={(e) => {
          e.stopPropagation();
          setHoveredLink(index);
          setHoveredNode(null); // Clear node hover when hovering link
          const rect = e.currentTarget.getBoundingClientRect();
          setTooltipPosition({
            x: rect.left + rect.width / 2,
            y: rect.top,
          });
          setTooltipData(convertToTooltipData(journeyPath));
        }}
        onMouseLeave={(e) => {
          e.stopPropagation();
          setHoveredLink(null);
          setTooltipData([]);
        }}
      >
        <path
          d={path}
          fill={nodeColor}
          fillOpacity={isHovered ? 0.8 : 0.6}
          stroke={isHovered ? '#ffffff' : nodeColor}
          strokeWidth={isHovered ? 1 : 0}
          strokeOpacity={1}
        />
      </g>
    );
  };

  if (isLoading) {
    return <ChartSkeleton minHeight={height} />;
  }

  // If no data, show a placeholder
  if (!sankeyData.nodes.length) {
    return <NoResults height={height} />;
  }

  const sectionHeaders = getSectionHeaders();

  return (
    <div className="mb-6 p-6 overflow-hidden bg-background-secondary rounded-xl h-full relative">
      {/* Section Headers */}
      <div className="flex mb-6 px-2 gap-2">
        {sectionHeaders.map((header, index) => (
          <div key={index} className="flex align-middle items-center gap-2">
            <div className="text-sm font-semibold text-secondary">{header.label}</div>
            {index + 1 !== sectionHeaders?.length && <div className="text-secondary">{'>'}</div>}
          </div>
        ))}
      </div>

      <ResponsiveContainer width="100%" height={800}>
        <Sankey
          data={sankeyData}
          node={<CustomNode />}
          link={<CustomLink />}
          nodePadding={20}
          nodeWidth={15}
          margin={{
            left: 20,
            right: 20,
            top: 20,
            bottom: 50,
          }}
          iterations={100}
        />
      </ResponsiveContainer>

      {/* ChartTooltip */}
      {tooltipData.length > 0 && (
        <div
          className="fixed pointer-events-none z-50"
          style={{
            left: tooltipPosition.x + 10,
            top: tooltipPosition.y - 10,
            transform: 'translate(-50%, -100%)',
          }}
        >
          <ChartTooltip payload={tooltipData} timezone="UTC" tooltipTitle={() => 'Journey Path'} />
        </div>
      )}
    </div>
  );
};

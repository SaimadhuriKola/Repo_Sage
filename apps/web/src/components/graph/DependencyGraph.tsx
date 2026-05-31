import React, { useCallback, useMemo, useState } from 'react';
import ReactFlow, {
  Node,
  Edge,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  NodeMouseHandler,
  Panel,
  MarkerType,
} from 'reactflow';
import dagre from '@dagrejs/dagre';
import { ZoomIn, ZoomOut, Maximize2 } from 'lucide-react';
import 'reactflow/dist/style.css';

interface GraphNode {
  id: string;
  file_path: string;
  language: string;
  importance: number;
  chunk_count: number;
}

interface GraphEdge {
  source: string;
  target: string;
  edge_type: 'import' | 'call' | 'inherit';
}

interface DependencyGraphProps {
  repoId: string;
  isLoading?: boolean;
  onNodeClick?: (filePath: string) => void;
}

interface HoverPanel {
  nodeId: string;
  x: number;
  y: number;
}

// Language color mapping
const LANGUAGE_COLORS: Record<string, string> = {
  python: '#3776ab',
  typescript: '#3178c6',
  javascript: '#f7df1e',
  go: '#00add8',
  rust: '#dea584',
};

// Edge color mapping
const EDGE_COLORS: Record<string, string> = {
  import: '#7c3aed',
  call: '#06b6d4',
  inherit: '#10b981',
};

const getLanguageColor = (language: string): string => {
  return LANGUAGE_COLORS[language.toLowerCase()] || '#888';
};

const getFilename = (filePath: string): string => {
  return filePath.split('/').pop() || filePath;
};

const getDirectory = (filePath: string): string => {
  const parts = filePath.split('/');
  return parts.length > 1 ? parts.slice(0, -1).join('/') : '';
};

// Calculate node size based on importance (PageRank)
const calculateNodeSize = (importance: number): number => {
  const min = 40;
  const max = 120;
  return min + importance * (max - min);
};

// Group nodes by directory for large graphs
const groupNodesByDirectory = (
  nodes: GraphNode[]
): Record<string, GraphNode[]> => {
  const groups: Record<string, GraphNode[]> = {};
  nodes.forEach((node) => {
    const dir = getDirectory(node.file_path) || 'root';
    if (!groups[dir]) {
      groups[dir] = [];
    }
    groups[dir].push(node);
  });
  return groups;
};

// Layout nodes using dagre (hierarchical layout)
const layoutNodes = (
  nodes: GraphNode[],
  edges: GraphEdge[]
): Record<string, { x: number; y: number }> => {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: 'TB', ranksep: 50, nodesep: 30 });
  g.setDefaultEdgeLabel(() => ({}));

  const nodeSize = 80;
  nodes.forEach((node) => {
    g.setNode(node.id, { width: nodeSize, height: nodeSize });
  });

  edges.forEach((edge) => {
    g.setEdge(edge.source, edge.target);
  });

  dagre.layout(g);

  const positions: Record<string, { x: number; y: number }> = {};
  g.nodes().forEach((nodeId: string) => {
    const node = g.node(nodeId);
    positions[nodeId] = { x: node.x, y: node.y };
  });

  return positions;
};

const SkeletonLoader: React.FC = () => (
  <div className="w-full h-full flex flex-col items-center justify-center bg-[#0a0a0a] gap-4">
    <div className="animate-pulse text-sm text-gray-400">Graph is building...</div>
    <div className="w-24 h-24 rounded-full bg-gradient-to-r from-purple-600 to-cyan-600 opacity-20 animate-pulse" />
  </div>
);

const CustomNode: React.FC<{
  data: { label: string; language: string; importance: number; filePath: string };
  selected?: boolean;
}> = ({ data, selected }) => {
  const size = calculateNodeSize(data.importance);
  const color = getLanguageColor(data.language);
  const isBold = data.importance > 0.7;

  return (
    <div
      className={`flex items-center justify-center rounded-full transition-all cursor-pointer ${
        selected ? 'ring-2 ring-yellow-400' : ''
      }`}
      style={{
        width: size,
        height: size,
        backgroundColor: color,
        opacity: 0.85,
        boxShadow: selected ? `0 0 8px ${color}` : `0 2px 4px rgba(0,0,0,0.3)`,
      }}
      title={data.filePath}
    >
      <span
        className={`text-center text-xs px-2 text-white break-words overflow-hidden ${
          isBold ? 'font-bold' : 'font-semibold'
        }`}
        style={{
          fontSize: Math.max(8, Math.min(14, size / 8)),
        }}
      >
        {data.label}
      </span>
    </div>
  );
};

export function DependencyGraph({
  repoId,
  isLoading = false,
  onNodeClick,
}: DependencyGraphProps): React.ReactElement {
  const [graphData, setGraphData] = useState<{
    nodes: GraphNode[];
    edges: GraphEdge[];
  } | null>(null);
  const [isLoadingGraph, setIsLoadingGraph] = React.useState(isLoading);
  const [error, setError] = React.useState<string | null>(null);
  const [hoverPanel, setHoverPanel] = useState<HoverPanel | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // Fetch graph data
  React.useEffect(() => {
    const fetchGraph = async (): Promise<void> => {
      try {
        setIsLoadingGraph(true);
        setError(null);
        const response = await fetch(`/api/repos/${repoId}/graph`);
        if (!response.ok) {
          throw new Error('Failed to fetch dependency graph');
        }
        const data = await response.json();
        setGraphData(data);
      } catch (err) {
        setError(
          err instanceof Error ? err.message : 'Failed to load graph data'
        );
      } finally {
        setIsLoadingGraph(false);
      }
    };

    fetchGraph();
  }, [repoId]);

  // Process and layout nodes
  const { rfNodes, rfEdges } = useMemo(() => {
    if (!graphData) {
      return { rfNodes: [], rfEdges: [] };
    }

    const { nodes: rawNodes, edges: rawEdges } = graphData;

    // Layout nodes using dagre
    const positions = layoutNodes(rawNodes, rawEdges);

    // Check if we need to group nodes (for large graphs)
    const shouldGroup = rawNodes.length > 200;

    if (shouldGroup) {
      // Group nodes by directory
      const groups = groupNodesByDirectory(rawNodes);
      const groupKeys = Object.keys(groups);

      // Create parent nodes for groups
      const parentNodes: Node[] = groupKeys.map((dir, idx) => ({
        id: `group-${dir}`,
        data: {
          label: dir === 'root' ? 'Root' : dir.split('/').pop(),
        },
        position: {
          x: (idx % 5) * 200,
          y: Math.floor(idx / 5) * 200,
        },
        style: {
          background: '#1a1a2e',
          border: '2px solid #3a3a5e',
          borderRadius: '8px',
          padding: '20px',
          width: 'auto',
        },
        className: 'rounded-lg',
      }));

      // Create regular nodes (still with full layout)
      const processedNodes: Node[] = rawNodes.map((node) => {
        const pos = positions[node.id] || { x: 0, y: 0 };
        const size = calculateNodeSize(node.importance);
        const color = getLanguageColor(node.language);
        const filename = getFilename(node.file_path);
        const isBold = node.importance > 0.7;

        return {
          id: node.id,
          data: {
            label: filename,
            language: node.language,
            importance: node.importance,
            filePath: node.file_path,
          },
          position: pos,
          style: {
            width: size,
            height: size,
            background: color,
            opacity: 0.85,
            borderRadius: '50%',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: `0 2px 4px rgba(0,0,0,0.3)`,
            fontSize: `${Math.max(8, Math.min(14, size / 8))}px`,
            fontWeight: isBold ? 'bold' : '600',
            color: 'white',
            cursor: 'pointer',
          },
          className: 'rounded-full transition-all',
        };
      });

      return {
        rfNodes: [...parentNodes, ...processedNodes],
        rfEdges: rawEdges.map((edge) => ({
          id: `${edge.source}-${edge.target}`,
          source: edge.source,
          target: edge.target,
          animated: true,
          style: {
            stroke: EDGE_COLORS[edge.edge_type],
            strokeWidth: 2,
          },
          markerEnd: MarkerType.ArrowClosed,
          data: { type: edge.edge_type },
        } as Edge)),
      };
    }

    // No grouping - direct node layout
    const processedNodes: Node[] = rawNodes.map((node) => {
      const pos = positions[node.id] || { x: 0, y: 0 };
      const size = calculateNodeSize(node.importance);
      const color = getLanguageColor(node.language);
      const filename = getFilename(node.file_path);
      const isBold = node.importance > 0.7;

      return {
        id: node.id,
        data: {
          label: filename,
          language: node.language,
          importance: node.importance,
          filePath: node.file_path,
        },
        position: pos,
        style: {
          width: size,
          height: size,
          background: color,
          opacity: 0.85,
          borderRadius: '50%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: `0 2px 4px rgba(0,0,0,0.3)`,
          fontSize: `${Math.max(8, Math.min(14, size / 8))}px`,
          fontWeight: isBold ? 'bold' : '600',
          color: 'white',
          cursor: 'pointer',
        },
        className: 'rounded-full transition-all',
      };
    });

    return {
      rfNodes: processedNodes,
      rfEdges: rawEdges.map((edge) => ({
        id: `${edge.source}-${edge.target}`,
        source: edge.source,
        target: edge.target,
        animated: true,
        style: {
          stroke: EDGE_COLORS[edge.edge_type],
          strokeWidth: 2,
        },
        markerEnd: MarkerType.ArrowClosed,
        data: { type: edge.edge_type },
      } as Edge)),
    };
  }, [graphData]);

  const [nodes, setNodes, onNodesChange] = useNodesState(rfNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(rfEdges);

  React.useEffect(() => {
    setNodes(rfNodes);
  }, [rfNodes, setNodes]);

  React.useEffect(() => {
    setEdges(rfEdges);
  }, [rfEdges, setEdges]);

  const handleNodeMouseEnter: NodeMouseHandler = useCallback(
    (event, node) => {
      const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
      setHoverPanel({
        nodeId: node.id,
        x: rect.left,
        y: rect.top - 60,
      });
    },
    []
  );

  const handleNodeMouseLeave = useCallback(() => {
    setHoverPanel(null);
  }, []);

  const handleNodeClick: NodeMouseHandler = useCallback(
    (event, node) => {
      setSelectedNodeId(node.id);
      const nodeData = graphData?.nodes.find((n) => n.id === node.id);
      if (nodeData && onNodeClick) {
        onNodeClick(nodeData.file_path);
      }
    },
    [graphData, onNodeClick]
  );

  if (isLoadingGraph) {
    return <SkeletonLoader />;
  }

  if (error) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#0a0a0a] text-red-400">
        <div className="text-center">
          <p className="text-sm">{error}</p>
          <p className="text-xs text-gray-500 mt-2">Try refreshing the page</p>
        </div>
      </div>
    );
  }

  if (!graphData || graphData.nodes.length === 0) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#0a0a0a] text-gray-400">
        <div className="text-center">
          <p className="text-sm">No dependencies found</p>
          <p className="text-xs text-gray-500 mt-2">
            Index more files to populate the graph
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full h-full relative bg-[#0a0a0a]">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeMouseEnter={handleNodeMouseEnter}
        onNodeMouseLeave={handleNodeMouseLeave}
        onNodeClick={handleNodeClick}
        fitView
      >
        <Controls
          position="bottom-left"
          showFitView
          showZoom
          style={{
            background: 'rgba(15, 15, 15, 0.8)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
            borderRadius: '8px',
          }}
        />

        <MiniMap
          position="bottom-right"
          style={{
            background: 'rgba(15, 15, 15, 0.8)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
            borderRadius: '8px',
          }}
          nodeColor={(node: Node) => {
            const nodeData = graphData?.nodes.find((n) => n.id === node.id);
            return nodeData
              ? getLanguageColor(nodeData.language)
              : '#666';
          }}
        />

        {/* Legend Panel */}
        <Panel position="top-left" className="bg-[#111] border border-[#333] rounded-lg p-4">
          <div className="text-xs text-gray-300 space-y-2">
            <div className="font-semibold mb-2">Languages</div>
            {Object.entries(LANGUAGE_COLORS).map(([lang, color]) => (
              <div key={lang} className="flex items-center gap-2">
                <div
                  className="w-3 h-3 rounded-full"
                  style={{ backgroundColor: color }}
                />
                <span className="capitalize">{lang}</span>
              </div>
            ))}
            <div className="font-semibold mt-4 mb-2">Edge Types</div>
            {Object.entries(EDGE_COLORS).map(([type, color]) => (
              <div key={type} className="flex items-center gap-2">
                <div
                  className="w-3 h-1 rounded-full"
                  style={{ backgroundColor: color }}
                />
                <span className="capitalize">{type}</span>
              </div>
            ))}
          </div>
        </Panel>
      </ReactFlow>

      {/* Hover Panel with "Focus on this file" button */}
      {hoverPanel && selectedNodeId && (
        <div
          className="absolute bg-[#1a1a2e] border border-[#3a3a5e] rounded-lg p-3 shadow-lg z-10 text-white"
          style={{
            left: `${hoverPanel.x}px`,
            top: `${hoverPanel.y}px`,
            transform: 'translateX(-50%)',
            width: 'auto',
            minWidth: '180px',
          }}
        >
          <div className="text-xs mb-2">
            <div className="font-semibold truncate">
              {graphData?.nodes.find((n) => n.id === hoverPanel.nodeId)?.file_path}
            </div>
            <div className="text-gray-400 text-xs mt-1">
              Importance:{' '}
              {(
                (graphData?.nodes.find((n) => n.id === hoverPanel.nodeId)
                  ?.importance || 0) * 100
              ).toFixed(0)}
              %
            </div>
          </div>
          <button
            onClick={() => {
              const node = graphData?.nodes.find((n) => n.id === hoverPanel.nodeId);
              if (node && onNodeClick) {
                onNodeClick(node.file_path);
              }
            }}
            className="w-full text-xs px-2 py-1 rounded bg-purple-600 hover:bg-purple-700 transition-colors"
          >
            Focus on this file
          </button>
        </div>
      )}
    </div>
  );
}

"use client";

import { useMemo } from "react";
import ReactFlow, { Background, Controls, type Node, type Edge } from "reactflow";
import "reactflow/dist/style.css";
import type { SimModel } from "@/lib/types";

const nodeTypes = {};
const edgeTypes = {};

export default function ModelCanvas({
  model,
  selectedId,
  onSelect,
}: {
  model: SimModel;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const { nodes, edges } = useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];
    const kinds: Array<[string, SimModel["entities"] | SimModel["resources"] | SimModel["variables"]]> = [
      ["entity", model.entities],
      ["resource", model.resources],
      ["variable", model.variables],
    ];
    let y = 40;
    kinds.forEach(([kind, items]) => {
      items.forEach((item: { id: string; name: string }, i: number) => {
        nodes.push({
          id: item.id,
          position: { x: 60 + i * 40, y: y + i * 90 },
          data: { label: `${kind}: ${item.name}` },
          style: {
            background: selectedId === item.id ? "#1d4ed8" : "#27272a",
            color: "#e4e4e7",
            border: "1px solid #3f3f46",
            borderRadius: 8,
            padding: 8,
            fontSize: 12,
            width: 160,
          },
        });
      });
      y += items.length * 90 + 40;
    });
    model.relationships.forEach((r) => {
      edges.push({ id: r.id, source: r.source, target: r.target, label: r.relationship_type });
    });
    model.rules.forEach((r) => {
      if (r.source && r.resource) {
        edges.push({ id: r.id, source: r.source, target: r.resource, label: `rule:${r.rule_type}`, animated: true });
      }
    });
    return { nodes, edges };
  }, [model, selectedId]);

  return (
    <div className="h-full w-full">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodeClick={(_, n) => onSelect(n.id)}
        onPaneClick={() => onSelect(null)}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        fitView
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={24} color="#27272a" />
        <Controls />
      </ReactFlow>
    </div>
  );
}

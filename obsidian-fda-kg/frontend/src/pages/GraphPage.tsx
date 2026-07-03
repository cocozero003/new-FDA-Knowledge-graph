import { ChangeEvent, useEffect, useMemo, useState } from "react";
import { Background, Controls, MiniMap, ReactFlow, type Edge, type Node } from "@xyflow/react";
import { RefreshCw } from "lucide-react";
import { ErrorBanner } from "../components/ErrorBanner";
import { api } from "../lib/api";
import type { AdminNoteSummary, GraphResponse } from "../types/api";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";

export function GraphPage() {
  const [notes, setNotes] = useState<AdminNoteSummary[]>([]);
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState("");
  const [graph, setGraph] = useState<GraphResponse | null>(null);
  const [loadingNotes, setLoadingNotes] = useState(true);
  const [loadingGraph, setLoadingGraph] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void loadNotes();
  }, []);

  useEffect(() => {
    if (selected) {
      void loadGraph(selected);
    }
  }, [selected]);

  async function loadNotes() {
    setLoadingNotes(true);
    setError(null);
    try {
      const data = await api.listNotes();
      setNotes(data);
      setSelected((current) => current || data[0]?.title || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load notes.");
    } finally {
      setLoadingNotes(false);
    }
  }

  async function loadGraph(noteTitle: string) {
    setLoadingGraph(true);
    setError(null);
    try {
      setGraph(await api.graph(noteTitle));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load graph neighbors.");
    } finally {
      setLoadingGraph(false);
    }
  }

  const filteredNotes = useMemo(() => {
    const term = filter.trim().toLowerCase();
    if (!term) return notes;
    return notes.filter((note) => note.title.toLowerCase().includes(term));
  }, [filter, notes]);

  const flow = useMemo(() => buildFlow(graph), [graph]);

  function handleSelect(event: ChangeEvent<HTMLSelectElement>) {
    setSelected(event.target.value);
  }

  return (
    <section className="grid gap-4 xl:grid-cols-[320px_minmax(0,1fr)]">
      <Card className="space-y-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Select Note</h3>
          <Button type="button" variant="ghost" className="h-9 px-3" onClick={loadNotes} disabled={loadingNotes}>
            {loadingNotes ? <Spinner /> : <RefreshCw className="h-4 w-4" aria-hidden="true" />}
          </Button>
        </div>
        <Input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="Filter notes" />
        <select
          value={selected}
          onChange={handleSelect}
          className="h-10 w-full rounded-md border border-border bg-white px-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/15"
        >
          {filteredNotes.map((note) => (
            <option key={note.title} value={note.title}>
              {note.title}
            </option>
          ))}
        </select>

        {error ? <ErrorBanner message={error} /> : null}

        <div>
          <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Outbound</div>
          <div className="flex flex-wrap gap-2">
            {graph?.neighbors.length ? graph.neighbors.map((node) => <Badge key={node}>{node}</Badge>) : <Badge>None</Badge>}
          </div>
        </div>

        <div>
          <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Inbound</div>
          <div className="flex flex-wrap gap-2">
            {graph?.inbound.length ? graph.inbound.map((node) => <Badge key={node}>{node}</Badge>) : <Badge>None</Badge>}
          </div>
        </div>
      </Card>

      <Card className="h-[620px] overflow-hidden">
        {loadingGraph ? (
          <div className="flex h-full items-center justify-center gap-2 text-sm text-muted-foreground">
            <Spinner />
            Loading graph
          </div>
        ) : (
          <ReactFlow nodes={flow.nodes} edges={flow.edges} fitView minZoom={0.4} maxZoom={1.8}>
            <MiniMap pannable zoomable />
            <Controls />
            <Background />
          </ReactFlow>
        )}
      </Card>
    </section>
  );
}

function buildFlow(graph: GraphResponse | null): { nodes: Node[]; edges: Edge[] } {
  if (!graph) {
    return { nodes: [], edges: [] };
  }

  const inboundNodes: Node[] = graph.inbound.map((title, index) => ({
    id: `in-${title}`,
    data: { label: title },
    position: { x: 0, y: index * 92 },
    type: "default",
  }));

  const centerY = Math.max(graph.inbound.length, graph.neighbors.length, 1) * 46 - 24;
  const center: Node = {
    id: graph.node,
    data: { label: graph.node },
    position: { x: 360, y: centerY },
    style: {
      background: "hsl(var(--primary))",
      color: "white",
      borderColor: "hsl(var(--primary))",
      width: 180,
    },
  };

  const outboundNodes: Node[] = graph.neighbors.map((title, index) => ({
    id: `out-${title}`,
    data: { label: title },
    position: { x: 720, y: index * 92 },
    type: "default",
  }));

  const inboundEdges: Edge[] = graph.inbound.map((title) => ({
    id: `${title}->${graph.node}`,
    source: `in-${title}`,
    target: graph.node,
    animated: true,
  }));

  const outboundEdges: Edge[] = graph.neighbors.map((title) => ({
    id: `${graph.node}->${title}`,
    source: graph.node,
    target: `out-${title}`,
    animated: true,
  }));

  return {
    nodes: [...inboundNodes, center, ...outboundNodes],
    edges: [...inboundEdges, ...outboundEdges],
  };
}

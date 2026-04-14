from __future__ import annotations

import networkx as nx

from app.models.schemas import NoteModel


class GraphBuilder:
    def __init__(self, notes: list[NoteModel]):
        self.notes = notes
        self.graph = nx.DiGraph()

    def build(self) -> nx.DiGraph:
        title_set = {note.title for note in self.notes}

        for note in self.notes:
            self.graph.add_node(note.title, path=note.path, metadata=note.metadata)

        for note in self.notes:
            for link in note.links:
                self.graph.add_node(link)
                self.graph.add_edge(note.title, link)
                if link not in title_set:
                    self.graph.nodes[link]["dangling"] = True

        return self.graph

    def get_neighbors(self, node: str, limit: int = 10) -> dict[str, list[str]]:
        if node not in self.graph:
            return {"neighbors": [], "inbound": []}

        outbound = sorted(self.graph.successors(node))[:limit]
        inbound = sorted(self.graph.predecessors(node))[:limit]
        return {"neighbors": outbound, "inbound": inbound}

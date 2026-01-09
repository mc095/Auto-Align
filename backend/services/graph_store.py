"""Knowledge graph store using NetworkX with predicate normalization."""
import networkx as nx
from typing import List, Tuple, Set, Optional, Dict
import json
from datetime import datetime


# Predicate synonyms for semantic matching
PREDICATE_SYNONYMS = {
    # Location-related
    "location": ["location", "lives_in", "resides_in", "home", "lives", "residing", "based_in", "located_in", "from"],
    "lives_in": ["location", "lives_in", "resides_in", "home", "lives", "residing", "based_in", "located_in", "from"],
    "resides_in": ["location", "lives_in", "resides_in", "home", "lives", "residing", "based_in", "located_in", "from"],
    "home": ["location", "lives_in", "resides_in", "home", "lives", "residing", "based_in", "located_in", "from"],
    "from": ["location", "lives_in", "resides_in", "home", "lives", "residing", "based_in", "located_in", "from"],
    
    # Identity-related
    "name": ["name", "called", "known_as", "named", "is_named"],
    "called": ["name", "called", "known_as", "named", "is_named"],
    "known_as": ["name", "called", "known_as", "named", "is_named"],
    
    # Type-related
    "type": ["type", "is", "am", "is_a", "are"],
    "is": ["type", "is", "am", "is_a", "are"],
    "is_a": ["type", "is", "am", "is_a", "are"],
    
    # Occupation-related
    "occupation": ["occupation", "works_as", "job", "profession", "work", "employed_as"],
    "works_as": ["occupation", "works_as", "job", "profession", "work", "employed_as"],
    "job": ["occupation", "works_as", "job", "profession", "work", "employed_as"],
    "profession": ["occupation", "works_as", "job", "profession", "work", "employed_as"],
    
    # Knowledge-related
    "knows": ["knows", "knowledge", "skilled_in", "expert_in", "can_use", "uses"],
    "skilled_in": ["knows", "knowledge", "skilled_in", "expert_in", "can_use", "uses"],
}

# Predicates that represent singular facts (only one value allowed at a time)
SINGULAR_PREDICATES = {
    "location", "lives_in", "resides_in", "home", "from",  # Can only live in one place
    "name", "called", "known_as",  # Can only have one primary name
    "occupation", "works_as", "job",  # Primary occupation
    "age",  # Only one age
}


class GraphStore:
    """Manages the knowledge graph using NetworkX with semantic predicate matching."""
    
    def __init__(self):
        self.graph = nx.MultiDiGraph()  # MultiDiGraph to allow multiple edges
        self.node_metadata = {}  # Store metadata for nodes
        self.edge_metadata = {}  # Store metadata for edges
        self.fact_history = []  # Track fact changes for debugging
    
    def _get_canonical_predicate(self, predicate: str) -> str:
        """Get the canonical form of a predicate for consistent storage."""
        pred_lower = predicate.lower().replace(" ", "_")
        # Return first synonym as canonical form
        if pred_lower in PREDICATE_SYNONYMS:
            return PREDICATE_SYNONYMS[pred_lower][0]
        return pred_lower
    
    def _predicates_match(self, pred1: str, pred2: str) -> bool:
        """Check if two predicates are semantically equivalent."""
        p1 = pred1.lower().replace(" ", "_")
        p2 = pred2.lower().replace(" ", "_")
        
        if p1 == p2:
            return True
        
        # Check if they share synonym groups
        synonyms1 = PREDICATE_SYNONYMS.get(p1, [p1])
        synonyms2 = PREDICATE_SYNONYMS.get(p2, [p2])
        
        return bool(set(synonyms1) & set(synonyms2))
    
    def _is_singular_predicate(self, predicate: str) -> bool:
        """Check if predicate should only have one value."""
        pred_lower = predicate.lower().replace(" ", "_")
        # Check both the predicate and its synonyms
        if pred_lower in SINGULAR_PREDICATES:
            return True
        synonyms = PREDICATE_SYNONYMS.get(pred_lower, [])
        return bool(set(synonyms) & SINGULAR_PREDICATES)
    
    def add_triplet(self, subject: str, predicate: str, obj: str, source: str = "conversation", timestamp: Optional[datetime] = None) -> bool:
        """
        Add a triplet to the graph.
        Returns True if added, False if already exists.
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        # Normalize node names
        subject = self._normalize_node(subject)
        obj = self._normalize_node(obj)
        predicate = self._normalize_predicate(predicate)
        
        # Check if edge already exists
        edge_key = (subject, obj, predicate)
        if edge_key in self.edge_metadata:
            return False
        
        # Add nodes if they don't exist
        if not self.graph.has_node(subject):
            self.graph.add_node(subject)
            self.node_metadata[subject] = {
                "type": "entity",
                "created_at": timestamp.isoformat(),
                "sources": []
            }
        
        if not self.graph.has_node(obj):
            self.graph.add_node(obj)
            self.node_metadata[obj] = {
                "type": "entity",
                "created_at": timestamp.isoformat(),
                "sources": []
            }
        
        # Add edge
        self.graph.add_edge(subject, obj, predicate=predicate)
        
        # Store edge metadata
        self.edge_metadata[edge_key] = {
            "predicate": predicate,
            "source": source,
            "created_at": timestamp.isoformat()
        }
        
        # Update node sources
        self.node_metadata[subject]["sources"].append(source)
        if obj not in self.node_metadata:
            self.node_metadata[obj] = {"type": "entity", "created_at": timestamp.isoformat(), "sources": []}
        self.node_metadata[obj]["sources"].append(source)
        
        # Track history
        self.fact_history.append({
            "action": "add",
            "triplet": (subject, predicate, obj),
            "timestamp": timestamp.isoformat()
        })
        
        return True
    
    def add_triplets(self, triplets: List[Tuple[str, str, str]], source: str = "conversation") -> int:
        """Add multiple triplets. Returns count of new triplets added."""
        count = 0
        for triplet in triplets:
            if self.add_triplet(triplet[0], triplet[1], triplet[2], source):
                count += 1
        return count
    
    def remove_triplet(self, subject: str, predicate: str, obj: str) -> bool:
        """
        Remove a specific triplet from the graph.
        Returns True if removed, False if not found.
        """
        subject = self._normalize_node(subject)
        obj = self._normalize_node(obj)
        predicate = self._normalize_predicate(predicate)
        
        edge_key = (subject, obj, predicate)
        
        if edge_key not in self.edge_metadata:
            return False
        
        # Remove the edge
        try:
            # Find and remove the specific edge
            edges_to_remove = []
            for u, v, key, data in self.graph.edges(keys=True, data=True):
                if u == subject and v == obj and data.get('predicate') == predicate:
                    edges_to_remove.append((u, v, key))
            
            for u, v, key in edges_to_remove:
                self.graph.remove_edge(u, v, key)
            
            del self.edge_metadata[edge_key]
            
            # Track history
            self.fact_history.append({
                "action": "remove",
                "triplet": (subject, predicate, obj),
                "timestamp": datetime.now().isoformat()
            })
            
            # Clean up orphan nodes (nodes with no edges)
            self._cleanup_orphan_nodes([subject, obj])
            
            return True
        except Exception as e:
            print(f"Error removing triplet: {e}")
            return False
    
    def _cleanup_orphan_nodes(self, candidates: List[str]):
        """Remove nodes that have no edges (orphans)."""
        for node in candidates:
            if self.graph.has_node(node):
                # Check if node has any edges (in or out)
                in_deg = self.graph.in_degree(node)
                out_deg = self.graph.out_degree(node)
                if in_deg == 0 and out_deg == 0:
                    self.graph.remove_node(node)
                    if node in self.node_metadata:
                        del self.node_metadata[node]
    
    def remove_facts_by_subject_predicate(self, subject: str, predicate: str) -> List[Tuple[str, str, str]]:
        """
        Remove all facts matching subject and predicate (regardless of object).
        Used when updating singular facts like location.
        Returns list of removed triplets.
        """
        subject = self._normalize_node(subject)
        predicate = self._normalize_predicate(predicate)
        
        removed = []
        edges_to_remove = []
        
        # Find all matching edges (including semantic matches)
        for (s, o, p), metadata in list(self.edge_metadata.items()):
            if s == subject and self._predicates_match(p, predicate):
                edges_to_remove.append((s, o, p))
        
        # Remove them
        for s, o, p in edges_to_remove:
            if self.remove_triplet(s, p, o):
                removed.append((s, p, o))
        
        return removed
    
    def update_fact(self, subject: str, predicate: str, new_obj: str, source: str = "correction") -> Dict:
        """
        Update a fact - removes old value and adds new one.
        Used for corrections like "Actually I live in California not New York".
        
        Returns dict with 'removed' and 'added' info.
        """
        subject = self._normalize_node(subject)
        predicate = self._normalize_predicate(predicate)
        new_obj = self._normalize_node(new_obj)
        
        result = {
            "removed": [],
            "added": False,
            "subject": subject,
            "predicate": predicate,
            "new_value": new_obj
        }
        
        # If this is a singular predicate, remove old values first
        if self._is_singular_predicate(predicate):
            removed = self.remove_facts_by_subject_predicate(subject, predicate)
            result["removed"] = removed
        
        # Add the new fact
        result["added"] = self.add_triplet(subject, predicate, new_obj, source)
        
        return result
    
    def get_facts_for_subject(self, subject: str) -> List[Tuple[str, str, str]]:
        """Get all facts about a specific subject."""
        subject = self._normalize_node(subject)
        facts = []
        
        if not self.graph.has_node(subject):
            return facts
        
        for successor in self.graph.successors(subject):
            edges = self.graph[subject][successor]
            for edge_data in edges.values():
                edge_predicate = edge_data.get('predicate', '')
                facts.append((subject, edge_predicate, successor))
        
        return facts
    
    def get_all_facts(self) -> List[Tuple[str, str, str]]:
        """Get all facts in the graph."""
        facts = []
        for source, target, edge_data in self.graph.edges(data=True):
            facts.append((source, edge_data.get("predicate", ""), target))
        return facts
    
    def get_related_facts(self, entity: str, predicate: Optional[str] = None) -> List[Tuple[str, str, str]]:
        """Get all facts related to an entity."""
        entity = self._normalize_node(entity)
        facts = []
        
        if not self.graph.has_node(entity):
            return facts
        
        # Get outgoing edges
        for successor in self.graph.successors(entity):
            edges = self.graph[entity][successor]
            for edge_data in edges.values():
                edge_predicate = edge_data.get('predicate', '')
                if predicate is None or self._predicates_match(edge_predicate, predicate):
                    facts.append((entity, edge_predicate, successor))
        
        # Get incoming edges
        for predecessor in self.graph.predecessors(entity):
            edges = self.graph[predecessor][entity]
            for edge_data in edges.values():
                edge_predicate = edge_data.get('predicate', '')
                if predicate is None or self._predicates_match(edge_predicate, predicate):
                    facts.append((predecessor, edge_predicate, entity))
        
        return facts
    
    def check_contradiction(self, subject: str, predicate: str, obj: str) -> Tuple[bool, List[str]]:
        """
        Check if a triplet contradicts existing knowledge.
        Returns (is_contradiction, list_of_conflicting_facts)
        
        A contradiction exists when:
        - Same subject + semantically equivalent predicate + DIFFERENT object
        - Only for SINGULAR predicates (e.g., location, name)
        
        Returns conflicts in format: "Bot tried: X, but known fact: Y"
        """
        subject = self._normalize_node(subject)
        obj = self._normalize_node(obj)
        predicate = self._normalize_predicate(predicate)
        
        contradictions = []
        
        # Only check for contradictions on singular predicates
        if not self._is_singular_predicate(predicate):
            return False, []
        
        # Check for direct contradictions (same subject-predicate, different object)
        # Now uses semantic matching for predicates
        for successor in self.graph.successors(subject) if self.graph.has_node(subject) else []:
            edges = self.graph[subject][successor]
            for edge_data in edges.values():
                edge_predicate = edge_data.get('predicate', '')
                
                # Check if predicates are semantically equivalent
                if self._predicates_match(edge_predicate, predicate):
                    norm_fact_obj = self._normalize_node(successor)
                    
                    # Only a contradiction if DIFFERENT object
                    if norm_fact_obj.lower() != obj.lower():
                        # Skip generic/empty values
                        if norm_fact_obj.lower() not in ["none", "null", "unknown", ""] and obj.lower() not in ["none", "null", "unknown", ""]:
                            # Return: what bot tried to say vs what's actually known
                            # Use display names for clearer error messages
                            conflict = f"Bot claimed ({self._display_node(subject)}, {predicate}, {self._display_node(obj)}) but known: ({self._display_node(subject)}, {edge_predicate}, {self._display_node(successor)})"
                            contradictions.append(conflict)
        
        return len(contradictions) > 0, contradictions
    
    def get_graph_stats(self) -> dict:
        """Get statistics about the graph."""
        return {
            "nodes": self.graph.number_of_nodes(),
            "edges": self.graph.number_of_edges(),
            "density": nx.density(self.graph) if self.graph.number_of_nodes() > 1 else 0,
            "components": nx.number_weakly_connected_components(self.graph),
        }
    
    def get_graph_data(self) -> dict:
        """Get graph data for visualization."""
        nodes = []
        edges = []
        
        for node in self.graph.nodes():
            nodes.append({
                "id": node,
                "label": self._display_node(node),
                "metadata": self.node_metadata.get(node, {})
            })
        
        for source, target, edge_data in self.graph.edges(data=True):
            edges.append({
                "source": self._display_node(source),
                "target": self._display_node(target),
                "predicate": edge_data.get("predicate", ""),
                "metadata": self.edge_metadata.get((source, target, edge_data.get("predicate", "")), {})
            })
        
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": self.get_graph_stats()
        }
    
    def _normalize_node(self, node: str) -> str:
        """Normalize node name for consistent storage.
        
        Uses lowercase + underscore format internally for reliable matching.
        """
        # Strip, replace spaces with underscores, and lowercase for consistent matching
        normalized = node.strip().replace(" ", "_").lower()
        # Handle common variations
        normalized = normalized.replace("newyork", "new_york")
        normalized = normalized.replace("new york", "new_york")
        return normalized
    
    def _display_node(self, node: str) -> str:
        """Convert internal node name to display format (Title Case)."""
        return node.replace("_", " ").title()
    
    def _normalize_predicate(self, predicate: str) -> str:
        """Normalize predicate name."""
        return predicate.strip().replace(" ", "_").lower()
    
    def clear(self):
        """Clear the graph."""
        self.graph.clear()
        self.node_metadata.clear()
        self.edge_metadata.clear()
        self.fact_history.clear()
    
    def export_json(self) -> str:
        """Export graph as JSON."""
        return json.dumps(self.get_graph_data(), indent=2)
    
    def import_json(self, json_data: str):
        """Import graph from JSON."""
        data = json.loads(json_data)
        self.clear()
        
        for node in data.get("nodes", []):
            self.graph.add_node(node["id"])
            self.node_metadata[node["id"]] = node.get("metadata", {})
        
        for edge in data.get("edges", []):
            self.graph.add_edge(edge["source"], edge["target"], predicate=edge["predicate"])
            self.edge_metadata[(edge["source"], edge["target"], edge["predicate"])] = edge.get("metadata", {})

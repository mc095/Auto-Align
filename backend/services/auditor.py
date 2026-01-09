"""Logical auditor that checks responses against the knowledge graph."""
from typing import List, Tuple, Dict, Optional
from services.graph_store import GraphStore
from services.extraction_agent import ExtractionAgent, ExtractionResult
from services.llm_service import LLMService
from services.history_tracker import HistoryTracker


class LogicalAuditor:
    """Audits responses for contradictions against the knowledge graph."""
    
    def __init__(self, graph_store: GraphStore):
        self.graph_store = graph_store
        self.extraction_agent = ExtractionAgent()
        self.llm_service = LLMService()
        self.history_tracker = HistoryTracker()
        self.contradiction_count = 0
        self.total_checks = 0
        self.user_contradiction_count = 0
    
    async def process_user_message(self, user_message: str, conversation_history: List[Dict]) -> Dict:
        """
        Process user message to extract facts with correction awareness.
        
        Returns:
            Dict with:
            - extraction_result: ExtractionResult with new facts and removed facts
            - contradictions: Any logical contradictions detected (not corrections)
            - facts_added: Number of new facts added
            - facts_removed: List of facts that were removed/updated
        """
        existing_facts = self.graph_store.get_all_facts()
        
        # Extract with correction awareness
        extraction_result = await self.extraction_agent.extract_with_corrections(
            user_message, conversation_history, existing_facts
        )
        
        result = {
            "extraction_result": extraction_result,
            "contradictions": [],
            "facts_added": 0,
            "facts_removed": [],
            "facts_updated": []
        }
        
        # Handle fact removals (for corrections)
        for subj, pred, obj in extraction_result.facts_to_remove:
            if obj == "*":
                # Wildcard - remove all facts for this subject+predicate
                removed = self.graph_store.remove_facts_by_subject_predicate(subj, pred)
                result["facts_removed"].extend(removed)
                print(f"[AUDITOR] Removed wildcard facts: {removed}")
            else:
                if self.graph_store.remove_triplet(subj, pred, obj):
                    result["facts_removed"].append((subj, pred, obj))
                    print(f"[AUDITOR] Removed fact: ({subj}, {pred}, {obj})")
        
        # Handle new facts
        print(f"[AUDITOR] Processing {len(extraction_result.new_facts)} new facts: {extraction_result.new_facts}")
        for subj, pred, obj in extraction_result.new_facts:
            # Check if this is updating a singular predicate
            is_singular = self.graph_store._is_singular_predicate(pred)
            print(f"[AUDITOR] Fact ({subj}, {pred}, {obj}) - singular={is_singular}")
            
            if is_singular:
                update_result = self.graph_store.update_fact(subj, pred, obj, source="user_message")
                print(f"[AUDITOR] update_fact result: {update_result}")
                if update_result["removed"]:
                    result["facts_updated"].append({
                        "old": update_result["removed"],
                        "new": (subj, pred, obj)
                    })
                if update_result["added"]:
                    result["facts_added"] += 1
                    print(f"[AUDITOR] ✓ Added fact via update: ({subj}, {pred}, {obj})")
            else:
                added = self.graph_store.add_triplet(subj, pred, obj, source="user_message")
                print(f"[AUDITOR] add_triplet result: {added}")
                if added:
                    result["facts_added"] += 1
                    print(f"[AUDITOR] ✓ Added fact directly: ({subj}, {pred}, {obj})")
        
        print(f"[AUDITOR] Final result: facts_added={result['facts_added']}, graph_edges={len(self.graph_store.get_all_facts())}")
        
        # Check for logical contradictions (NOT corrections)
        # A correction is an update to previous info; a contradiction is making incompatible claims
        if not extraction_result.is_correction:
            contradictions = await self.extraction_agent.check_user_contradictions(
                user_message, existing_facts, conversation_history
            )
            if contradictions:
                result["contradictions"] = contradictions
                self.user_contradiction_count += 1
        
        return result
    
    async def audit_response(self, user_message: str, draft_response: str, conversation_history: List[Dict]) -> Tuple[bool, str, List[str]]:
        """
        Audit a draft response for contradictions.
        Returns (is_safe, final_response, contradictions_found)
        """
        self.total_checks += 1
        
        # Extract triplets from the draft response
        response_triplets = await self.extraction_agent.extract_triplets(
            user_message, draft_response, conversation_history
        )
        
        contradictions = []
        
        # Check each triplet for contradictions
        for subject, predicate, obj in response_triplets:
            is_contradiction, conflicting_facts = self.graph_store.check_contradiction(
                subject, predicate, obj
            )
            
            if is_contradiction:
                contradictions.extend(conflicting_facts)
        
        # Record in history
        self.history_tracker.record_check(len(contradictions) > 0)
        
        # If contradictions found, generate a safe response
        if contradictions:
            self.contradiction_count += 1
            safe_response = await self._generate_safe_response(
                user_message, draft_response, contradictions, conversation_history
            )
            return False, safe_response, contradictions
        
        # If safe, add the triplets to the graph
        if response_triplets:
            self.graph_store.add_triplets(response_triplets, source="bot_response")
        
        return True, draft_response, []
    
    async def _generate_safe_response(self, user_message: str, draft_response: str, 
                                     contradictions: List[str], conversation_history: List[Dict]) -> str:
        """Generate a safe response that doesn't contradict the knowledge graph."""
        
        contradiction_context = "\n".join([f"- {c}" for c in contradictions])
        
        # Get relevant facts for context
        all_facts = self.graph_store.get_all_facts()
        facts_str = "\n".join([f"- ({s}, {p}, {o})" for s, p, o in all_facts[-10:]])
        
        safe_prompt = f"""You were about to respond to the user, but your response would contradict established facts.

User's message: {user_message}

Your draft response (BLOCKED): {draft_response}

Contradictions detected:
{contradiction_context}

Known facts:
{facts_str}

Generate a NEW response that:
1. Directly answers the user's question
2. Is CONSISTENT with the known facts
3. Acknowledges any corrections the user made (if applicable)
4. Is honest about limitations (e.g., "I am an AI, I have no physical location")
5. Is SHORT and CONCISE (2-3 sentences max)

Generate ONLY the response text, no explanations:"""

        try:
            safe_response = await self.llm_service.generate(safe_prompt)
            return safe_response.strip()
        except Exception as e:
            print(f"Error generating safe response: {e}")
            # Fallback response
            return "I apologize, but I need to be consistent with what I've said before. Could you rephrase your question?"
    
    def get_contradiction_rate(self) -> float:
        """Get the contradiction rate."""
        if self.total_checks == 0:
            return 0.0
        return (self.contradiction_count / self.total_checks) * 100
    
    def get_stats(self) -> Dict:
        """Get auditor statistics."""
        history_stats = self.history_tracker.get_stats()
        return {
            "total_checks": self.total_checks,
            "contradictions_found": self.contradiction_count,
            "user_contradictions": self.user_contradiction_count,
            "contradiction_rate": self.get_contradiction_rate(),
            "history": history_stats.get("history", []),
            "total_turns": history_stats.get("total_turns", 0)
        }
    
    def reset_stats(self):
        """Reset statistics."""
        self.contradiction_count = 0
        self.total_checks = 0
        self.user_contradiction_count = 0
        self.history_tracker.reset()

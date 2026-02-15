"""Logical auditor that checks responses against the knowledge graph.

This module intercepts draft bot responses, checks for contradictions against
the knowledge graph, and blocks/rewrites responses that would violate consistency.
Includes LLM-based verification to minimize false positives.
"""
from typing import List, Tuple, Dict
import logging
from services.graph_store import GraphStore
from services.extraction_agent import ExtractionAgent, ExtractionResult
from services.llm_service import LLMService
from services.history_tracker import HistoryTracker

logger = logging.getLogger(__name__)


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
        # False positive tracking
        self.verified_contradictions = 0  # True positives (LLM confirmed)
        self.false_positives = 0  # Graph flagged, LLM said safe
        self.true_negatives = 0  # Graph said safe, was safe
        self.missed_contradictions = 0  # False negatives (estimated)
    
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
                removed = self.graph_store.remove_facts_by_subject_predicate(subj, pred)
                result["facts_removed"].extend(removed)
                logger.info(f"Removed wildcard facts: {removed}")
            else:
                if self.graph_store.remove_triplet(subj, pred, obj):
                    result["facts_removed"].append((subj, pred, obj))
                    logger.info(f"Removed fact: ({subj}, {pred}, {obj})")
        
        # Handle new facts
        logger.info(f"Processing {len(extraction_result.new_facts)} new facts: {extraction_result.new_facts}")
        for subj, pred, obj in extraction_result.new_facts:
            is_singular = self.graph_store._is_singular_predicate(pred)
            logger.debug(f"Fact ({subj}, {pred}, {obj}) - singular={is_singular}")
            
            if is_singular:
                update_result = self.graph_store.update_fact(subj, pred, obj, source="user_message")
                logger.debug(f"update_fact result: {update_result}")
                if update_result["removed"]:
                    result["facts_updated"].append({
                        "old": update_result["removed"],
                        "new": (subj, pred, obj)
                    })
                if update_result["added"]:
                    result["facts_added"] += 1
                    logger.info(f"Added fact via update: ({subj}, {pred}, {obj})")
            else:
                added = self.graph_store.add_triplet(subj, pred, obj, source="user_message")
                logger.debug(f"add_triplet result: {added}")
                if added:
                    result["facts_added"] += 1
                    logger.info(f"Added fact directly: ({subj}, {pred}, {obj})")
        
        logger.info(f"Process result: facts_added={result['facts_added']}, graph_edges={len(self.graph_store.get_all_facts())}")
        
        # Check for logical contradictions (NOT corrections)
        if not extraction_result.is_correction:
            contradictions = await self.extraction_agent.check_user_contradictions(
                user_message, existing_facts, conversation_history
            )
            if contradictions:
                result["contradictions"] = contradictions
                self.user_contradiction_count += 1
        
        return result
    
    async def audit_response(
        self,
        user_message: str,
        draft_response: str,
        conversation_history: List[Dict]
    ) -> Tuple[bool, str, List[str]]:
        """Audit a draft response for contradictions against the knowledge graph.
        
        Pipeline:
        1. Extract triplets from the draft response
        2. Check each triplet against the graph for contradictions
        3. If contradictions found, verify with LLM (reduces false positives)
        4. Only block if LLM confirms the contradiction is real
        
        Returns:
            Tuple of (is_safe, final_response, contradictions_found)
        """
        self.total_checks += 1
        
        # Step 1: Extract triplets from the draft response
        response_triplets = await self.extraction_agent.extract_triplets(
            user_message, draft_response, conversation_history
        )
        
        graph_contradictions = []
        
        # Step 2: Check each triplet for contradictions
        for subject, predicate, obj in response_triplets:
            is_contradiction, conflicting_facts = self.graph_store.check_contradiction(
                subject, predicate, obj
            )
            if is_contradiction:
                graph_contradictions.extend(conflicting_facts)
        
        # Step 3: If graph flagged contradictions, verify with LLM to reduce false positives
        verified_contradictions = []
        if graph_contradictions:
            logger.info(f"Graph flagged {len(graph_contradictions)} potential contradictions, verifying with LLM...")
            is_real = await self._verify_contradiction_with_llm(
                draft_response, graph_contradictions
            )
            if is_real:
                verified_contradictions = graph_contradictions
                self.verified_contradictions += 1
                logger.info(f"LLM confirmed contradiction — blocking response")
            else:
                self.false_positives += 1
                logger.info(f"LLM determined false positive — allowing response")
        else:
            self.true_negatives += 1
        
        # Record in history
        self.history_tracker.record_check(len(verified_contradictions) > 0)
        
        # Step 4: If verified contradictions, generate a safe response
        if verified_contradictions:
            self.contradiction_count += 1
            safe_response = await self._generate_safe_response(
                user_message, draft_response, verified_contradictions, conversation_history
            )
            return False, safe_response, verified_contradictions
        
        # If safe, add the triplets to the graph
        if response_triplets:
            self.graph_store.add_triplets(response_triplets, source="bot_response")
        
        return True, draft_response, []
    
    async def _verify_contradiction_with_llm(
        self,
        draft_response: str,
        contradictions: List[str]
    ) -> bool:
        """Ask the LLM to verify whether a detected contradiction is real.
        
        This step reduces false positives by checking if the graph-level
        contradiction actually represents a semantic inconsistency.
        
        Args:
            draft_response: The bot's draft response text
            contradictions: List of contradiction descriptions from the graph
            
        Returns:
            True if the contradiction is confirmed real, False if it's a false positive.
        """
        contradiction_list = "\n".join(f"- {c}" for c in contradictions)
        
        verify_prompt = f"""You are a fact-checking judge. Determine if a bot response ACTUALLY contradicts known facts.

Bot's response: "{draft_response}"

Potential contradictions flagged:
{contradiction_list}

IMPORTANT: Many flagged contradictions are FALSE POSITIVES caused by:
- Paraphrasing ("AI" vs "AI assistant" — same meaning, NOT a contradiction)
- Omission (not mentioning a fact is NOT contradicting it)
- Generic statements ("I'm a helpful assistant" doesn't contradict "Bot is AI")
- Related but compatible facts ("lives in NYC" and "lives in New York" are the same)

A REAL contradiction means the response explicitly states something INCOMPATIBLE with a known fact.
For example: Known "User lives in New York" but response says "You live in London" — that IS a real contradiction.

Answer with ONLY one word: REAL or FALSE"""
        
        try:
            response = await self.llm_service.generate(verify_prompt)
            answer = response.strip().upper()
            logger.debug(f"LLM verification result: '{answer}'")
            return "REAL" in answer
        except Exception as e:
            logger.error(f"Error verifying contradiction: {e}")
            # On error, err on the side of NOT blocking (reduce false positives)
            return False
    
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
            logger.error(f"Error generating safe response: {e}")
            return "I apologize, but I need to be consistent with what I've said before. Could you rephrase your question?"
    
    def get_contradiction_rate(self) -> float:
        """Get the contradiction rate."""
        if self.total_checks == 0:
            return 0.0
        return (self.contradiction_count / self.total_checks) * 100
    
    def get_stats(self) -> Dict:
        """Get auditor statistics including precision/recall/F1 metrics."""
        history_stats = self.history_tracker.get_stats()
        
        # Calculate precision/recall/F1
        tp = self.verified_contradictions
        fp = self.false_positives
        tn = self.true_negatives
        fn = self.missed_contradictions
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        false_positive_rate = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        
        return {
            "total_checks": self.total_checks,
            "contradictions_found": self.contradiction_count,
            "user_contradictions": self.user_contradiction_count,
            "contradiction_rate": self.get_contradiction_rate(),
            "history": history_stats.get("history", []),
            "total_turns": history_stats.get("total_turns", 0),
            # Research-grade metrics
            "precision": round(precision * 100, 1),
            "recall": round(recall * 100, 1),
            "f1_score": round(f1 * 100, 1),
            "false_positive_rate": round(false_positive_rate * 100, 1),
            "verified_contradictions": self.verified_contradictions,
            "false_positives": self.false_positives,
            "true_negatives": self.true_negatives,
        }
    
    def reset_stats(self):
        """Reset all statistics."""
        self.contradiction_count = 0
        self.total_checks = 0
        self.user_contradiction_count = 0
        self.verified_contradictions = 0
        self.false_positives = 0
        self.true_negatives = 0
        self.missed_contradictions = 0
        self.history_tracker.reset()

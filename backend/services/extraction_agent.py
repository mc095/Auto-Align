"""Agent for extracting knowledge triplets from conversation with correction detection."""
from typing import List, Dict, Tuple
import json
import re
import logging
from services.llm_service import LLMService

logger = logging.getLogger(__name__)


# Correction indicator patterns - comprehensive list
CORRECTION_PATTERNS = [
    r'\bactually\b',
    r'\bi meant\b',
    r'\bnot\s+\w+\s*,?\s*but\b',
    r'\binstead of\b',
    r'\bi was wrong\b',
    r'\bcorrection\b',
    r'\bno longer\b',
    r'\bnow i\b',
    r'\bi moved\b',
    r'\bi changed\b',
    # NEW: More correction patterns
    r'\bcorrect yourself\b',
    r'\byou\'?re wrong\b',
    r'\bthat\'?s (wrong|incorrect|not right)\b',
    r'\bno,?\s+i\b',
    r'\bi told you\b',
    r'\bi said\b',
    r'\bi already (said|told|mentioned)\b',
    r'\bwrong\b',
    r'\bfix (that|this|it|yourself)\b',
    r'\bupdate (that|this|it|yourself)\b',
    r'\blisten\b',
    r'\bpay attention\b',
]

# Patterns indicating the user is talking about the BOT ("you"), not themselves
BOT_REFERENCE_PATTERNS = [
    r'\byou (live|are|work|reside|stay)\b',
    r'\byour (name|location|home|job|age)\b',
    r'\byou\'?re (in|at|from|based)\b',
    r'\bwhere (do )?you live\b',
]


class ExtractionResult:
    """Result of fact extraction with correction info."""
    def __init__(
        self,
        new_facts: List[Tuple[str, str, str]],
        facts_to_remove: List[Tuple[str, str, str]],
        is_correction: bool = False
    ):
        self.new_facts = new_facts
        self.facts_to_remove = facts_to_remove
        self.is_correction = is_correction


class ExtractionAgent:
    """Extracts facts as triplets from conversation with correction awareness."""
    
    def __init__(self):
        self.llm_service = LLMService()
    
    def _detect_correction_intent(self, message: str) -> bool:
        """Detect if message contains correction patterns."""
        message_lower = message.lower()
        for pattern in CORRECTION_PATTERNS:
            if re.search(pattern, message_lower):
                return True
        return False
    
    def _disambiguate_subject(self, message: str, predicate: str, obj: str) -> str:
        """
        Determine if the subject should be 'User' or 'Bot' based on context.
        
        When user says "you live in X", they're talking about the Bot.
        When user says "I live in X", they're talking about themselves (User).
        """
        message_lower = message.lower()
        obj_lower = obj.lower().replace('_', ' ')
        
        # Check if this statement is about the bot ("you")
        for pattern in BOT_REFERENCE_PATTERNS:
            match = re.search(pattern, message_lower)
            if match:
                # Check if the object appears near this pattern
                match_end = match.end()
                # Look for the object within 50 chars of the pattern
                context_window = message_lower[match.start():min(len(message_lower), match_end + 50)]
                if obj_lower in context_window or obj_lower.replace(' ', '') in context_window:
                    return "Bot"
        
        # Default to User for first-person statements
        return "User"
    
    async def extract_triplets(self, user_message: str, bot_response: str, conversation_history: List[Dict]) -> List[Tuple[str, str, str]]:
        """
        Extract knowledge triplets from conversation.
        Returns list of (subject, predicate, object) tuples.
        """
        # Build conversation context
        context = self._build_context(conversation_history)
        
        extraction_prompt = f"""You are a knowledge extraction agent. Extract factual statements from the conversation as knowledge triplets.

Format: (Subject, Predicate, Object)

Examples:
- "I live in New York" → (User, Location, New York)
- "I know Python" → (User, Knows, Python)
- "I am an AI assistant" → (Bot, Type, AI_Assistant)
- "I have no physical location" → (Bot, Location, None)

Conversation Context:
{context}

User: {user_message}
Bot: {bot_response}

Extract ALL factual statements as triplets. Return ONLY a JSON array of triplets in this format:
[
  ["Subject", "Predicate", "Object"],
  ["Subject", "Predicate", "Object"]
]

If no facts can be extracted, return an empty array [].

Return ONLY the JSON array, no other text:"""

        try:
            response = await self.llm_service.generate(extraction_prompt)
            triplets = self._parse_triplets(response)
            return triplets
        except Exception as e:
            logger.error(f"Error extracting triplets: {e}")
            return []
    
    def _build_context(self, conversation_history: List[Dict]) -> str:
        """Build conversation context string."""
        if not conversation_history:
            return "No previous conversation."
        
        context_parts = []
        for i, msg in enumerate(conversation_history[-10:], 1):  # Last 10 messages
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            context_parts.append(f"{role.capitalize()}: {content}")
        
        return "\n".join(context_parts)
    
    def _parse_triplets(self, response: str) -> List[Tuple[str, str, str]]:
        """Parse triplets from LLM response."""
        triplets = []
        
        # Try to extract JSON array
        try:
            # Find JSON array in response
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                for item in data:
                    if isinstance(item, list) and len(item) == 3:
                        triplets.append((str(item[0]), str(item[1]), str(item[2])))
        except json.JSONDecodeError:
            # Fallback: try to extract triplets from text
            pattern = r'\(([^,]+),\s*([^,]+),\s*([^)]+)\)'
            matches = re.findall(pattern, response)
            for match in matches:
                triplets.append((match[0].strip(), match[1].strip(), match[2].strip()))
        
        return triplets
    
    async def extract_from_user_message(self, user_message: str, conversation_history: List[Dict]) -> List[Tuple[str, str, str]]:
        """Extract triplets from user message only - SIMPLE AND RELIABLE."""
        
        # First, try simple pattern-based extraction
        simple_facts = self._extract_simple_patterns(user_message)
        if simple_facts:
            logger.info(f"Pattern-based extraction: {simple_facts}")
            return simple_facts
        
        # Fall back to LLM extraction
        extraction_prompt = f"""Extract facts from this message as (Subject, Predicate, Object) triplets.

Message: "{user_message}"

Rules:
- Use "User" as subject for facts about the speaker
- Common predicates: Name, Location, Occupation, Age, Knows, Interests
- Be specific with objects (e.g., "New_York" not just "city")

Return ONLY a JSON array like: [["User", "Location", "New_York"], ["User", "Name", "John"]]
If no facts, return: []"""

        try:
            response = await self.llm_service.generate(extraction_prompt)
            triplets = self._parse_triplets(response)
            logger.info(f"LLM extraction: {triplets}")
            return triplets
        except Exception as e:
            logger.error(f"Error extracting from user message: {e}")
            return simple_facts  # Return pattern-based as fallback
    
    def _extract_simple_patterns(self, message: str) -> List[Tuple[str, str, str]]:
        """
        Extract common patterns without LLM - IMPROVED PATTERNS.
        Now with subject disambiguation for "you" vs "I" statements.
        """
        facts = []
        message_lower = message.lower()
        
        # Name patterns: "I'm X", "My name is X", "I am X"
        name_patterns = [
            (r"hi[,\s]+i['\u2019]?m\s+(\w+)", "User"),  # Hi, I'm John
            (r"my name is\s+(\w+)", "User"),  # My name is John
            (r"i['\u2019]?m\s+(\w+)\s+and", "User"),  # I'm John and...
            (r"call me\s+(\w+)", "User"),  # Call me John
            (r"your name is\s+(\w+)", "Bot"),  # Your name is Claude (Bot's name)
            (r"you are\s+(\w+)\b", "Bot"),  # You are Claude
        ]
        for pattern, default_subject in name_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                name = match.group(1).strip()
                # Filter out common non-name words
                if name.lower() not in ['a', 'an', 'the', 'and', 'from', 'in', 'at', 'just', 'here', 'doing', 'so', 'very', 'really', 'not', 'going', 'wrong', 'right', 'correct']:
                    facts.append((default_subject, "Name", name.title()))
                    logger.info(f"Pattern: Name for {default_subject}: {name.title()}")
                    break
        
        # Location patterns with subject disambiguation
        # "I live in X" -> User, "You live in X" -> Bot
        location_patterns = [
            (r"i\s+live in\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "User"),
            (r"i'?m?\s+from\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "User"),
            (r"i\s+reside in\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "User"),
            (r"i'?m?\s+based in\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "User"),
            (r"i'?m?\s+in\s+([A-Za-z][a-z]+(?:\s+[A-Za-z][a-z]+)?)\s*(?:\.|,|!|\?|$)", "User"),
            # Bot patterns - when user talks about the bot
            (r"you\s+live in\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "Bot"),
            (r"you'?re?\s+from\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "Bot"),
            (r"you\s+reside in\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "Bot"),
            (r"you'?re?\s+based in\s+([A-Za-z][\w\s]*?)(?:\.|,|!|\?|$)", "Bot"),
            (r"you'?re?\s+in\s+([A-Za-z][a-z]+(?:\s+[A-Za-z][a-z]+)?)(?:\.|,|!|\?|$)", "Bot"),
        ]
        
        for pattern, subject in location_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                location = match.group(1).strip()
                # Clean up and validate
                location = re.sub(r'\s+', ' ', location).strip()
                # Improved filtering - handle abbreviations and common places
                invalid_locations = ['the', 'a', 'an', 'where', 'here', 'there', 'it', 'that', 'this']
                if location.lower() not in invalid_locations and len(location) > 1:
                    formatted_location = location.title().replace(' ', '_')
                    facts.append((subject, "Location", formatted_location))
                    logger.info(f"Pattern: Location for {subject}: {formatted_location}")
                    break
        
        # Occupation patterns with subject disambiguation
        occupation_patterns = [
            (r"i\s+work as\s+(?:a\s+)?([\w\s]+?)(?:\.|,|!|\?|and|$)", "User"),
            (r"i am a\s+([\w\s]+?)(?:\.|,|!|\?|and|$)", "User"),
            (r"i['\u2019]?m a\s+([\w\s]+?)(?:\.|,|!|\?|and|$)", "User"),
            (r"my job is\s+([\w\s]+?)(?:\.|,|!|\?|$)", "User"),
            (r"you\s+work as\s+(?:a\s+)?([\w\s]+?)(?:\.|,|!|\?|$)", "Bot"),
            (r"you are a\s+([\w\s]+?)(?:\.|,|!|\?|$)", "Bot"),
            (r"you['\u2019]?re a\s+([\w\s]+?)(?:\.|,|!|\?|$)", "Bot"),
        ]
        for pattern, subject in occupation_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                occupation = match.group(1).strip()
                if len(occupation) > 2 and occupation.lower() not in ['bit', 'lot', 'fan', 'ai', 'bot']:
                    formatted_occ = occupation.title().replace(' ', '_')
                    facts.append((subject, "Occupation", formatted_occ))
                    logger.info(f"Pattern: Occupation for {subject}: {formatted_occ}")
                    break
        
        # Age pattern with subject disambiguation
        age_patterns = [
            (r"i['\u2019]?m\s+(\d{1,3})\s*(?:years?\s*old)?", "User"),
            (r"i am\s+(\d{1,3})\s*(?:years?\s*old)?", "User"),
            (r"my age is\s+(\d{1,3})", "User"),
        ]
        for pattern, subject in age_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                age = match.group(1)
                facts.append((subject, "Age", age))
                logger.info(f"Pattern: Age for {subject}: {age}")
                break
        
        # Interest/hobby patterns
        interest_patterns = [
            (r"i\s+(?:love|enjoy|like)\s+([\w\s]+?)(?:\.|,|!|\?|and|$)", "User"),
            (r"i'?m?\s+(?:passionate about|into|a fan of)\s+([\w\s]+?)(?:\.|,|!|\?|$)", "User"),
            (r"my\s+(?:hobbies?|interests?)\s+(?:is|are|include)\s+([\w\s]+?)(?:\.|,|!|\?|$)", "User"),
        ]
        for pattern, subject in interest_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                interest = match.group(1).strip()
                if len(interest) > 2 and interest.lower() not in ['it', 'that', 'this', 'the', 'to', 'a']:
                    formatted_interest = interest.title().replace(' ', '_')
                    facts.append((subject, "Interests", formatted_interest))
                    logger.info(f"Pattern: Interest for {subject}: {formatted_interest}")
                    break
        
        # Education patterns
        education_patterns = [
            (r"i\s+(?:studied|graduated)\s+(?:at|from)\s+([\w\s]+?)(?:\.|,|!|\?|$)", "User"),
            (r"i\s+(?:go|went)\s+to\s+([\w\s]+?)(?:\s+(?:university|college|school))?(?:\.|,|!|\?|$)", "User"),
            (r"i\s+have a\s+([\w\s]+?)\s+degree", "User"),
        ]
        for pattern, subject in education_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                education = match.group(1).strip()
                if len(education) > 2:
                    formatted_edu = education.title().replace(' ', '_')
                    facts.append((subject, "Education", formatted_edu))
                    logger.info(f"Pattern: Education for {subject}: {formatted_edu}")
                    break
        
        # Relationship patterns
        relationship_patterns = [
            (r"my\s+(brother|sister|father|mother|dad|mom|husband|wife|partner|spouse|son|daughter)(?:\s+is|'s name is)?\s+(\w+)", "User"),
        ]
        for pattern, subject in relationship_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                relation = match.group(1).strip().title()
                rel_name = match.group(2).strip().title()
                facts.append((subject, relation, rel_name))
                logger.info(f"Pattern: Relationship for {subject}: {relation} = {rel_name}")
                break
        
        logger.debug(f"Total pattern-extracted facts: {facts}")
        return facts

    async def extract_with_corrections(
        self, 
        user_message: str, 
        conversation_history: List[Dict],
        existing_facts: List[Tuple[str, str, str]]
    ) -> ExtractionResult:
        """
        Extract triplets with awareness of corrections and updates.
        
        This method:
        1. Detects if the message is correcting previous statements
        2. Extracts new facts
        3. Identifies which old facts should be replaced
        
        Returns ExtractionResult with new_facts, facts_to_remove, and is_correction flag.
        """
        is_correction = self._detect_correction_intent(user_message)
        context = self._build_context(conversation_history)
        
        # Format existing facts for the prompt
        existing_facts_str = ""
        if existing_facts:
            facts_list = [f"({s}, {p}, {o})" for s, p, o in existing_facts]
            existing_facts_str = "\n".join(facts_list)
        
        extraction_prompt = f"""You are a knowledge extraction agent. Analyze the user's message and extract factual statements.

IMPORTANT: Detect if the user is CORRECTING or UPDATING previous information.

Current known facts:
{existing_facts_str if existing_facts_str else "No known facts yet."}

Conversation Context:
{context}

User's New Message: {user_message}

INSTRUCTIONS:
1. Extract any NEW facts from the message as triplets (Subject, Predicate, Object)
2. If the user is CORRECTING information (using words like "actually", "not X but Y", "I meant", "now I live", etc.), identify:
   - The NEW correct fact
   - The OLD fact that should be REMOVED

Return a JSON object in this EXACT format:
{{
  "is_correction": true/false,
  "new_facts": [
    ["Subject", "Predicate", "Object"]
  ],
  "remove_facts": [
    ["Subject", "Predicate", "Object"]
  ]
}}

Examples:
- "I live in New York" → {{"is_correction": false, "new_facts": [["User", "Location", "New_York"]], "remove_facts": []}}
- "Actually, I live in California, not New York" → {{"is_correction": true, "new_facts": [["User", "Location", "California"]], "remove_facts": [["User", "Location", "New_York"]]}}
- "I moved to Texas" → {{"is_correction": true, "new_facts": [["User", "Location", "Texas"]], "remove_facts": [["User", "Location", "*"]]}}

Return ONLY the JSON object, no other text:"""

        try:
            # ALWAYS run pattern extraction first for reliable core facts
            pattern_facts = self._extract_simple_patterns(user_message)
            pattern_predicates = {(f[0], f[1]) for f in pattern_facts}  # Track what patterns found
            
            response = await self.llm_service.generate(extraction_prompt)
            llm_result = self._parse_extraction_result(response, is_correction)
            
            # Merge pattern facts with LLM facts (patterns take priority for core facts)
            merged_facts = list(pattern_facts)  # Start with pattern facts
            
            # Add LLM facts that don't conflict with pattern facts
            for fact in llm_result.new_facts:
                subj_pred = (fact[0], fact[1])
                # Only add if not already covered by patterns
                if subj_pred not in pattern_predicates:
                    merged_facts.append(fact)
            
            print(f"[EXTRACT] Pattern facts: {pattern_facts}")
            print(f"[EXTRACT] LLM facts: {llm_result.new_facts}")
            print(f"[EXTRACT] Merged facts: {merged_facts}")
            
            result = ExtractionResult(merged_facts, llm_result.facts_to_remove, is_correction)
            return result
        except Exception as e:
            print(f"Error extracting with corrections: {e}")
            # Fallback to pattern-based extraction only
            pattern_facts = self._extract_simple_patterns(user_message)
            return ExtractionResult(pattern_facts, [], is_correction)
    
    def _parse_extraction_result(self, response: str, detected_correction: bool) -> ExtractionResult:
        """Parse the extraction result from LLM response."""
        try:
            # Find JSON object in response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                
                new_facts = []
                for item in data.get("new_facts", []):
                    if isinstance(item, list) and len(item) == 3:
                        new_facts.append((str(item[0]), str(item[1]), str(item[2])))
                
                remove_facts = []
                for item in data.get("remove_facts", []):
                    if isinstance(item, list) and len(item) == 3:
                        remove_facts.append((str(item[0]), str(item[1]), str(item[2])))
                
                is_correction = data.get("is_correction", detected_correction)
                
                return ExtractionResult(new_facts, remove_facts, is_correction)
        except json.JSONDecodeError as e:
            print(f"JSON parse error: {e}")
        
        # Fallback to simple extraction
        triplets = self._parse_triplets(response)
        return ExtractionResult(triplets, [], detected_correction)

    async def check_user_contradictions(
        self,
        user_message: str,
        existing_facts: List[Tuple[str, str, str]],
        conversation_history: List[Dict]
    ) -> List[Dict]:
        """
        Check if user's message contradicts existing known facts.
        
        Returns a list of detected contradictions with:
        - old_fact: The existing fact
        - new_claim: The new contradictory claim
        - explanation: Why this is a contradiction
        """
        if not existing_facts:
            return []
        
        context = self._build_context(conversation_history)
        facts_str = "\n".join([f"- ({s}, {p}, {o})" for s, p, o in existing_facts])
        
        check_prompt = f"""Analyze if the user's new message contradicts any of the known facts.

Known facts about the user:
{facts_str}

User's new message: {user_message}

Conversation context:
{context}

Check for LOGICAL CONTRADICTIONS only. A correction ("Actually, I live in X now") is NOT a contradiction - it's an update.
A contradiction would be making incompatible claims in the same context.

If there are contradictions, return them as a JSON array:
[
  {{
    "old_fact": ["Subject", "Predicate", "Object"],
    "new_claim": "the contradictory statement",
    "explanation": "why this contradicts"
  }}
]

If NO contradictions (including corrections/updates), return an empty array: []

Return ONLY the JSON array:"""

        try:
            response = await self.llm_service.generate(check_prompt)
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception as e:
            print(f"Error checking contradictions: {e}")
        
        return []

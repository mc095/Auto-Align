"""Unit tests for GraphStore — contradiction detection, semantic matching, and fact management."""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.graph_store import GraphStore


class TestObjectsMatch:
    """Test the _objects_match() semantic equivalence method."""

    def test_exact_match(self, graph_store):
        assert graph_store._objects_match("New_York", "New_York") is True

    def test_case_insensitive(self, graph_store):
        assert graph_store._objects_match("new_york", "New_York") is True

    def test_containment_ai(self, graph_store):
        """AI should match AI_Assistant (containment)."""
        assert graph_store._objects_match("AI", "AI_Assistant") is True
        assert graph_store._objects_match("AI_Assistant", "AI") is True

    def test_containment_substrings(self, graph_store):
        assert graph_store._objects_match("York", "New_York") is True

    def test_alias_lookup(self, graph_store):
        """NYC should match New_York via OBJECT_ALIASES."""
        assert graph_store._objects_match("NYC", "New_York") is True
        assert graph_store._objects_match("new_york", "nyc") is True

    def test_no_match_different(self, graph_store):
        """Completely different values should NOT match."""
        assert graph_store._objects_match("London", "New_York") is False
        assert graph_store._objects_match("Doctor", "Engineer") is False

    def test_alias_shared_group(self, graph_store):
        """software_engineer and developer share aliases."""
        assert graph_store._objects_match("software_engineer", "developer") is True

    def test_no_separator_match(self, graph_store):
        """Matching without underscores/spaces."""
        assert graph_store._objects_match("new_york", "newyork") is True
        assert graph_store._objects_match("AI_Assistant", "aiassistant") is True


class TestPredicatesMatch:
    """Test predicate synonym matching."""

    def test_same_predicate(self, graph_store):
        assert graph_store._predicates_match("location", "location") is True

    def test_synonym_match(self, graph_store):
        assert graph_store._predicates_match("location", "lives_in") is True
        assert graph_store._predicates_match("name", "called") is True
        assert graph_store._predicates_match("occupation", "works_as") is True

    def test_no_match(self, graph_store):
        assert graph_store._predicates_match("location", "occupation") is False
        assert graph_store._predicates_match("name", "age") is False

    def test_interest_synonyms(self, graph_store):
        assert graph_store._predicates_match("interests", "likes") is True
        assert graph_store._predicates_match("hobbies", "enjoys") is True


class TestCheckContradiction:
    """Test contradiction detection with false positive prevention."""

    def test_no_contradiction_same_value(self, graph_store_with_facts):
        """Same subject-predicate-object should NOT be a contradiction."""
        is_contra, conflicts = graph_store_with_facts.check_contradiction(
            "User", "Location", "New_York"
        )
        assert is_contra is False
        assert len(conflicts) == 0

    def test_contradiction_different_location(self, graph_store_with_facts):
        """Different location for same subject SHOULD be a contradiction."""
        is_contra, conflicts = graph_store_with_facts.check_contradiction(
            "User", "Location", "London"
        )
        assert is_contra is True
        assert len(conflicts) > 0

    def test_no_false_positive_ai_variants(self, graph_store_with_facts):
        """AI vs AI_Assistant should NOT trigger a contradiction."""
        is_contra, conflicts = graph_store_with_facts.check_contradiction(
            "Bot", "Type", "AI"
        )
        assert is_contra is False, f"False positive! AI should match AI_Assistant. Conflicts: {conflicts}"

    def test_no_false_positive_nyc(self, graph_store):
        """NYC vs New_York should NOT trigger a contradiction."""
        graph_store.add_triplet("User", "Location", "New_York", source="test")
        is_contra, conflicts = graph_store.check_contradiction(
            "User", "Location", "NYC"
        )
        assert is_contra is False, f"False positive! NYC should match New_York. Conflicts: {conflicts}"

    def test_generic_values_ignored(self, graph_store):
        """Generic values like 'digital' or 'virtual' should not trigger contradictions."""
        graph_store.add_triplet("Bot", "Location", "digital", source="test")
        is_contra, conflicts = graph_store.check_contradiction(
            "Bot", "Location", "virtual"
        )
        assert is_contra is False

    def test_non_singular_predicate_no_contradiction(self, graph_store):
        """Non-singular predicates (e.g., 'knows') should never contradict."""
        graph_store.add_triplet("User", "Knows", "Python", source="test")
        is_contra, conflicts = graph_store.check_contradiction(
            "User", "Knows", "JavaScript"
        )
        assert is_contra is False

    def test_occupation_synonym_contradiction(self, graph_store_with_facts):
        """works_as should be matched as synonym for occupation."""
        is_contra, conflicts = graph_store_with_facts.check_contradiction(
            "User", "works_as", "Doctor"
        )
        assert is_contra is True


class TestGetAllFactsFormatted:
    """Test complete graph memory export."""

    def test_empty_graph(self, graph_store):
        result = graph_store.get_all_facts_formatted()
        assert result == ""

    def test_facts_grouped_by_subject(self, graph_store_with_facts):
        result = graph_store_with_facts.get_all_facts_formatted()
        assert "About User:" in result
        assert "About Bot:" in result
        assert "Name:" in result or "name:" in result.lower()

    def test_no_truncation(self, graph_store):
        """ALL facts must be present, no truncation."""
        for i in range(50):
            graph_store.add_triplet("User", "Knows", f"Skill_{i}", source="test")
        result = graph_store.get_all_facts_formatted()
        # Formatted output converts underscores to spaces
        for i in range(50):
            assert f"Skill {i}" in result, f"Skill {i} is missing from formatted output!"

    def test_grouped_dict(self, graph_store_with_facts):
        grouped = graph_store_with_facts.get_facts_grouped_by_subject()
        assert "User" in grouped
        assert len(grouped["User"]) >= 3  # Name, Location, Occupation at minimum


class TestUpdateFact:
    """Test fact update mechanics for singular predicates."""

    def test_update_replaces_old(self, graph_store_with_facts):
        result = graph_store_with_facts.update_fact("User", "Location", "London", source="test")
        assert result["added"] is True
        assert result["removed"] is not None
        # Verify graph now has London, not New_York
        facts = graph_store_with_facts.get_all_facts()
        locations = [(s, p, o) for s, p, o in facts if s == "user" and "location" in p.lower()]
        assert any("London" in o or "london" in o for s, p, o in locations)

    def test_remove_by_subject_predicate(self, graph_store_with_facts):
        removed = graph_store_with_facts.remove_facts_by_subject_predicate("User", "Location")
        assert len(removed) > 0

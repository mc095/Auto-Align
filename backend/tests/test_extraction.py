"""Unit tests for ExtractionAgent — pattern extraction and correction detection."""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.extraction_agent import ExtractionAgent, ExtractionResult


class TestPatternExtraction:
    """Test _extract_simple_patterns for various fact types."""

    def test_name_hi_im(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("Hi, I'm John and I live in NYC")
        names = [f for f in facts if f[1] == "Name"]
        assert len(names) >= 1
        assert names[0][2] == "John"

    def test_name_my_name_is(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("My name is Sarah")
        names = [f for f in facts if f[1] == "Name"]
        assert len(names) >= 1
        assert names[0][2] == "Sarah"

    def test_location_i_live_in(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("I live in New York")
        locations = [f for f in facts if f[1] == "Location"]
        assert len(locations) >= 1
        assert "new_york" in locations[0][2].lower().replace(" ", "_")

    def test_location_bot_reference(self, extraction_agent):
        """'You live in X' should assign location to Bot."""
        facts = extraction_agent._extract_simple_patterns("You live in London")
        locations = [f for f in facts if f[1] == "Location"]
        assert len(locations) >= 1
        assert locations[0][0] == "Bot"

    def test_occupation_i_work_as(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("I work as a software engineer")
        occupations = [f for f in facts if f[1] == "Occupation"]
        assert len(occupations) >= 1

    def test_age_extraction(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("I'm 25 years old")
        ages = [f for f in facts if f[1] == "Age"]
        assert len(ages) >= 1
        assert ages[0][2] == "25"

    def test_interest_extraction(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("I love cooking")
        interests = [f for f in facts if f[1] == "Interests"]
        assert len(interests) >= 1
        assert "cooking" in interests[0][2].lower()

    def test_education_extraction(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("I studied at MIT")
        education = [f for f in facts if f[1] == "Education"]
        assert len(education) >= 1
        assert "mit" in education[0][2].lower()

    def test_relationship_extraction(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("My brother is David")
        relations = [f for f in facts if f[1] == "Brother"]
        assert len(relations) >= 1
        assert relations[0][2] == "David"

    def test_empty_message(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("")
        assert facts == []

    def test_no_facts_message(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns("Hello, how are you?")
        # Should not extract spurious facts from greetings
        names = [f for f in facts if f[1] == "Name"]
        assert len(names) == 0

    def test_multi_fact_message(self, extraction_agent):
        facts = extraction_agent._extract_simple_patterns(
            "Hi, I'm Alice and I live in San Francisco"
        )
        assert len(facts) >= 2
        names = [f for f in facts if f[1] == "Name"]
        locations = [f for f in facts if f[1] == "Location"]
        assert len(names) >= 1
        assert len(locations) >= 1


class TestCorrectionDetection:
    """Test _detect_correction_intent."""

    def test_actually_keyword(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("Actually, I live in London") is True

    def test_i_meant(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("I meant to say New York") is True

    def test_not_x_but_y(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("Not London, but Paris") is True

    def test_no_correction(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("I live in New York") is False

    def test_i_moved(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("I moved to Texas") is True

    def test_thats_wrong(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("That's wrong, I'm from LA") is True

    def test_i_changed(self, extraction_agent):
        assert extraction_agent._detect_correction_intent("I changed my job to teaching") is True


class TestSubjectDisambiguation:
    """Test _disambiguate_subject for User vs Bot."""

    def test_user_first_person(self, extraction_agent):
        subject = extraction_agent._disambiguate_subject(
            "I live in New York", "Location", "New York"
        )
        assert subject == "User"

    def test_bot_second_person(self, extraction_agent):
        subject = extraction_agent._disambiguate_subject(
            "You live in London", "Location", "London"
        )
        assert subject == "Bot"

    def test_default_user(self, extraction_agent):
        subject = extraction_agent._disambiguate_subject(
            "The weather is nice in Paris", "Location", "Paris"
        )
        assert subject == "User"


class TestExtractionResult:
    """Test ExtractionResult data class."""

    def test_basic_construction(self):
        result = ExtractionResult(
            new_facts=[("User", "Name", "John")],
            facts_to_remove=[],
            is_correction=False
        )
        assert len(result.new_facts) == 1
        assert result.is_correction is False
        assert len(result.facts_to_remove) == 0

    def test_correction_result(self):
        result = ExtractionResult(
            new_facts=[("User", "Location", "London")],
            facts_to_remove=[("User", "Location", "New_York")],
            is_correction=True
        )
        assert result.is_correction is True
        assert len(result.facts_to_remove) == 1

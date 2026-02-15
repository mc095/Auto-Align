"""Shared test fixtures for the Auto-Align test suite."""
import pytest
import sys
import os
from unittest.mock import MagicMock, patch

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.graph_store import GraphStore
from services.extraction_agent import ExtractionAgent, ExtractionResult


@pytest.fixture
def graph_store():
    """Create a fresh GraphStore instance for each test."""
    store = GraphStore()
    return store


@pytest.fixture
def graph_store_with_facts(graph_store):
    """Create a GraphStore pre-loaded with common test facts."""
    graph_store.add_triplet("User", "Name", "John", source="test")
    graph_store.add_triplet("User", "Location", "New_York", source="test")
    graph_store.add_triplet("User", "Occupation", "Software_Engineer", source="test")
    graph_store.add_triplet("User", "Age", "30", source="test")
    graph_store.add_triplet("Bot", "Type", "AI_Assistant", source="test")
    return graph_store


@pytest.fixture
def extraction_agent():
    """Create an ExtractionAgent with a mocked LLMService (no API key needed)."""
    with patch('services.extraction_agent.LLMService') as MockLLM:
        mock_llm_instance = MagicMock()
        MockLLM.return_value = mock_llm_instance
        agent = ExtractionAgent()
        return agent


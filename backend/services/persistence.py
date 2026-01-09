"""Persistence service for saving and loading conversations."""
import json
import os
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path


class PersistenceService:
    """Handles saving and loading conversations."""
    
    def __init__(self, storage_dir: str = "data"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(exist_ok=True)
    
    def save_conversation(self, conversation_id: str, messages: List[Dict], graph_data: Dict, stats: Dict) -> str:
        """Save a conversation to disk."""
        timestamp = datetime.now().isoformat()
        filename = f"conversation_{conversation_id}_{timestamp.replace(':', '-')}.json"
        filepath = self.storage_dir / filename
        
        data = {
            "conversation_id": conversation_id,
            "timestamp": timestamp,
            "messages": messages,
            "graph_data": graph_data,
            "stats": stats
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        return str(filepath)
    
    def load_conversation(self, filepath: str) -> Optional[Dict]:
        """Load a conversation from disk."""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading conversation: {e}")
            return None
    
    def list_conversations(self) -> List[Dict]:
        """List all saved conversations."""
        conversations = []
        for filepath in self.storage_dir.glob("conversation_*.json"):
            try:
                data = self.load_conversation(str(filepath))
                if data:
                    conversations.append({
                        "filepath": str(filepath),
                        "timestamp": data.get("timestamp"),
                        "message_count": len(data.get("messages", [])),
                        "conversation_id": data.get("conversation_id")
                    })
            except Exception as e:
                print(f"Error reading {filepath}: {e}")
        
        # Sort by timestamp, newest first
        conversations.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return conversations



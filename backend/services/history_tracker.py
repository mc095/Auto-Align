"""Tracks historical metrics for analytics."""
from typing import List, Dict, Optional
from datetime import datetime
import json


class HistoryTracker:
    """Tracks historical metrics over time."""
    
    def __init__(self):
        self.contradiction_history: List[Dict] = []
        self.max_history = 100  # Keep last 100 data points
    
    def record_check(self, was_contradiction: bool, timestamp: Optional[datetime] = None):
        """Record a single check result."""
        if timestamp is None:
            timestamp = datetime.now()
        
        self.contradiction_history.append({
            "timestamp": timestamp.isoformat(),
            "was_contradiction": was_contradiction,
            "turn": len(self.contradiction_history) + 1
        })
        
        # Keep only last N entries
        if len(self.contradiction_history) > self.max_history:
            self.contradiction_history = self.contradiction_history[-self.max_history:]
    
    def get_contradiction_rate_history(self) -> List[Dict]:
        """Get contradiction rate over time (rolling window)."""
        if not self.contradiction_history:
            return []
        
        history = []
        window_size = 10  # Calculate rate over last 10 turns
        
        for i in range(len(self.contradiction_history)):
            start_idx = max(0, i - window_size + 1)
            window = self.contradiction_history[start_idx:i+1]
            
            if window:
                contradictions = sum(1 for entry in window if entry["was_contradiction"])
                rate = (contradictions / len(window)) * 100
                
                history.append({
                    "turn": window[-1]["turn"],
                    "timestamp": window[-1]["timestamp"],
                    "rate": rate,
                    "checks": len(window)
                })
        
        return history
    
    def get_stats(self) -> Dict:
        """Get historical statistics."""
        if not self.contradiction_history:
            return {
                "total_turns": 0,
                "history": []
            }
        
        return {
            "total_turns": len(self.contradiction_history),
            "history": self.get_contradiction_rate_history()
        }
    
    def reset(self):
        """Reset history."""
        self.contradiction_history = []


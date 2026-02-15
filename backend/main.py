"""Main FastAPI application."""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware

from typing import List, Dict, Optional
import json
import logging
import traceback

from services.graph_store import GraphStore
from services.auditor import LogicalAuditor
from services.extraction_agent import ExtractionAgent
from services.llm_service import LLMService
from config import settings
from routes import auth_router, session_router
from database import init_db, SessionLocal
from auth import decode_token
from models import ChatSession, Message

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Dialectical Hallucination Detector")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(auth_router)
app.include_router(session_router)

# Global services (per-session in the future)
graph_store = GraphStore()
auditor = LogicalAuditor(graph_store)
extraction_agent = ExtractionAgent()
llm_service = LLMService()

# Conversation state per connection
conversations: Dict[str, List[Dict]] = {}
connection_sessions: Dict[str, int] = {}  # connection_id -> session_id
connection_timestamps: Dict[str, float] = {}  # connection_id -> last activity timestamp

# Cleanup stale connections (older than 1 hour)
CONNECTION_TIMEOUT_SECONDS = 3600

def cleanup_stale_connections():
    """Remove connections that have been inactive for too long."""
    import time
    current_time = time.time()
    stale_connections = [
        conn_id for conn_id, timestamp in connection_timestamps.items()
        if current_time - timestamp > CONNECTION_TIMEOUT_SECONDS
    ]
    for conn_id in stale_connections:
        if conn_id in conversations:
            del conversations[conn_id]
        if conn_id in connection_sessions:
            del connection_sessions[conn_id]
        if conn_id in connection_timestamps:
            del connection_timestamps[conn_id]
        logger.info(f"Cleaned up stale connection: {conn_id}")


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        logger.warning("Running without database - auth features disabled")


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    session_id: Optional[int] = Query(None)
):
    """WebSocket endpoint for real-time conversation."""
    connection_id = None
    user_id = None
    db_session_id = session_id
    
    try:
        await websocket.accept()
        connection_id = str(id(websocket))
        conversations[connection_id] = []
        
        # Track connection timestamp and cleanup stale ones
        import time
        connection_timestamps[connection_id] = time.time()
        cleanup_stale_connections()
        
        logger.info(f"WebSocket connection opened: {connection_id}")
        
        # Try to authenticate user from token
        if token:
            payload = decode_token(token)
            if payload:
                user_id = payload.get("sub")
                logger.info(f"Authenticated user: {user_id}")
        
        # Load existing session messages if provided
        if db_session_id and user_id:
            try:
                db = SessionLocal()
                session = db.query(ChatSession).filter(
                    ChatSession.id == db_session_id,
                    ChatSession.user_id == user_id
                ).first()
                if session:
                    messages = db.query(Message).filter(
                        Message.session_id == db_session_id
                    ).order_by(Message.created_at).all()
                    for msg in messages:
                        conversations[connection_id].append({
                            "role": msg.role,
                            "content": msg.content
                        })
                    connection_sessions[connection_id] = db_session_id
                    logger.info(f"Loaded {len(messages)} messages from session {db_session_id}")
                db.close()
            except Exception as e:
                logger.error(f"Error loading session: {e}")
        
        # Send initial graph state
        try:
            graph_data = graph_store.get_graph_data()
            await websocket.send_json({
                "type": "graph_update",
                "data": graph_data
            })
            logger.info("Sent initial graph update")
        except Exception as e:
            logger.error(f"Error sending initial graph data: {e}")
            traceback.print_exc()
        
        try:
            stats_data = auditor.get_stats()
            await websocket.send_json({
                "type": "stats",
                "data": stats_data
            })
            logger.info("Sent initial stats")
        except Exception as e:
            logger.error(f"Error sending initial stats: {e}")
            traceback.print_exc()
        
        while True:
            try:
                data = await websocket.receive_json()
                message_type = data.get("type")
                
                if message_type == "user_message":
                    user_message = data.get("message", "")
                    
                    if not user_message:
                        continue
                    
                    # Add user message to conversation
                    conversations[connection_id].append({
                        "role": "user",
                        "content": user_message
                    })
                    
                    # Save to database if authenticated
                    if user_id and connection_id in connection_sessions:
                        try:
                            db = SessionLocal()
                            msg = Message(
                                session_id=connection_sessions[connection_id],
                                role="user",
                                content=user_message
                            )
                            db.add(msg)
                            db.commit()
                            db.close()
                        except Exception as e:
                            logger.error(f"Error saving user message: {e}")
                    
                    # FIXED: Run extraction FIRST to update knowledge graph before generation
                    # This prevents the race condition where bot uses stale knowledge
                    await websocket.send_json({
                        "type": "thinking",
                        "data": {"message": "Extracting facts..."}
                    })
                    
                    # Step 1: Extract and process facts from user message FIRST
                    extraction_result = await auditor.process_user_message(
                        user_message, conversations[connection_id]
                    )
                    
                    # Step 2: NOW get ALL updated knowledge graph facts for the system prompt
                    # CRITICAL: Inject ALL facts — no truncation — this IS the semantic graph memory
                    all_facts_formatted = graph_store.get_all_facts_formatted()
                    
                    facts_context = ""
                    if all_facts_formatted:
                        facts_context = f"\n\n=== THINGS YOU KNOW (from this conversation) ===\n{all_facts_formatted}\n=== END ===\n"
                    
                    conversation_context = "\n".join([
                        f"{msg['role']}: {msg['content']}" 
                        for msg in conversations[connection_id][-10:]
                    ])
                    
                    system_prompt = f"""You are a warm, friendly AI assistant having a natural conversation.

PERSONALITY:
- Be conversational, warm, and genuinely interested in the person you're talking to.
- Respond like a thoughtful human friend would — with empathy, humor, and natural flow.
- Keep responses concise (2-3 sentences) unless the user asks for detail.
- Use casual, natural language. Avoid robotic or formal phrasing.

MEMORY RULES:
- You have memory of facts from this conversation (listed below).
- Use these facts SILENTLY to stay consistent — weave them naturally into conversation.
- NEVER announce that you "stored" or "remember" facts. NEVER say things like "You're already in my memory" or "I have that in my knowledge graph."
- If someone introduces themselves and you already know their name, just greet them naturally (e.g., "Hey Tony! What's up?" or "Good to see you again, Tony!").
- If asked a question whose answer is in your memory, just answer naturally without mentioning your memory system.
- NEVER contradict facts you know. They are ground truth.
{facts_context}"""
                    
                    # Step 3: Generate response with UPDATED facts
                    await websocket.send_json({
                        "type": "thinking",
                        "data": {"message": "Generating response..."}
                    })
                    
                    try:
                        draft_response = await llm_service.generate(
                            f"{conversation_context}\n\nUser: {user_message}\n\nAssistant:",
                            system_prompt
                        )
                    except Exception as e:
                        draft_response = e  # Will be handled below
                    
                    # Handle extraction results
                    if isinstance(extraction_result, Exception):
                        logger.error(f"Error in extraction: {extraction_result}")
                        traceback.print_exc()
                    else:
                        try:
                            # Send detailed extraction info to frontend
                            await websocket.send_json({
                                "type": "facts_extracted",
                                "data": {
                                    "new_facts": extraction_result.get("extraction_result").new_facts if extraction_result.get("extraction_result") else [],
                                    "facts_added": extraction_result.get("facts_added", 0),
                                    "facts_removed": extraction_result.get("facts_removed", []),
                                    "facts_updated": extraction_result.get("facts_updated", []),
                                    "is_correction": extraction_result.get("extraction_result").is_correction if extraction_result.get("extraction_result") else False
                                }
                            })
                            
                            # If user message has contradictions (not corrections), notify
                            if extraction_result.get("contradictions"):
                                await websocket.send_json({
                                    "type": "user_contradiction",
                                    "data": {
                                        "contradictions": extraction_result.get("contradictions", [])
                                    }
                                })
                        except Exception as e:
                            logger.error(f"Error processing extraction result: {e}")
                            traceback.print_exc()
                    
                    # Handle generation results
                    if isinstance(draft_response, Exception):
                        logger.error(f"Error generating response: {draft_response}")
                        traceback.print_exc()
                        await websocket.send_json({
                            "type": "bot_response",
                            "data": {
                                "message": "I apologize, but I encountered an error generating a response. Please check your API key configuration.",
                                "was_blocked": False,
                                "contradictions": [],
                                "original_draft": None
                            }
                        })
                        continue
                    
                    # Audit the response
                    await websocket.send_json({
                        "type": "thinking",
                        "data": {"message": "Checking for contradictions..."}
                    })
                    
                    try:
                        is_safe, final_response, contradictions = await auditor.audit_response(
                            user_message, draft_response, conversations[connection_id]
                        )
                    except Exception as e:
                        logger.error(f"Error auditing response: {e}")
                        traceback.print_exc()
                        is_safe = True
                        final_response = draft_response
                        contradictions = []
                    
                    # Add bot response to conversation
                    conversations[connection_id].append({
                        "role": "assistant",
                        "content": final_response
                    })
                    
                    # Save to database if authenticated
                    if user_id and connection_id in connection_sessions:
                        try:
                            db = SessionLocal()
                            msg = Message(
                                session_id=connection_sessions[connection_id],
                                role="assistant",
                                content=final_response,
                                was_blocked=not is_safe,
                                contradictions=contradictions if contradictions else None,
                                original_draft=draft_response if not is_safe else None
                            )
                            db.add(msg)
                            
                            # Update session title if first message
                            if len(conversations[connection_id]) <= 2:
                                session = db.query(ChatSession).filter(
                                    ChatSession.id == connection_sessions[connection_id]
                                ).first()
                                if session and session.title == "New Chat":
                                    # Use first few words of user message as title
                                    title = user_message[:50] + ("..." if len(user_message) > 50 else "")
                                    session.title = title
                            
                            db.commit()
                            db.close()
                        except Exception as e:
                            logger.error(f"Error saving assistant message: {e}")
                    
                    # Send response
                    await websocket.send_json({
                        "type": "bot_response",
                        "data": {
                            "message": final_response,
                            "was_blocked": not is_safe,
                            "contradictions": contradictions,
                            "original_draft": draft_response if not is_safe else None
                        }
                    })
                    
                    # Update graph visualization
                    await websocket.send_json({
                        "type": "graph_update",
                        "data": graph_store.get_graph_data()
                    })
                    
                    # Update stats
                    await websocket.send_json({
                        "type": "stats",
                        "data": auditor.get_stats()
                    })
                
                elif message_type == "set_session":
                    # Set/change the current session
                    new_session_id = data.get("session_id")
                    if new_session_id and user_id:
                        try:
                            db = SessionLocal()
                            session = db.query(ChatSession).filter(
                                ChatSession.id == new_session_id,
                                ChatSession.user_id == user_id
                            ).first()
                            if session:
                                connection_sessions[connection_id] = new_session_id
                                # Load messages
                                conversations[connection_id] = []
                                messages = db.query(Message).filter(
                                    Message.session_id == new_session_id
                                ).order_by(Message.created_at).all()
                                for msg in messages:
                                    conversations[connection_id].append({
                                        "role": msg.role,
                                        "content": msg.content
                                    })
                                await websocket.send_json({
                                    "type": "session_loaded",
                                    "data": {"session_id": new_session_id, "message_count": len(messages)}
                                })
                            db.close()
                        except Exception as e:
                            logger.error(f"Error switching session: {e}")
                
                elif message_type == "clear_conversation":
                    conversations[connection_id] = []
                    graph_store.clear()
                    auditor.reset_stats()
                    # Notify frontend to clear chat UI
                    await websocket.send_json({
                        "type": "clear",
                        "data": {"message": "Conversation cleared"}
                    })
                    await websocket.send_json({
                        "type": "graph_update",
                        "data": graph_store.get_graph_data()
                    })
                    await websocket.send_json({
                        "type": "stats",
                        "data": auditor.get_stats()
                    })
            
            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected: {connection_id}")
                break
            except Exception as e:
                logger.error(f"Error processing message: {e}")
                traceback.print_exc()
                try:
                    await websocket.send_json({
                        "type": "error",
                        "data": {"message": f"An error occurred: {str(e)}"}
                    })
                except:
                    pass
                break
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected during connection: {connection_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        traceback.print_exc()
    finally:
        if connection_id:
            if connection_id in conversations:
                del conversations[connection_id]
            if connection_id in connection_sessions:
                del connection_sessions[connection_id]
            logger.info(f"Cleaned up connection: {connection_id}")


@app.get("/api/graph")
async def get_graph():
    """Get current graph state."""
    return graph_store.get_graph_data()


@app.get("/api/stats")
async def get_stats():
    """Get auditor statistics."""
    return auditor.get_stats()


@app.post("/api/clear")
async def clear_graph():
    """Clear the graph and reset statistics."""
    graph_store.clear()
    auditor.reset_stats()
    return {"status": "cleared"}


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "llm_provider": settings.llm_provider}


# Available Groq models (free tier)
GROQ_MODELS = [
    {"id": "llama-3.3-70b-versatile", "name": "Llama 3.3 70B", "description": "Best quality, production ready"},
    {"id": "llama-3.1-8b-instant", "name": "Llama 3.1 8B", "description": "Fast, lightweight"},
    {"id": "meta-llama/llama-4-scout-17b-16e-instruct", "name": "Llama 4 Scout 17B", "description": "Preview, latest generation"},
    {"id": "meta-llama/llama-4-maverick-17b-128e-instruct", "name": "Llama 4 Maverick 17B", "description": "Preview, experimental"},
    {"id": "qwen/qwen3-32b", "name": "Qwen3 32B", "description": "Alibaba's powerful model"},
    {"id": "openai/gpt-oss-120b", "name": "GPT-OSS 120B", "description": "OpenAI open-weight flagship"},
    {"id": "openai/gpt-oss-20b", "name": "GPT-OSS 20B", "description": "Fast OpenAI open-weight"},
]


@app.get("/api/models")
async def get_models():
    """Get available models."""
    current_model = llm_service.groq_model if hasattr(llm_service, 'groq_model') else settings.groq_model
    return {
        "models": GROQ_MODELS,
        "current": current_model
    }


@app.post("/api/models/{model_id:path}")
async def set_model(model_id: str):
    """Set the active model."""
    global llm_service
    # Update the model in the service
    if hasattr(llm_service, 'groq_model'):
        llm_service.groq_model = model_id
        return {"status": "ok", "model": model_id}
    return {"status": "error", "message": "Model change not supported"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)


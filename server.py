import config
import rag
from rag import RAGSystem

import argparse
import os
import logging
import asyncio
import json
import uuid
from pathlib import Path
from typing import Optional
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, validator

# Configure logging
logging.basicConfig(
    level=logging.INFO if not config.DEBUG else logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Local Knowledge Base Management System",
    description="A RAG-based knowledge base management system",
    version="1.0.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global state
class StreamingState:
    """State for tracking streaming responses"""

    def __init__(self):
        self.response_text = ""
        self.error = None
        self.is_complete = False


class AppState:
    """Application state container"""

    knowledge_base_path: Optional[str] = None
    available_models: list = []
    rag_initialized: bool = False
    rag_system: Optional[RAGSystem] = None
    auto_init_path: Optional[str] = None  # Directory path from command-line

    # Streaming support
    sse_queues: dict = {}
    streaming_state: dict = {}
    current_session_id: Optional[str] = None


app_state = AppState()


class DirectoryRequest(BaseModel):
    """Request model for setting knowledge base directory"""

    path: str = Field(..., description="Path to knowledge base directory")

    @validator("path")
    def validate_path(cls, v):
        # Normalize and clean the path
        normalized = os.path.normpath(v.strip())
        normalized = os.path.abspath(normalized)

        # Security: Prevent access to sensitive system directories
        forbidden_paths = ["/etc", "/sys", "/proc", "/root", "/boot"]
        if any(normalized.startswith(fp) for fp in forbidden_paths):
            raise ValueError("Access to system directories is forbidden")

        return normalized


class QueryRequest(BaseModel):
    """Request model for chat queries"""

    query: str = Field(..., min_length=1, max_length=10000, description="User query")
    model: Optional[str] = Field(None, description="LLM model to use")

    @validator("query")
    def sanitize_query(cls, v):
        # Strip and validate query
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Query cannot be empty")
        return cleaned

    @validator("model")
    def validate_model(cls, v):
        if v:
            # Basic validation for model name format
            if not v.replace("-", "").replace(".", "").replace("_", "").isalnum():
                raise ValueError("Invalid model name format")
        return v


class QueryResponse(BaseModel):
    """Response model for chat queries"""

    status: str
    response: Optional[str] = None
    error: Optional[str] = None


def streaming_callback(content: str, start: bool, finish_reason: Optional[str]):
    """
    Callback for streaming LLM responses.

    Args:
        content: The content chunk from the LLM
        start: Whether this is the start of the response
        finish_reason: Reason for finishing (if complete)
    """
    session_id = app_state.current_session_id

    if not session_id:
        logger.warning("No active session for streaming callback")
        return

    # Initialize streaming state if needed
    if session_id not in app_state.streaming_state:
        app_state.streaming_state[session_id] = StreamingState()

    state = app_state.streaming_state[session_id]
    state.response_text += content

    # Send to queue for SSE if queue exists
    if session_id in app_state.sse_queues:
        try:
            app_state.sse_queues[session_id].put_nowait(
                {
                    "content": content,
                    "start": start,
                    "finish_reason": finish_reason,
                    "timestamp": datetime.now().isoformat(),
                }
            )
        except asyncio.QueueFull:
            logger.warning(f"Queue full for session {session_id}")


async def initialize_rag_with_directory(directory_path: str):
    """Initialize RAG system with a directory path."""
    try:
        if not os.path.exists(directory_path):
            raise ValueError(f"Directory does not exist: {directory_path}")
        if not os.path.isdir(directory_path):
            raise ValueError(f"Path is not a directory: {directory_path}")

        logger.info(f"Auto-initializing with directory: {directory_path}")
        app_state.knowledge_base_path = directory_path
        stats = app_state.rag_system.initialize(directory_path)
        app_state.rag_initialized = True
        logger.info(f"RAG system initialized successfully: {stats}")
        return stats
    except Exception as e:
        logger.error(f"Error during auto-initialization: {e}", exc_info=True)
        raise


@app.on_event("startup")
async def startup_event():
    """Initialize LLM connection and RAG system on startup"""
    try:
        logger.info("Starting Local Knowledge Base Management System...")
        logger.info(f"HTTP Port: {config.HTTP_PORT}")
        logger.info(f"Debug Mode: {config.DEBUG}")

        # Initialize RAG system instance (but don't load documents yet)
        logger.info("Creating RAG system instance...")
        app_state.rag_system = RAGSystem(
            streaming_callback, chunk_size=500, chunk_overlap=50
        )
        logger.info("RAG system instance created")

        # Get available models
        app_state.available_models = rag.get_available_models()
        logger.info(f"Available models: {app_state.available_models}")

        # Auto-initialize if directory path was provided via command-line
        if app_state.auto_init_path:
            logger.info(
                f"Auto-initialization requested for: {app_state.auto_init_path}"
            )
            try:
                stats = await initialize_rag_with_directory(app_state.auto_init_path)
                logger.info(
                    f"Auto-initialization complete. Indexed {stats.get('indexed_files', 0)} files"
                )
            except Exception as e:
                logger.error(f"Auto-initialization failed: {e}")
                logger.warning("Server will continue but RAG not initialized")

    except Exception as e:
        logger.error(f"Failed to initialize system: {e}", exc_info=True)
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down...")

    # Clear all streaming queues
    app_state.sse_queues.clear()
    app_state.streaming_state.clear()

    # Reset RAG system
    if app_state.rag_system:
        app_state.rag_system.reset()

    logger.info("Shutdown complete")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "An internal error occurred",
            "detail": str(exc) if config.DEBUG else "Please check server logs",
        },
    )


@app.get("/", response_class=HTMLResponse)
async def welcome_page():
    """Serve the welcome page or redirect to chat if already initialized"""
    # If RAG is already initialized (via command-line), show chat page
    if app_state.rag_initialized and app_state.knowledge_base_path:
        logger.info("RAG already initialized, showing chat page")
        try:
            html_path = Path(__file__).parent / "html/chat.html"
            with open(html_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            logger.error("chat.html not found")
            raise HTTPException(status_code=404, detail="Chat page not found")

    # Otherwise show welcome page
    try:
        html_path = Path(__file__).parent / "html/welcome.html"
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        logger.error("welcome.html not found")
        raise HTTPException(status_code=404, detail="Welcome page not found")


@app.get("/chat", response_class=HTMLResponse)
async def chat_page():
    """Serve the chat page"""
    if not app_state.knowledge_base_path:
        raise HTTPException(
            status_code=400,
            detail="Knowledge base not initialized. Please select a directory first.",
        )

    try:
        html_path = Path(__file__).parent / "html/chat.html"
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        logger.error("chat.html not found")
        raise HTTPException(status_code=404, detail="Chat page not found")


@app.get("/api/models")
async def get_models():
    """Get list of available LLM models"""
    return {
        "status": "success",
        "models": app_state.available_models,
        "default_model": config.GEMINI_MODEL,
    }


@app.get("/api/status")
async def get_status():
    """Get current system status"""
    stats = {}
    if app_state.rag_system:
        stats = app_state.rag_system.get_stats()

    return {
        "status": "success",
        "knowledge_base_path": app_state.knowledge_base_path,
        "rag_initialized": app_state.rag_initialized,
        "available_models": app_state.available_models,
        "rag_stats": stats,
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/api/rag-stats")
async def get_rag_stats():
    """Get detailed RAG system statistics"""
    if not app_state.rag_system:
        raise HTTPException(status_code=400, detail="RAG system not created")

    return {"status": "success", "stats": app_state.rag_system.get_stats()}


@app.post("/api/set-directory")
async def set_directory(request: DirectoryRequest):
    """
    Set the knowledge base directory and initialize RAG system

    Args:
        request: DirectoryRequest containing path to knowledge base

    Returns:
        Status of initialization
    """
    try:
        directory_path = request.path

        # Validate directory exists
        if not os.path.exists(directory_path):
            raise HTTPException(status_code=400, detail="Directory does not exist")

        if not os.path.isdir(directory_path):
            raise HTTPException(status_code=400, detail="Path is not a directory")

        logger.info(f"Setting knowledge base directory: {directory_path}")
        app_state.knowledge_base_path = directory_path

        # Initialize RAG system with the directory
        logger.info("Initializing RAG system with knowledge base...")
        stats = app_state.rag_system.initialize(directory_path)

        app_state.rag_initialized = True
        logger.info(f"RAG system initialized successfully: {stats}")

        return {
            "status": "success",
            "message": "Knowledge base directory set successfully",
            "path": directory_path,
            "file_count": stats.get("indexed_files", 0),
            "total_chunks": stats.get("total_chunks", 0),
            "stats": stats,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting directory: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/query-stream")
async def query_stream(request: QueryRequest):
    """
    Stream chat responses using Server-Sent Events (SSE)

    Args:
        request: QueryRequest containing user query and optional model selection

    Returns:
        StreamingResponse with SSE events
    """
    if not app_state.rag_initialized:
        raise HTTPException(
            status_code=400,
            detail="RAG system not initialized. Please select a knowledge base directory first.",
        )

    # Generate unique session ID for this query
    session_id = str(uuid.uuid4())

    # Create queue for this session
    app_state.sse_queues[session_id] = asyncio.Queue(maxsize=1000)
    app_state.streaming_state[session_id] = StreamingState()

    async def event_generator():
        """Generate SSE events"""
        try:
            # Set current session for callback
            app_state.current_session_id = session_id

            # Start RAG query in background thread
            import threading

            def run_query():
                try:
                    logger.info(f"Processing query in session {session_id}")

                    result = app_state.rag_system.query(
                        llm_model=request.model,
                        query=request.query,
                        session_id=session_id,
                    )

                    # Send completion event
                    app_state.sse_queues[session_id].put_nowait(
                        {
                            "done": True,
                            "status": result["status"],
                            "response": result.get("response", ""),
                            "error": result.get("error"),
                        }
                    )

                except Exception as e:
                    logger.error(
                        f"Query error in session {session_id}: {e}", exc_info=True
                    )
                    app_state.sse_queues[session_id].put_nowait(
                        {"done": True, "status": "error", "error": str(e)}
                    )

            # Start query thread
            thread = threading.Thread(target=run_query, daemon=True)
            thread.start()

            # Stream events to client
            while True:
                try:
                    # Wait for next chunk with timeout
                    chunk = await asyncio.wait_for(
                        app_state.sse_queues[session_id].get(),
                        timeout=300.0,  # 5 minute timeout
                    )

                    # Send chunk as SSE event
                    yield f"data: {json.dumps(chunk)}\n\n"

                    # Break if done
                    if chunk.get("done"):
                        break

                except asyncio.TimeoutError:
                    logger.warning(
                        f"Timeout waiting for response in session {session_id}"
                    )
                    yield f"data: {json.dumps({'done': True, 'error': 'Request timeout'})}\n\n"
                    break

        except Exception as e:
            logger.error(f"Stream error in session {session_id}: {e}", exc_info=True)
            yield f"data: {json.dumps({'done': True, 'error': str(e)})}\n\n"

        finally:
            # Cleanup
            app_state.current_session_id = None
            if session_id in app_state.sse_queues:
                del app_state.sse_queues[session_id]
            if session_id in app_state.streaming_state:
                del app_state.streaming_state[session_id]
            logger.info(f"Cleaned up session {session_id}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable buffering in nginx
        },
    )


@app.post("/api/query", response_model=QueryResponse)
async def query_endpoint(request: QueryRequest):
    """
    Handle chat queries using RAG system (non-streaming fallback)

    Args:
        request: QueryRequest containing user query and optional model selection

    Returns:
        QueryResponse with AI response or error
    """
    if not app_state.rag_initialized:
        raise HTTPException(
            status_code=400,
            detail="RAG system not initialized. Please select a knowledge base directory first.",
        )

    try:
        logger.info(f"Processing query: {request.query[:100]}...")

        # Use session ID for chat history
        session_id = "default"

        # Query RAG system
        result = app_state.rag_system.query(
            llm_model=request.model,
            query=request.query,
            session_id=session_id,
        )

        return QueryResponse(
            status=result["status"],
            response=result.get("response"),
            error=result.get("error"),
        )

    except Exception as e:
        logger.error(f"Error processing query: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/reset")
async def reset_state():
    """
    Reset the knowledge base state

    Returns:
        Status of reset operation
    """
    try:
        logger.info("Resetting knowledge base state...")

        # Clear streaming state
        app_state.sse_queues.clear()
        app_state.streaming_state.clear()
        app_state.current_session_id = None

        # Reset RAG system
        if app_state.rag_system:
            app_state.rag_system.reset()

        app_state.knowledge_base_path = None
        app_state.rag_initialized = False

        logger.info("State reset successfully")
        return {
            "status": "success",
            "message": "Knowledge base state reset successfully",
        }
    except Exception as e:
        logger.error(f"Error resetting state: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Enhanced health check endpoint"""
    health_status = {
        "status": "healthy",
        "service": "Local Knowledge Base Management System",
        "version": "1.0.0",
        "rag_initialized": app_state.rag_initialized,
        "timestamp": datetime.now().isoformat(),
    }

    # Check RAG system health
    if app_state.rag_system:
        try:
            stats = app_state.rag_system.get_stats()
            health_status["rag_health"] = {
                "document_count": stats.get("total_documents", 0),
                "model": stats.get("llm_model"),
                "embedding_model": stats.get("embedding_model"),
            }
        except Exception as e:
            health_status["status"] = "degraded"
            health_status["rag_error"] = str(e)

    return health_status


def parse_arguments():
    """Parse command-line arguments"""
    parser = argparse.ArgumentParser(
        description="Local Knowledge Base Management System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python server.py                    # Start with welcome page
  python server.py -p /path/to/docs   # Auto-initialize with directory
        """,
    )
    parser.add_argument(
        "-p",
        "--path",
        type=str,
        metavar="PATH",
        help="Path to knowledge base directory (bypasses welcome page)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    import uvicorn

    # Parse command-line arguments
    args = parse_arguments()

    # Set auto-init path if provided
    if args.path:
        try:
            normalized_path = os.path.normpath(args.path.strip())
            normalized_path = os.path.abspath(normalized_path)

            # Security check
            forbidden_paths = ["/etc", "/sys", "/proc", "/root", "/boot"]
            if any(normalized_path.startswith(fp) for fp in forbidden_paths):
                logger.error(
                    f"Access to system directories is forbidden: {normalized_path}"
                )
                exit(1)

            # Existence check
            if not os.path.exists(normalized_path):
                logger.error(f"Directory does not exist: {normalized_path}")
                exit(1)

            if not os.path.isdir(normalized_path):
                logger.error(f"Path is not a directory: {normalized_path}")
                exit(1)

            app_state.auto_init_path = normalized_path
            logger.info(f"Auto-initialization enabled for: {normalized_path}")

        except Exception as e:
            logger.error(f"Invalid directory path: {e}")
            exit(1)

    logger.info(f"Starting server on port {config.HTTP_PORT}")
    logger.info(f"Access the application at: http://localhost:{config.HTTP_PORT}")
    logger.info(f"API documentation at: http://localhost:{config.HTTP_PORT}/docs")

    if app_state.auto_init_path:
        logger.info(
            f"Auto-initialization mode: Will analyze {app_state.auto_init_path} on startup"
        )

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=config.HTTP_PORT,
        log_level="debug" if config.DEBUG else "info",
    )

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio
from dotenv import load_dotenv

# Load environment variables with override=True to ensure .env takes precedence
load_dotenv(override=True)

from app.config import settings
from app.api.routes import auth, projects, chapters, characters, agent, quests, world_states, outlines
from app.websocket.manager import connection_manager
from app.websocket import events  # Import to register event handlers

# Create FastAPI app
app = FastAPI(
    title="LitRealm API",
    version="1.0.0",
    description="AI-assisted litRPG co-authoring platform",
)

# Create Socket.IO ASGI app
socket_app = socketio.ASGIApp(
    connection_manager.sio,
    other_asgi_app=app,
    socketio_path="/socket.io"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(chapters.router, prefix="/api")
app.include_router(characters.router, prefix="/api")
app.include_router(quests.router, prefix="/api")
app.include_router(world_states.router, prefix="/api")
app.include_router(outlines.router, prefix="/api")
app.include_router(agent.router, prefix="/api")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "litrealm-api",
        "version": "1.0.0"
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "LitRealm API",
        "version": "1.0.0",
        "docs": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:socket_app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )

"""
WebSocket connection management with Redis Pub/Sub for broadcasting.
"""

import json
import asyncio
import logging
from typing import List, Dict, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect

from app.core.redis import get_redis


logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self._pubsub_task: Optional[asyncio.Task] = None

    async def connect(self, websocket: WebSocket):
        """Accept a new WebSocket connection."""
        try:
            await websocket.accept()
            self.active_connections.append(websocket)
            logger.info(f"New WebSocket connection. Total: {len(self.active_connections)}")
        except Exception as e:
            logger.error(f"Failed to accept WebSocket connection: {e}")
            # Do not append to active_connections if accept fails
            raise

    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"WebSocket disconnected. Remaining: {len(self.active_connections)}")

    async def broadcast(self, message: Dict[str, Any]):
        """Send a message to all active connections."""
        if not self.active_connections:
            return

        message_str = json.dumps(message)
        disconnected = []
        
        for connection in self.active_connections:
            try:
                await connection.send_text(message_str)
            except Exception as e:
                logger.error(f"Error broadcasting to WebSocket: {e}")
                disconnected.append(connection)
        
        # Cleanup failed connections
        for conn in disconnected:
            self.disconnect(conn)

    async def start_pubsub_listener(self):
        """Start a background task to listen to Redis Pub/Sub."""
        if self._pubsub_task and not self._pubsub_task.done():
            return

        self._pubsub_task = asyncio.create_task(self._listen_to_redis())
        logger.info("Started Redis Pub/Sub listener for WebSockets")

    async def stop_pubsub_listener(self):
        """Stop the background Redis Pub/Sub listener."""
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
            logger.info("Stopped Redis Pub/Sub listener for WebSockets")

    async def _listen_to_redis(self):
        """Listen to Redis channel and broadcast received messages."""
        try:
            redis_client = await get_redis()
            pubsub = redis_client.pubsub()
            await pubsub.subscribe("tournament_updates")

            async for message in pubsub.listen():
                if message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        await self.broadcast(data)
                    except Exception as e:
                        logger.error(f"Error processing Redis Pub/Sub message: {e}")
        except Exception as e:
            logger.error(f"Redis Pub/Sub listener error: {e}")
            # Wait before retrying
            await asyncio.sleep(5)
            # Recursively restart if not cancelled
            if not asyncio.current_task().was_cancelled():
                await self._listen_to_redis()


# Global connection manager instance
ws_manager = ConnectionManager()

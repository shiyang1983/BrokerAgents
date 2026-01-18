"""WebSocket routes for real-time updates."""

import asyncio
import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from broker_agents.core.event_bus import Event, EventType, get_event_bus

router = APIRouter(tags=["websocket"])


class ConnectionManager:
    """Manage WebSocket connections."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []
        self._event_handler_registered = False

    async def connect(self, websocket: WebSocket):
        """Accept and store a new WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)

        # Register event handler if not already done
        if not self._event_handler_registered:
            event_bus = get_event_bus()
            event_bus.subscribe_all(self._broadcast_event)
            self._event_handler_registered = True

    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        disconnected = []

        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)

        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn)

    async def _broadcast_event(self, event: Event):
        """Broadcast an event to all WebSocket clients."""
        # Only broadcast certain event types
        broadcast_types = {
            EventType.PREDICTION_READY,
            EventType.ALERT_GENERATED,
            EventType.TOP_MOVERS_DETECTED,
            EventType.TECHNICAL_SIGNAL,
            EventType.SENTIMENT_SCORE,
            EventType.NEW_IPO_DETECTED,
            EventType.TREND_CHANGE,
        }

        if event.event_type not in broadcast_types:
            return

        message = {
            "type": "event",
            "event_type": event.event_type.value,
            "source": event.source_agent,
            "data": event.payload,
            "timestamp": event.timestamp.isoformat(),
        }

        await self.broadcast(message)


# Global connection manager
manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await manager.connect(websocket)

    # Send initial connection message
    await websocket.send_json({
        "type": "connected",
        "message": "Connected to Broker Agents WebSocket",
        "timestamp": datetime.now().isoformat(),
    })

    try:
        while True:
            # Receive messages from client
            data = await websocket.receive_text()

            try:
                message = json.loads(data)
                await handle_client_message(websocket, message)
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid JSON",
                })

    except WebSocketDisconnect:
        manager.disconnect(websocket)


async def handle_client_message(websocket: WebSocket, message: dict):
    """Handle incoming WebSocket messages from clients."""
    msg_type = message.get("type")

    if msg_type == "ping":
        await websocket.send_json({
            "type": "pong",
            "timestamp": datetime.now().isoformat(),
        })

    elif msg_type == "subscribe":
        # Client wants to subscribe to specific symbols
        symbols = message.get("symbols", [])
        await websocket.send_json({
            "type": "subscribed",
            "symbols": symbols,
            "timestamp": datetime.now().isoformat(),
        })

    elif msg_type == "get_status":
        # Return current system status
        event_bus = get_event_bus()
        await websocket.send_json({
            "type": "status",
            "event_bus_running": event_bus.is_running,
            "queue_size": event_bus.queue_size,
            "connections": len(manager.active_connections),
            "timestamp": datetime.now().isoformat(),
        })

    elif msg_type == "get_history":
        # Return recent events
        limit = message.get("limit", 20)
        event_bus = get_event_bus()
        events = event_bus.get_history(limit=limit)

        await websocket.send_json({
            "type": "history",
            "events": [e.to_dict() for e in events],
            "timestamp": datetime.now().isoformat(),
        })

    else:
        await websocket.send_json({
            "type": "error",
            "message": f"Unknown message type: {msg_type}",
        })

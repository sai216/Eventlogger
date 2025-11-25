# main.py
from datetime import datetime
import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

import pika
from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
    status,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pymongo import MongoClient

from auth import authenticate_user
from config import config
from metrics import (
    api_request_duration,
    events_created_total,
    events_failed_total,
    events_queued_total,
    get_metrics,
    rabbitmq_consumers,
    rabbitmq_queue_size,
)
from models import Event, EventResponse

# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("event-logger-api")

# -----------------------------------------------------------------------------
# FastAPI app
# -----------------------------------------------------------------------------
app = FastAPI(
    title="Event Logger Service",
    description="API for logging application events via RabbitMQ with authentication and monitoring.",
    version="2.0.0",
)

# -----------------------------------------------------------------------------
# RabbitMQ setup
# -----------------------------------------------------------------------------
rabbitmq_connection: Optional[pika.BlockingConnection] = None
rabbitmq_channel: Optional[pika.adapters.blocking_connection.BlockingChannel] = None


def connect_rabbitmq() -> pika.adapters.blocking_connection.BlockingChannel:
    """
    Create or recreate a RabbitMQ connection + channel and declare queue.
    """
    global rabbitmq_connection, rabbitmq_channel

    logger.info(
        "Connecting to RabbitMQ at %s:%s",
        config.RABBITMQ_HOST,
        config.RABBITMQ_PORT,
    )

    credentials = pika.PlainCredentials(
        config.RABBITMQ_USER,
        config.RABBITMQ_PASSWORD,
    )
    parameters = pika.ConnectionParameters(
        host=config.RABBITMQ_HOST,
        port=config.RABBITMQ_PORT,
        credentials=credentials,
        heartbeat=600,
        blocked_connection_timeout=300,
    )

    rabbitmq_connection = pika.BlockingConnection(parameters)
    rabbitmq_channel = rabbitmq_connection.channel()
    rabbitmq_channel.queue_declare(
        queue=config.RABBITMQ_QUEUE,
        durable=True,
    )

    logger.info(
        "RabbitMQ connection established and queue '%s' declared",
        config.RABBITMQ_QUEUE,
    )
    return rabbitmq_channel


def get_rabbitmq_channel(with_retry: bool = True, retries: int = 3, delay: float = 1.0):
    """
    Ensure a live RabbitMQ channel, reconnecting if needed.
    """
    global rabbitmq_channel

    attempt = 0
    while True:
        try:
            if rabbitmq_channel is None or rabbitmq_channel.is_closed:
                rabbitmq_channel = connect_rabbitmq()
            return rabbitmq_channel
        except Exception as exc:
            attempt += 1
            logger.error(
                "RabbitMQ connection attempt %d failed: %s",
                attempt,
                str(exc),
            )
            if not with_retry or attempt >= retries:
                raise
            time.sleep(delay)


def publish_event_to_queue(event_data: Dict[str, Any]):
    """
    Publish event to RabbitMQ. Raises HTTPException if it fails.
    """
    try:
        channel = get_rabbitmq_channel()
        channel.basic_publish(
            exchange="",
            routing_key=config.RABBITMQ_QUEUE,
            body=json.dumps(event_data),
            properties=pika.BasicProperties(
                delivery_mode=2,  # persistent messages
                content_type="application/json",
            ),
        )
    except Exception as exc:
        logger.error("Failed to publish event to queue: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to queue event: {str(exc)}",
        )


# -----------------------------------------------------------------------------
# MongoDB setup (for GET /events)
# -----------------------------------------------------------------------------
try:
    mongo_client = MongoClient(
        host=config.MONGODB_HOST,
        port=config.MONGODB_PORT,
        username=None,  # add if you use auth
        password=None,
    )
    mongo_db = mongo_client[config.MONGODB_DB]
    events_collection = mongo_db[config.MONGODB_COLLECTION]

    logger.info(
        "Connected to MongoDB host=%s DB='%s' collection='%s'",
        config.MONGODB_HOST,
        config.MONGODB_DB,
        config.MONGODB_COLLECTION,
    )
except Exception as exc:
    logger.error("Failed to initialize MongoDB client: %s", str(exc))
    mongo_client = None
    events_collection = None


class StoredEvent(BaseModel):
    """
    Representation of an event as read from MongoDB.
    """
    eventId: str
    source: str
    type: str
    payload: Dict[str, Any]
    timestamp: datetime
    receivedAt: datetime
    createdBy: Optional[str] = None


# -----------------------------------------------------------------------------
# Startup / Shutdown
# -----------------------------------------------------------------------------
@app.on_event("startup")
async def on_startup():
    """
    Initialize RabbitMQ connection at startup.
    """
    try:
        get_rabbitmq_channel(with_retry=False)
        logger.info("API service started successfully")
    except Exception as exc:
        logger.error(
            "Failed to establish RabbitMQ connection on startup: %s",
            str(exc),
        )


@app.on_event("shutdown")
async def on_shutdown():
    """
    Cleanly close RabbitMQ and MongoDB connections.
    """
    global rabbitmq_connection

    try:
        if rabbitmq_connection and not rabbitmq_connection.is_closed:
            rabbitmq_connection.close()
            logger.info("RabbitMQ connection closed")
    except Exception as exc:
        logger.warning("Error closing RabbitMQ connection: %s", str(exc))

    try:
        if mongo_client:
            mongo_client.close()
            logger.info("MongoDB client closed")
    except Exception as exc:
        logger.warning("Error closing MongoDB client: %s", str(exc))


# -----------------------------------------------------------------------------
# Health endpoints
# -----------------------------------------------------------------------------
@app.get("/", tags=["Health"])
async def root():
    """
    Root endpoint for quick sanity checks.
    """
    return {
        "service": "Event Logger API",
        "status": "running",
        "version": "2.0.0",
        "features": [
            "Authentication",
            "Prometheus Metrics",
            "Queue Monitoring",
            "MongoDB Event Storage",
        ],
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint (no auth).
    Verifies RabbitMQ connectivity.
    """
    try:
        channel = get_rabbitmq_channel(with_retry=False)
        if channel is None or channel.is_closed:
            raise RuntimeError("RabbitMQ channel is not available")

        return {
            "status": "healthy",
            "rabbitmq": "connected",
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as exc:
        logger.error("Health check failed: %s", str(exc))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unhealthy",
                "error": str(exc),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )


# -----------------------------------------------------------------------------
# Events
# -----------------------------------------------------------------------------
@app.post("/events", response_model=EventResponse, tags=["Events"])
async def create_event(event: Event, username: str = Depends(authenticate_user)):
    """
    Accept an event and push it to the RabbitMQ queue.

    Requires HTTP Basic Authentication.
    """
    start_time = time.time()

    try:
        # Metrics: increment created count
        events_created_total.labels(source=event.source, type=event.type).inc()

        # Generate unique event ID
        event_id = str(uuid.uuid4())

        # Build payload to send to RabbitMQ
        if isinstance(event.timestamp, datetime):
            ts_str = event.timestamp.isoformat()
        else:
            ts_str = str(event.timestamp)

        event_data: Dict[str, Any] = {
            "eventId": event_id,
            "source": event.source,
            "type": event.type,
            "payload": event.payload,
            "timestamp": ts_str,
            "receivedAt": datetime.utcnow().isoformat(),
            "createdBy": username,
        }

        # Publish to RabbitMQ
        publish_event_to_queue(event_data)
        events_queued_total.inc()
        logger.info("Event queued successfully by %s: %s", username, event_id)

        # Observe request duration
        api_request_duration.labels(endpoint="/events", method="POST").observe(
            time.time() - start_time
        )

        return EventResponse(status="queued", eventId=event_id)

    except HTTPException:
        events_failed_total.inc()
        raise
    except Exception as exc:
        events_failed_total.inc()
        logger.error("Failed to queue event: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to queue event: {str(exc)}",
        )


@app.get("/events", response_model=List[StoredEvent], tags=["Events"])
async def list_events(
    username: str = Depends(authenticate_user),
    source: Optional[str] = Query(None, description="Filter by event source"),
    type: Optional[str] = Query(None, description="Filter by event type"),
    limit: int = Query(100, ge=1, le=1000, description="Max events to return"),
):
    """
    List stored events from MongoDB (BONUS endpoint).

    Requires HTTP Basic Authentication.
    """
    if events_collection is None:
        logger.error("MongoDB collection is not initialized")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="MongoDB is not configured for this service",
        )

    try:
        query: Dict[str, Any] = {}
        if source:
            query["source"] = source
        if type:
            query["type"] = type

        cursor = (
            events_collection.find(query)
            .sort("timestamp", -1)  # newest first
            .limit(limit)
        )

        results: List[StoredEvent] = []
        for doc in cursor:
            results.append(
                StoredEvent(
                    eventId=doc["eventId"],
                    source=doc["source"],
                    type=doc["type"],
                    payload=doc["payload"],
                    timestamp=doc["timestamp"],
                    receivedAt=doc["receivedAt"],
                    createdBy=doc.get("createdBy"),
                )
            )

        logger.info(
            "User %s fetched %d events (source=%s, type=%s)",
            username,
            len(results),
            source,
            type,
        )
        return results

    except Exception as exc:
        logger.error("Failed to list events: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list events: {str(exc)}",
        )


# -----------------------------------------------------------------------------
# Monitoring
# -----------------------------------------------------------------------------
@app.get("/stats", tags=["Monitoring"])
async def get_stats(username: str = Depends(authenticate_user)):
    """
    Get RabbitMQ queue statistics (messages, consumers).
    """
    try:
        channel = get_rabbitmq_channel()
        queue_info = channel.queue_declare(
            queue=config.RABBITMQ_QUEUE,
            passive=True,
        )

        rabbitmq_queue_size.set(queue_info.method.message_count)
        rabbitmq_consumers.set(queue_info.method.consumer_count)

        return {
            "queue": config.RABBITMQ_QUEUE,
            "messages_ready": queue_info.method.message_count,
            "consumers": queue_info.method.consumer_count,
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as exc:
        logger.error("Failed to get stats: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get stats: {str(exc)}",
        )


@app.get("/metrics", tags=["Monitoring"])
async def metrics():
    """
    Prometheus metrics endpoint (no auth).
    """
    return get_metrics()


# -----------------------------------------------------------------------------
# Dev entry point
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=config.API_HOST,
        port=config.API_PORT,
    )

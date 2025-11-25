from pydantic import BaseModel, Field
from typing import Dict, Any
from datetime import datetime
import uuid


class EventPayload(BaseModel):
    """Model for event payload - flexible structure"""
    pass


class Event(BaseModel):
    """Model for incoming event"""
    source: str = Field(..., description="Source service name")
    type: str = Field(..., description="Event type")
    payload: Dict[Any, Any] = Field(..., description="Event payload data")
    timestamp: str = Field(..., description="ISO8601 timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "source": "auth-service",
                "type": "user_login",
                "payload": {
                    "userId": "abc-123",
                    "ip": "192.168.0.10"
                },
                "timestamp": "2025-08-22T14:00:00Z"
            }
        }


class EventResponse(BaseModel):
    """Model for API response"""
    status: str
    eventId: str

    class Config:
        json_schema_extra = {
            "example": {
                "status": "queued",
                "eventId": "550e8400-e29b-41d4-a716-446655440000"
            }
        }
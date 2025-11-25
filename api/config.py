# config.py
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Configuration for API service"""

    # RabbitMQ Configuration
    RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
    RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", 5672))
    RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
    RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")
    RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "events_queue")

    # API Configuration
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", 8000))

    # MongoDB Configuration  🔽 NEW
    # IMPORTANT: MONGODB_HOST must match your mongo service name in docker-compose (e.g., "mongo" or "mongodb")
    MONGODB_HOST = os.getenv("MONGODB_HOST", "mongo")
    MONGODB_PORT = int(os.getenv("MONGODB_PORT", 27017))
    MONGODB_DB = os.getenv("MONGODB_DB", "event_logger")
    MONGODB_COLLECTION = os.getenv("MONGODB_COLLECTION", "events")


config = Config()

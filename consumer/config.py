import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Configuration for Consumer service"""
    
    # RabbitMQ Configuration
    RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
    RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", 5672))
    RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
    RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")
    RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "events_queue")
    
    # MongoDB Configuration
    MONGODB_HOST = os.getenv("MONGODB_HOST", "mongodb")
    MONGODB_PORT = int(os.getenv("MONGODB_PORT", 27017))
    MONGODB_USER = os.getenv("MONGODB_USER", "")
    MONGODB_PASSWORD = os.getenv("MONGODB_PASSWORD", "")
    MONGODB_DB = os.getenv("MONGODB_DB", "event_logger")
    MONGODB_COLLECTION = os.getenv("MONGODB_COLLECTION", "events")
    
    @property
    def mongodb_uri(self):
        """Build MongoDB URI"""
        if self.MONGODB_USER and self.MONGODB_PASSWORD:
            return f"mongodb://{self.MONGODB_USER}:{self.MONGODB_PASSWORD}@{self.MONGODB_HOST}:{self.MONGODB_PORT}"
        return f"mongodb://{self.MONGODB_HOST}:{self.MONGODB_PORT}"


config = Config()
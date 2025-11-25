import pika
import json
import logging
import time
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, OperationFailure
from config import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EventConsumer:
    """Consumer service for processing events from RabbitMQ"""
    
    def __init__(self):
        self.rabbitmq_connection = None
        self.rabbitmq_channel = None
        self.mongodb_client = None
        self.mongodb_db = None
        self.mongodb_collection = None
        
    def connect_rabbitmq(self, retries=5, delay=5):
        """Connect to RabbitMQ with retry logic"""
        for attempt in range(retries):
            try:
                credentials = pika.PlainCredentials(
                    config.RABBITMQ_USER,
                    config.RABBITMQ_PASSWORD
                )
                parameters = pika.ConnectionParameters(
                    host=config.RABBITMQ_HOST,
                    port=config.RABBITMQ_PORT,
                    credentials=credentials,
                    heartbeat=600,
                    blocked_connection_timeout=300
                )
                
                self.rabbitmq_connection = pika.BlockingConnection(parameters)
                self.rabbitmq_channel = self.rabbitmq_connection.channel()
                
                # Declare queue (idempotent)
                self.rabbitmq_channel.queue_declare(
                    queue=config.RABBITMQ_QUEUE,
                    durable=True
                )
                
                # Set QoS - process one message at a time
                self.rabbitmq_channel.basic_qos(prefetch_count=1)
                
                logger.info("Successfully connected to RabbitMQ")
                return True
                
            except Exception as e:
                logger.error(f"RabbitMQ connection attempt {attempt + 1} failed: {str(e)}")
                if attempt < retries - 1:
                    logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)
                else:
                    logger.error("Failed to connect to RabbitMQ after all retries")
                    raise
    
    def connect_mongodb(self, retries=5, delay=5):
        """Connect to MongoDB with retry logic"""
        for attempt in range(retries):
            try:
                self.mongodb_client = MongoClient(
                    config.mongodb_uri,
                    serverSelectionTimeoutMS=5000
                )
                
                # Test connection
                self.mongodb_client.admin.command('ping')
                
                self.mongodb_db = self.mongodb_client[config.MONGODB_DB]
                self.mongodb_collection = self.mongodb_db[config.MONGODB_COLLECTION]
                
                # Create indexes for better query performance
                self.mongodb_collection.create_index("eventId", unique=True)
                self.mongodb_collection.create_index("source")
                self.mongodb_collection.create_index("type")
                self.mongodb_collection.create_index("timestamp")
                
                logger.info("Successfully connected to MongoDB")
                return True
                
            except (ConnectionFailure, OperationFailure) as e:
                logger.error(f"MongoDB connection attempt {attempt + 1} failed: {str(e)}")
                if attempt < retries - 1:
                    logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)
                else:
                    logger.error("Failed to connect to MongoDB after all retries")
                    raise
    
    def validate_event(self, event_data):
        """Validate event structure"""
        required_fields = ['eventId', 'source', 'type', 'payload', 'timestamp']
        
        for field in required_fields:
            if field not in event_data:
                raise ValueError(f"Missing required field: {field}")
        
        if not isinstance(event_data['payload'], dict):
            raise ValueError("Payload must be a dictionary")
        
        return True
    
    def process_event(self, ch, method, properties, body):
        """Process individual event from queue"""
        try:
            # Parse event data
            event_data = json.loads(body)
            logger.info(f"Processing event: {event_data.get('eventId', 'unknown')}")
            
            # Validate event structure
            self.validate_event(event_data)
            
            # Store in MongoDB
            result = self.mongodb_collection.insert_one(event_data)
            
            logger.info(f"Event stored successfully: {event_data['eventId']}")
            
            # Acknowledge message
            ch.basic_ack(delivery_tag=method.delivery_tag)
            
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in message: {str(e)}")
            # Reject and don't requeue malformed messages
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            
        except ValueError as e:
            logger.error(f"Validation error: {str(e)}")
            # Reject and don't requeue invalid messages
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            
        except Exception as e:
            logger.error(f"Error processing event: {str(e)}")
            # Reject and requeue for retry (could be temporary DB issue)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
    
    def start_consuming(self):
        """Start consuming messages from queue"""
        try:
            logger.info(f"Starting to consume from queue: {config.RABBITMQ_QUEUE}")
            
            self.rabbitmq_channel.basic_consume(
                queue=config.RABBITMQ_QUEUE,
                on_message_callback=self.process_event
            )
            
            logger.info("Consumer is running. Press CTRL+C to exit.")
            self.rabbitmq_channel.start_consuming()
            
        except KeyboardInterrupt:
            logger.info("Consumer stopped by user")
            self.stop()
            
        except Exception as e:
            logger.error(f"Error in consumer: {str(e)}")
            self.stop()
            raise
    
    def stop(self):
        """Gracefully stop the consumer"""
        logger.info("Stopping consumer...")
        
        if self.rabbitmq_channel and self.rabbitmq_channel.is_open:
            self.rabbitmq_channel.stop_consuming()
        
        if self.rabbitmq_connection and self.rabbitmq_connection.is_open:
            self.rabbitmq_connection.close()
        
        if self.mongodb_client:
            self.mongodb_client.close()
        
        logger.info("Consumer stopped")


def main():
    """Main entry point"""
    consumer = EventConsumer()
    
    try:
        # Connect to services
        consumer.connect_rabbitmq()
        consumer.connect_mongodb()
        
        # Start consuming
        consumer.start_consuming()
        
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}")
        consumer.stop()
        exit(1)


if __name__ == "__main__":
    main()
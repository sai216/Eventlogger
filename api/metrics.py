from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response

# Metrics
events_created_total = Counter(
    'events_created_total',
    'Total number of events created',
    ['source', 'type']
)

events_queued_total = Counter(
    'events_queued_total',
    'Total number of events successfully queued'
)

events_failed_total = Counter(
    'events_failed_total',
    'Total number of failed event submissions'
)

api_request_duration = Histogram(
    'api_request_duration_seconds',
    'API request duration in seconds',
    ['endpoint', 'method']
)

rabbitmq_queue_size = Gauge(
    'rabbitmq_queue_size',
    'Number of messages in RabbitMQ queue'
)

rabbitmq_consumers = Gauge(
    'rabbitmq_consumers',
    'Number of active consumers'
)

def get_metrics():
    """Return Prometheus metrics"""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
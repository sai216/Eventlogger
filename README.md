# Event Logger Service

A event logging system with message queuing, authentication, and real-time monitoring capabilities.

---

## 📋 Table of Contents

- [Overview](#overview)
- [How to Run Locally](#how-to-run-locally)
- [API Usage Examples](#api-usage-examples)
- [Technologies Used](#technologies-used)
- [Design Decisions](#design-decisions)
- [Monitoring & Observability](#monitoring--observability)
- [Troubleshooting](#troubleshooting)

---

## 🎯 Overview

This is a distributed event logging system designed to handle high-volume event ingestion from multiple services. Events are accepted via REST API, queued asynchronously in RabbitMQ, processed by consumer services, and stored in MongoDB for analysis.

### System Architecture

```
┌─────────────┐      ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
│   Client    │─────▶│  FastAPI     │─────▶│  RabbitMQ    │─────▶│   Consumer   │
│  Services   │      │  REST API    │      │  Message     │      │   Service    │
│             │ HTTP │ (Port 8000)  │ AMQP │   Queue      │ AMQP │              │
└─────────────┘      └──────────────┘      └──────────────┘      └──────────────┘
                            │                                              │
                            │ /metrics                                     │ Store
                            ▼                                              ▼
                     ┌──────────────┐                              ┌──────────────┐
                     │  Prometheus  │                              │   MongoDB    │
                     │   Metrics    │                              │   Database   │
                     │ (Port 9090)  │                              │ (Port 27017) │
                     └──────────────┘                              └──────────────┘
                            │
                            │ Scrape
                            ▼
                     ┌──────────────┐
                     │   Grafana    │
                     │  Dashboard   │
                     │ (Port 3000)  │
                     └──────────────┘
```

### Key Features

 **RESTful API** - FastAPI with automatic OpenAPI documentation  
 **Asynchronous Processing** - Decoupled event processing via RabbitMQ  
 **Persistent Storage** - MongoDB for flexible event data storage  
 **Authentication** - HTTP Basic Auth with bcrypt password hashing  
 **Monitoring** - Prometheus metrics + Grafana dashboards  
 **Health Checks** - Container-level health monitoring  
 **Dockerized** - Complete Docker Compose setup for easy deployment  

---

## 🚀 How to Run Locally

### Prerequisites

Before you begin, ensure you have:
- **Docker Desktop** (Windows/Mac) or **Docker Engine** (Linux) - Version 20.10+
- **Docker Compose** - Version 2.0+
- **Git** (optional, for cloning)
- **curl** or **Postman** (for testing)

### Step-by-Step Setup

#### 1. Clone or Download the Project

```bash
git clone <repository-url>
cd event-logger-service
```

#### 2. Verify Directory Structure

Ensure your project structure looks like this:

```
event-logger-service/
├── api/
│   ├── main.py
│   ├── models.py
│   ├── config.py
│   ├── auth.py
│   ├── metrics.py
│   ├── requirements.txt
│   └── Dockerfile
├── consumer/
│   ├── consumer.py
│   ├── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── prometheus/
│   └── prometheus.yml
├── grafana/
│   └── provisioning/
│       ├── datasources/
│       │   └── datasource.yml
│       └── dashboards/
│           ├── dashboard.yml
│           └── event-logger-dashboard.json
└── docker-compose.yml
```

#### 3. Build and Start All Services

```bash
# Build and start all containers in detached mode
docker-compose up -d --build
```

This command will:
- Build Docker images for API and Consumer services
- Pull official images (RabbitMQ, MongoDB, Prometheus, Grafana)
- Start all 6 services
- Create necessary networks and volumes

#### 4. Verify All Services Are Running

```bash
docker-compose ps
```

#### 5. Wait for Services to Initialize

Give services about 10-15 seconds to fully initialize, especially:
- RabbitMQ (needs to enable plugins)
- MongoDB (needs to initialize database)

#### 6. Access Service UIs

Once running, you can access:

| Service | URL | Credentials |
|---------|-----|-------------|
| **API Documentation** | http://localhost:8000/docs | - |
| **API Root** | http://localhost:8000 | - |
| **Grafana Dashboard** | http://localhost:3000 | `admin` / `admin` |
| **Prometheus** | http://localhost:9090 | - |
| **RabbitMQ Management** | http://localhost:15672 | `guest` / `guest` |

#### 7. Verify API is Working

```bash
curl http://localhost:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "rabbitmq": "connected",
  "timestamp": "2025-11-25T17:30:00.000000"
}
```

---

## 📡 API Usage Examples

### Authentication

All event creation endpoints require HTTP Basic Authentication.

**Default Credentials:**
- Username: `admin`
- Password: `admin123`

**Alternative User:**
- Username: `user`
- Password: `user123`

---

### 1. Health Check (No Authentication Required)

Check if the API service is running and connected to RabbitMQ.

#### Using curl:
```bash
curl http://localhost:8000/health
```

---

### 2. Create Event (Authentication Required)

Submit a new event to be queued and processed.

#### Using curl:
```bash
curl -X POST http://localhost:8000/events \
  -u admin:admin123 \
  -H "Content-Type: application/json" \
  -d '{
    "source": "auth-service",
    "type": "user_login",
    "payload": {
      "userId": "12345",
      "username": "john_doe",
      "ipAddress": "192.168.1.100"
    },
    "timestamp": "2025-11-25T10:30:00Z"
  }'
```

#### Success Response (200):
```json
{
  "status": "queued",
  "eventId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

#### Error Response - Missing Authentication (401):
```json
{
  "detail": "Not authenticated"
}
```

#### Error Response - Invalid Credentials (401):
```json
{
  "detail": "Incorrect username or password"
}
```

---
#### Using curl:
```bash
curl -u admin:admin123 http://localhost:8000/stats
```

#### Using curl:
```bash
curl http://localhost:8000/metrics
```


## 🛠️ Technologies Used

### Core Technologies

| Technology | Version | Purpose | Why Chosen |
|-----------|---------|---------|------------|
| **Python** | 3.11+ | Programming Language | Modern, async-capable, extensive libraries |
| **FastAPI** | 0.109.0 | Web Framework | High performance, automatic API docs, async support |
| **Pydantic** | 2.5.3 | Data Validation | Type safety, automatic validation, excellent FastAPI integration |
| **RabbitMQ** | 3.12 | Message Broker | Reliable message queuing, battle-tested, excellent Python support |
| **MongoDB** | 7.0 | NoSQL Database | Flexible schema for varied event data, horizontal scalability |
| **Docker** | Latest | Containerization | Consistent environments, easy deployment |
| **Docker Compose** | v2 | Orchestration | Simple multi-container setup, development convenience |

### Authentication & Security

| Technology | Version | Purpose |
|-----------|---------|---------|
| **Passlib** | 1.7.4 | Password Hashing | Industry-standard bcrypt implementation |
| **python-jose** | 3.3.0 | JWT Handling | Token-based authentication support |
| **HTTP Basic Auth** | - | API Authentication | Simple, widely supported, adequate for internal services |

### Monitoring & Observability

| Technology | Version | Purpose |
|-----------|---------|---------|
| **Prometheus** | Latest | Metrics Collection | Industry-standard metrics, time-series database |
| **Grafana** | Latest | Visualization | Beautiful dashboards, powerful queries |
| **prometheus-client** | 0.19.0 | Python Metrics | Export custom application metrics |

### Additional Libraries

| Library | Purpose |
|---------|---------|
| **Uvicorn** | ASGI server for FastAPI |
| **Pika** | Python AMQP client for RabbitMQ |
| **PyMongo** | MongoDB driver for Python |
| **python-dotenv** | Environment variable management |

---

## 🏗️ Design Decisions

### 1. Microservices Architecture

**Decision:** Separate API and Consumer services.

**Rationale:**
- **Separation of Concerns**: API handles HTTP requests, Consumer handles background processing
- **Independent Scaling**: Scale API and Consumer independently based on load
- **Fault Isolation**: If Consumer fails, API can still accept events
- **Technology Flexibility**: Could rewrite Consumer in a different language without affecting API

**Trade-offs:**
- More complex deployment (multiple services)
- Network overhead between services
- Requires message queue infrastructure

---

### 2. Message Queue (RabbitMQ)

**Decision:** Use RabbitMQ as the message broker between API and Consumer.

**Rationale:**
- **Asynchronous Processing**: API responds immediately, processing happens in background
- **Reliability**: Messages persist even if Consumer is down
- **Load Leveling**: Smooths out traffic spikes
- **Decoupling**: API and Consumer don't need direct knowledge of each other
- **Scalability**: Can add multiple consumers to process events in parallel

---

### 3. MongoDB for Storage

**Decision:** Use MongoDB as the event data store.

**Rationale:**
- **Flexible Schema**: Events from different sources have different payload structures
- **JSON Native**: Events are JSON, MongoDB stores JSON (BSON) natively
- **Scalability**: Built-in sharding support for horizontal scaling
- **Query Flexibility**: Rich query language for event analysis
- **Time-Series**: Good performance for time-series data

---

### 4. FastAPI Framework

**Decision:** Use FastAPI instead of Flask or Django.

**Rationale:**
- **Performance**: ASGI-based, async support, faster than Flask
- **Automatic Documentation**: OpenAPI/Swagger docs generated automatically
- **Type Safety**: Built-in Pydantic validation prevents invalid data
- **Modern Python**: Uses Python 3.6+ features (type hints, async/await)
- **Developer Experience**: Less boilerplate, intuitive API design

---

### 5. HTTP Basic Auth

**Decision:** Use HTTP Basic Authentication instead of OAuth/JWT tokens.

**Rationale:**
- **Simplicity**: Easy to implement and test
- **Adequate for Internal Services**: Suitable for service-to-service communication
- **Widely Supported**: Every HTTP client supports Basic Auth
- **Stateless**: No session management needed

---

### 6. Prometheus + Grafana

**Decision:** Use Prometheus for metrics and Grafana for visualization.

**Rationale:**
- **Industry Standard**: Widely adopted in cloud-native applications
- **Pull-Based**: Prometheus scrapes metrics, doesn't require agents
- **Custom Metrics**: Easy to add application-specific metrics
- **Pre-built Dashboards**: Grafana has excellent visualization capabilities
- **Alerting**: Can set up alerts on metric thresholds

**Metrics Tracked:**
- Total events created (by source and type)
- Events successfully queued vs failed
- API request duration (latency)
- Queue size and consumer count

---

### 7. Docker Compose for Local Development

**Decision:** Use Docker Compose instead of manual installation.

**Rationale:**
- **Reproducibility**: Same environment on all machines
- **Simplicity**: One command to start entire stack
- **Isolation**: Services don't conflict with local installations
- **Production Parity**: Similar to container orchestration in production
- **Easy Cleanup**: Remove everything with one command

---

### 8. Synchronous vs Asynchronous Processing

**Decision:** Use asynchronous processing via message queue.

**Rationale:**
- **Improved Response Time**: API responds immediately without waiting for DB write
- **Better User Experience**: Clients don't wait for slow operations
- **Fault Tolerance**: If MongoDB is down, events queue up and process later
- **Scalability**: Add more consumers to handle increased load

**Flow:**
```
Client → API (fast response) → RabbitMQ → Consumer → MongoDB
         ↓
    Returns immediately
```

---

### 9. Event Data Model

**Decision:** Flexible event structure with required fields and free-form payload.

```json
{
  "source": "string",      // Required: Service name
  "type": "string",        // Required: Event type
  "payload": {},           // Required: Any JSON object
  "timestamp": "string"    // Required: ISO8601 timestamp
}
```


### 10. Health Checks

**Decision:** Implement health check endpoints at both application and container levels.

**Application Level:**
- `/health` endpoint checks RabbitMQ connectivity
- Returns 200 if healthy, 503 if unhealthy

**Container Level:**
- Docker healthchecks for RabbitMQ and MongoDB
- Ensures dependencies are ready before starting dependent services

**Benefit:**
- Load balancers can route traffic away from unhealthy instances
- Docker Compose ensures correct startup order
- Easy monitoring integration

---

## 📊 Monitoring & Observability

### Grafana Dashboard

**Access:** http://localhost:3000 (admin/admin)

The pre-configured dashboard shows:
1. **Total Events Created** - Counter showing lifetime event count
2. **Events by Source** - Time-series showing which services generate events
3. **Queue Size** - Current messages waiting in RabbitMQ
4. **API Request Duration** - Average response time of API endpoints
5. **Success vs Failed Events** - Rate of successful vs failed event submissions
6. **Active Consumers** - Number of consumer services processing events

### Prometheus Queries

**Access:** http://localhost:9090

Useful queries:
```promql
# Total events created
sum(events_created_total)

# Events per second (last 5 minutes)
rate(events_queued_total[5m])

# Average API response time
rate(api_request_duration_seconds_sum[5m]) / rate(api_request_duration_seconds_count[5m])

# Current queue size
rabbitmq_queue_size

# Failed event rate
rate(events_failed_total[5m])

# Events by source
sum by (source) (events_created_total)
```

### RabbitMQ Management UI

**Access:** http://localhost:15672 (guest/guest)

Features:
- View queue depth and message rates
- Monitor consumer connections
- See message flow rates
- Manual queue management (purge, delete)

---
### troubleshooting

### Complete System Reset

If everything is broken:
```bash
# Stop and remove all containers, networks, and volumes
docker-compose down -v

# Remove images
docker-compose down --rmi all

# Rebuild from scratch
docker-compose up -d --build

# Watch logs
docker-compose logs -f
```

---

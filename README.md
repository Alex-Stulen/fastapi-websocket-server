# FastAPI WebSocket Server with Graceful Shutdown

A production-style FastAPI application providing real-time WebSocket notifications, connection management, and a graceful shutdown mechanism.

---

## Project Overview

- **WebSocket endpoint** (`/ws`) — clients connect and receive periodic `ping` messages every N seconds. Messages sent by the client are echoed back.
- **HTTP endpoint** (`POST /broadcast`) — triggers an immediate broadcast to all connected WebSocket clients.
- **Graceful shutdown** — on `SIGTERM`/`SIGINT` each worker waits up to 30 minutes for its own active connections to close before exiting.
- **Rotating file logs** — logs are written to console and a size-rotated file.

---

## Setup

### Prerequisites

- Python 3.10+
- (Optional) Docker & Docker Compose

### Local installation

```bash
# 1. Clone / enter the project directory
cd <project-root>

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and (optionally) edit configuration
cp .env.example .env
```

---

## Running locally

### Single worker

```bash
uvicorn main:app
```

### Multiple workers

```bash
uvicorn main:app --workers 4
```

Each worker process manages its own WebSocket connections independently.

---

## Running with Docker

```bash
# Build and start
docker compose up --build

# Stop (sends SIGTERM, waits up to stop_grace_period)
docker compose down
```

---

## Testing the WebSocket endpoint

Using [websocat](https://github.com/vi/websocat):

```bash
websocat ws://localhost:8000/ws
```

Or using the browser console:

```javascript
const ws = new WebSocket("ws://localhost:8000/ws");
ws.onmessage = (e) => console.log("Received:", e.data);
ws.send("hello");  // echoed back
```

Periodic `ping` messages arrive automatically every `BROADCAST_INTERVAL_SECONDS` seconds:

```json
{"type": "ping", "timestamp": "2024-01-01T12:00:00+00:00"}
```

### Manual broadcast via HTTP

```bash
curl -X POST http://localhost:8000/broadcast \
     -H "Content-Type: application/json" \
     -d '{"message": {"type": "announcement", "text": "Hello everyone!"}}'
```

---

## Graceful Shutdown Logic

1. The process receives `SIGTERM` or `SIGINT`.
2. The `ShutdownManager` sets an internal flag — **new WebSocket connections are rejected** with close code `1001 (Going Away)`.
3. A wait loop runs, checking every `SHUTDOWN_LOG_INTERVAL_SECONDS` seconds:
   - If **all connections closed** → exit immediately.
   - If **`SHUTDOWN_TIMEOUT_SECONDS` elapsed** → force exit.
   - Otherwise → log remaining connections and time, then sleep.
4. Each uvicorn worker handles only its own connections — no cross-process state.

### Key configuration variables

| Variable | Default | Description |
|---|---|---|
| `SHUTDOWN_TIMEOUT_SECONDS` | `1800` | Max wait time (30 min) |
| `SHUTDOWN_LOG_INTERVAL_SECONDS` | `5` | Progress log interval |
| `BROADCAST_INTERVAL_SECONDS` | `10` | Periodic ping interval |
| `LOG_FILE_PATH` | `logs/app.log` | Rotating log file path |
| `LOG_FILE_MAX_BYTES` | `5242880` | Max log file size (5 MB) |
| `LOG_FILE_BACKUP_COUNT` | `5` | Number of backup files |

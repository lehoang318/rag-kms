# Deployment Architecture

## Local Development Setup

```
┌─────────────────────────────────────────┐
│           Developer Machine             │
├─────────────────────────────────────────┤
│                                         │
│  ┌──────────────────────────────────┐  │
│  │   Python Virtual Environment     │  │
│  │   - FastAPI Server               │  │
│  │   - RAG System                   │  │
│  │   - In-Memory Stores             │  │
│  └──────────────────────────────────┘  │
│              ↕                          │
│  ┌──────────────────────────────────┐  │
│  │   Local File System              │  │
│  │   - Knowledge Base Documents     │  │
│  │   - Configuration (.env)         │  │
│  └──────────────────────────────────┘  │
│              ↕                          │
│  ┌──────────────────────────────────┐  │
│  │   Web Browser                    │  │
│  │   - localhost:8000               │  │
│  └──────────────────────────────────┘  │
│                                         │
└─────────────────────────────────────────┘
              ↕
    ┌──────────────────┐
    │  Internet        │
    │  - Gemini API    │
    │  - Model CDNs    │
    └──────────────────┘
```

## Production Deployment (Docker)

```yaml
# docker-compose.yml
version: '3.8'

services:
  web:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./knowledge_base:/data/knowledge_base:ro
      - ./logs:/app/logs
    environment:
      - HTTP_PORT=8000
      - GEMINI_API_KEY=${GEMINI_API_KEY}
      - GEMINI_MODEL=gemini-1.5-flash
      - EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
      - RAG_TOP_K=5
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

## Cloud Deployment Architecture (Future)

```
┌─────────────────────────────────────────────────────┐
│                   Load Balancer                     │
└─────────────────┬───────────────────────────────────┘
                  │
      ┌───────────┴───────────┐
      │                       │
┌─────▼─────┐         ┌──────▼──────┐
│  Server   │         │   Server    │
│  Instance │         │   Instance  │
│    #1     │         │     #2      │
└─────┬─────┘         └──────┬──────┘
      │                      │
      └──────────┬───────────┘
                 │
      ┌──────────▼──────────┐
      │                     │
┌─────▼─────┐     ┌────────▼────────┐
│ PostgreSQL│     │  Redis Cache    │
│ + pgvector│     │  (Sessions)     │
└───────────┘     └─────────────────┘
      │
┌─────▼─────┐
│    S3     │
│ Documents │
└───────────┘
```
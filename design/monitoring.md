# Monitoring & Observability

## Health Check Endpoint

```json
GET /health

Response:
{
  "status": "healthy",
  "service": "Local Knowledge Base Management System",
  "version": "1.0.0",
  "rag_initialized": true,
  "timestamp": "2024-02-16T10:30:00Z",
  "rag_health": {
    "document_count": 1234,
    "model": "gemini-1.5-flash",
    "embedding_model": "all-MiniLM-L6-v2"
  }
}
```

## Statistics Endpoint

```json
GET /api/rag-stats

Response:
{
  "status": "success",
  "stats": {
    "is_initialized": true,
    "total_documents": 1234,
    "llm_model": "gemini-1.5-flash",
    "embedding_model": "all-MiniLM-L6-v2",
    "chunk_size": 500,
    "chunk_overlap": 50,
    "top_k": 5
  }
}
```

## Logging Strategy

```python
# Log Levels
* DEBUG: Detailed pipeline execution, chunk processing
* INFO: API calls, query processing, initialization
* WARNING: Retries, fallbacks, deprecated features
* ERROR: Failed requests, processing errors
* CRITICAL: System failures, startup issues

# Log Format
"%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Log Destinations
* Console: stdout (development)
* File: logs/app.log (production)
* Structured: JSON format (cloud deployment)
```

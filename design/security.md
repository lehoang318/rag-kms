# Security Measures

## 1. Input Validation
```python
# Path validation
* Normalize to absolute paths
* Block system directories: /etc, /sys, /proc, /root, /boot
* Verify directory existence and permissions

# Query validation
* Length limits: 1-10,000 characters
* Sanitization: strip whitespace
* Type checking: Pydantic models

# Model validation
* Alphanumeric + allowed special chars only
* Whitelist approach for available models
```

## 2. Error Handling
```python
# Global exception handler
* Catches unhandled exceptions
* Structured error responses
* Configurable detail level (DEBUG mode)
* Proper HTTP status codes

# Request timeouts
* SSE: 300 seconds (5 minutes)
* Query processing: handled by FastAPI
* Connection keep-alive management
```

## 3. Resource Protection
```python
# Queue management
* Max queue size: 1000 items
* Automatic cleanup on disconnect
* Session-based isolation

# Memory limits
* Document store: in-memory (configurable)
* Chat history: session-scoped
* Streaming buffer: automatic flushing
```

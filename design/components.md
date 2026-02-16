# Component Specifications

## 1. Web Frontend

### Welcome Page (`welcome.html`)
**Purpose**: Initial landing page for directory selection and system initialization

**Features**:
* Directory path input with validation
* Real-time initialization progress indicator
* System status display
* Automatic redirect to chat on success

**UI Components**:
```
┌─────────────────────────────────────────┐
│  [🔙]  Local Knowledge Base             │
│                                         │
│  ┌───────────────────────────────────┐ │
│  │  Enter directory path...          │ │
│  └───────────────────────────────────┘ │
│                                         │
│  ┌───────────────────────────────────┐ │
│  │         [Submit]                  │ │
│  └───────────────────────────────────┘ │
│                                         │
│  [●] System Ready                      │
└─────────────────────────────────────────┘
```

**Technical Details**:
* Framework: Vanilla JavaScript + TailwindCSS
* Validation: Client-side path format checking
* API Calls: POST /api/set-directory
* State Management: LocalStorage for last used path (future)

### Chat Page (`chat.html`)
**Purpose**: Interactive chat interface with streaming responses

**Features**:
* Real-time message streaming via SSE
* Markdown rendering with syntax highlighting
* Model selection dropdown
* Auto-scrolling chat window
* Multi-line input support (Shift+Enter)
* Session management

**UI Components**:
```
┌─────────────────────────────────────────────┐
│ [🔙 Back]  Knowledge Base Chat  [Model ▼]  │
├─────────────────────────────────────────────┤
│                                             │
│  ┌────────────────────────────────────┐    │
│  │ Bot: Hello! How can I help?        │    │
│  └────────────────────────────────────┘    │
│                                             │
│          ┌─────────────────────────────┐   │
│          │ User: What is this about?   │   │
│          └─────────────────────────────┘   │
│                                             │
│  ┌────────────────────────────────────┐    │
│  │ Bot: [Streaming response...]       │    │
│  └────────────────────────────────────┘    │
│                                             │
├─────────────────────────────────────────────┤
│ [Type your message...]            [Send 📤] │
│ Press Enter to send, Shift+Enter for newline│
└─────────────────────────────────────────────┘
```

**Technical Details**:
* SSE Implementation: EventSource / Fetch with ReadableStream
* Markdown: marked.js library
* Syntax Highlighting: Built-in code block styling
* Auto-resize: Dynamic textarea height adjustment
* Error Recovery: Automatic retry on connection loss

## 2. HTTP Server (`server.py`)

**Framework**: FastAPI 0.115.0  
**Runtime**: uvicorn with asyncio support  
**Port**: Configurable via HTTP_PORT (default: 8000)

### API Endpoints

| Method | Endpoint             | Description               | Request                           | Response   |
| ------ | -------------------- | ------------------------- | --------------------------------- | ---------- |
| GET    | `/`                  | Serve welcome page        | -                                 | HTML       |
| GET    | `/chat`              | Serve chat interface      | -                                 | HTML       |
| GET    | `/health`            | Health check with stats   | -                                 | JSON       |
| GET    | `/api/status`        | System status             | -                                 | JSON       |
| GET    | `/api/models`        | Available LLM models      | -                                 | JSON       |
| GET    | `/api/rag-stats`     | RAG statistics            | -                                 | JSON       |
| POST   | `/api/set-directory` | Initialize knowledge base | `{path: string}`                  | JSON       |
| POST   | `/api/query`         | Non-streaming query       | `{query: string, model?: string}` | JSON       |
| POST   | `/api/query-stream`  | Streaming query (SSE)     | `{query: string, model?: string}` | SSE Stream |
| POST   | `/api/reset`         | Reset system state        | -                                 | JSON       |

### Request/Response Models

```python
# Request Models
class DirectoryRequest(BaseModel):
    path: str  # Validated, normalized absolute path

class QueryRequest(BaseModel):
    query: str  # 1-10000 chars, sanitized
    model: Optional[str]  # Model ID validation

# Response Models
class QueryResponse(BaseModel):
    status: str  # "success" | "failed"
    response: Optional[str]
    error: Optional[str]
```

### SSE Streaming Protocol

**Event Format**:
```javascript
// Chunk event
data: {"content": "text chunk", "start": false, "finish_reason": null}

// Completion event
data: {"done": true, "status": "success", "response": "full text", "error": null}

// Error event
data: {"done": true, "status": "error", "error": "error message"}
```

**Connection Headers**:
```
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
X-Accel-Buffering: no
```

### Security Features

1. **Input Validation**
   - Path traversal prevention
   - System directory blocking (`/etc`, `/sys`, `/proc`, `/root`, `/boot`)
   - Query length limits (1-10000 chars)
   - Model name format validation

2. **Error Handling**
   - Global exception handler
   - Structured error responses
   - Request timeout (300s)
   - Queue overflow protection

3. **CORS Configuration**
   - Configurable origins
   - Credentials support
   - All methods/headers allowed (dev mode)

## 3. RAG System (`rag.py`)

**Framework**: Haystack 2.8.0  
**LLM Provider**: Google Gemini (via haystack-integrations-google-genai)  
**Embeddings**: Sentence Transformers

### Initialization Pipeline

```
┌──────────────────────────────────────────────────────┐
│                 INDEXING PIPELINE                    │
├──────────────────────────────────────────────────────┤
│                                                      │
│  [Files] → [Router] → [Converters] → [Joiner]      │
│                ↓                                     │
│            [Cleaner] → [Splitter] → [Embedder]      │
│                                        ↓             │
│                              [Document Writer]       │
│                                        ↓             │
│                              [Document Store]        │
│                                                      │
└──────────────────────────────────────────────────────┘
```

**Components**:
1. **FileTypeRouter**: Routes files by MIME type
2. **Converters**: Transform files to documents
   - TextFileToDocument
   - HTMLToDocument
   - MarkdownToDocument
   - PyPDFToDocument
   - JSONConverter
   - CSV (via TextFileToDocument)
3. **DocumentCleaner**: Normalizes whitespace, removes empty lines
4. **DocumentSplitter**: Chunks by word (size=500, overlap=50)
5. **DocumentEmbedder**: Generates vector embeddings
6. **DocumentWriter**: Stores in document store

### Retrieval Pipeline

```
┌──────────────────────────────────────────────────────┐
│                RETRIEVAL PIPELINE                    │
├──────────────────────────────────────────────────────┤
│                                                      │
│  [Query] → [Text Embedder]                          │
│                  ↓                                   │
│            [Embedding Retriever] ┐                   │
│                  ↓               ├→ [Doc Joiner]    │
│            [BM25 Retriever] ─────┘        ↓          │
│                                    [Prompt Builder]  │
│                                                      │
└──────────────────────────────────────────────────────┘
```

**Hybrid Retrieval Strategy**:
* **BM25 (Keyword)**: Statistical term matching, good for exact terms
* **Embedding (Semantic)**: Vector similarity, good for concepts
* **Fusion**: Reciprocal Rank Fusion combines both scores
* **Top-K**: Configurable (default: 5)

### Generation Pipeline (Agent-Based)

```
┌──────────────────────────────────────────────────────┐
│               GENERATION PIPELINE                    │
├──────────────────────────────────────────────────────┤
│                                                      │
│  [Chat History Retriever]                           │
│            ↓                                         │
│  [Agent with Tools] ─→ [Retrieval Tool]             │
│       ↓       ↑             ↓                        │
│  [Gemini AI] ─┘      [Context Docs]                 │
│       ↓                                              │
│  [Streaming Response]                                │
│       ↓                                              │
│  [Chat History Writer]                               │
│                                                      │
└──────────────────────────────────────────────────────┘
```

**Agent System Prompt**:
```
You are a helpful AI assistant that answers users' questions 
based on the knowledge base. When users ask questions, use the 
`retrieval_tool` to fetch supporting documents. Provide accurate, 
concise answers based on retrieved information. If information is 
not in the knowledge base, clearly state that you don't have that 
information. Stay helpful and professional.
```

### Configuration Parameters

| Parameter     | Environment Variable | Default          | Description                      |
| ------------- | -------------------- | ---------------- | -------------------------------- |
| API Key       | GEMINI_API_KEY       | -                | Google Gemini API key (required) |
| Model         | GEMINI_MODEL         | gemini-1.5-flash | Default LLM model                |
| Embedding     | EMBEDDING_MODEL      | all-MiniLM-L6-v2 | Sentence Transformers model      |
| Top-K         | RAG_TOP_K            | 5                | Documents to retrieve            |
| Chunk Size    | -                    | 500              | Words per document chunk         |
| Chunk Overlap | -                    | 50               | Overlapping words between chunks |

### Performance Characteristics

| Operation           | Time Complexity   | Notes                                       |
| ------------------- | ----------------- | ------------------------------------------- |
| Indexing            | O(n*m)            | n=files, m=avg chunks per file              |
| BM25 Retrieval      | O(log n)          | Inverted index lookup                       |
| Embedding Retrieval | O(n)              | Vector similarity (FAISS would be O(log n)) |
| Generation          | O(context_length) | Depends on Gemini API                       |

**Memory Usage**:
* Document Store: ~1MB per 1000 chunks (text only)
* Embeddings: ~1.5KB per chunk (384-dim vectors)
* Chat History: ~1KB per message

## 4. Configuration Management (`config.py`)

**Purpose**: Centralized, type-safe configuration with validation

**Features**:
* Environment variable loading via python-dotenv
* Type conversion and validation
* Default value support
* Comprehensive error messages

**Configuration Structure**:
```python
HTTP_PORT: int           # 1-65535
GEMINI_API_KEY: str      # Min length validation
GEMINI_MODEL: str        # Model ID
EMBEDDING_MODEL: str     # Model path/ID
RAG_TOP_K: int          # 1-100
DEBUG: bool             # Optional, default=False
```

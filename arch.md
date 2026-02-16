# Local Knowledge Base Management System - Architecture Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Diagrams](#architecture-diagrams)
3. [Component Specifications](#component-specifications)
4. [Data Flow](#data-flow)
5. [Technical Stack](#technical-stack)
6. [Security & Performance](#security--performance)
7. [Deployment Architecture](#deployment-architecture)

---

## System Overview

### Purpose
A production-ready Retrieval-Augmented Generation (RAG) system that enables intelligent querying and analysis of local document collections using Google Gemini AI and Haystack framework.

### Key Capabilities
* **Hybrid Retrieval**: Combines BM25 keyword search with semantic embedding search
* **Multi-Format Processing**: Supports PDF, Markdown, HTML, CSV, JSON, and text files
* **Real-Time Streaming**: Server-Sent Events (SSE) for live AI response streaming
* **Conversational Context**: Maintains chat history for contextual follow-up questions
* **Model Selection**: Dynamic switching between Gemini model variants

### Design Principles
* **Modularity**: Clear separation between UI, server, and RAG components
* **Scalability**: Pipeline-based architecture supports extensibility
* **User-Centric**: Responsive UI with real-time feedback
* **Security-First**: Input validation, path sanitization, and error boundaries

---

## Architecture Diagrams

### High-Level System Architecture

```mermaid
graph TB
    subgraph "Client Layer"
        A[Web Browser]
        A1[Welcome Page]
        A2[Chat Interface]
    end
    
    subgraph "Server Layer"
        B[FastAPI Server]
        B1[API Endpoints]
        B2[SSE Streaming]
        B3[Session Management]
    end
    
    subgraph "RAG Layer"
        C[RAG System]
        C1[Indexing Pipeline]
        C2[Retrieval Pipeline]
        C3[Generation Pipeline]
    end
    
    subgraph "Storage Layer"
        D1[InMemory Document Store]
        D2[InMemory Chat Store]
        D3[File System]
    end
    
    subgraph "External Services"
        E1[Google Gemini API]
        E2[Sentence Transformers]
    end
    
    A --> B
    B --> C
    C --> D1
    C --> D2
    C --> D3
    C --> E1
    C --> E2
    
    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#f0e1ff
    style D1 fill:#e1ffe1
    style D2 fill:#e1ffe1
    style D3 fill:#e1ffe1
    style E1 fill:#ffe1e1
    style E2 fill:#ffe1e1
```

### Sequence Diagram - Complete User Flow

```mermaid
sequenceDiagram
    actor User
    participant Browser as Web Browser
    participant Server as FastAPI Server
    participant RAG as RAG System
    participant DocStore as Document Store
    participant FS as File System
    participant Gemini as Gemini API
    
    Note over User,Gemini: Initialization Phase
    User->>Browser: Access http://localhost:8000
    Browser->>Server: GET /
    Server->>Browser: Welcome Page HTML
    Browser->>User: Display Welcome Page
    
    User->>Browser: Enter directory path
    Browser->>Server: POST /api/set-directory
    Server->>RAG: initialize(directory_path)
    
    par Parallel Processing
        RAG->>FS: Scan directory
        FS-->>RAG: List of files
        RAG->>RAG: Build indexing pipeline
        RAG->>DocStore: Index documents
        and
        Browser->>User: Show loading indicator
    end
    
    RAG-->>Server: Initialization stats
    Server-->>Browser: Success response
    Browser->>Server: GET /chat
    Server->>Browser: Chat Page HTML
    Browser->>User: Display Chat Interface
    
    Note over User,Gemini: Query Phase
    User->>Browser: Enter query + press Enter
    Browser->>Server: POST /api/query-stream
    Server->>RAG: query(text, model)
    
    RAG->>RAG: Embed query
    RAG->>DocStore: Hybrid retrieval (BM25 + Embedding)
    DocStore-->>RAG: Top-K documents
    RAG->>RAG: Build context prompt
    
    loop Streaming Response
        RAG->>Gemini: Generate with context
        Gemini-->>RAG: Response chunk
        RAG->>Server: streaming_callback(chunk)
        Server-->>Browser: SSE: data: {chunk}
        Browser->>User: Display streaming text
    end
    
    RAG->>DocStore: Store chat history
    RAG-->>Server: Complete response
    Server-->>Browser: SSE: data: {done: true}
    Browser->>User: Final formatted response
```

### Component Architecture Diagram

```mermaid
graph LR
    subgraph "Web Frontend"
        WP[Welcome Page<br/>welcome.html]
        CP[Chat Page<br/>chat.html]
        WP -->|Navigation| CP
    end
    
    subgraph "HTTP Server - server.py"
        API[API Routes]
        SSE[SSE Handler]
        VAL[Input Validator]
        ERR[Error Handler]
        
        API --> SSE
        API --> VAL
        API --> ERR
    end
    
    subgraph "RAG System - rag.py"
        direction TB
        INIT[Initialization]
        INDEX[Indexing Pipeline]
        RETR[Retrieval Pipeline]
        GEN[Generation Pipeline]
        
        INIT --> INDEX
        INDEX --> RETR
        RETR --> GEN
    end
    
    subgraph "Configuration"
        ENV[.env File]
        CFG[config.py]
        ENV --> CFG
    end
    
    WP --> API
    CP --> API
    API --> INIT
    SSE --> GEN
    CFG --> API
    CFG --> INIT
    
    style WP fill:#e3f2fd
    style CP fill:#e3f2fd
    style API fill:#fff9c4
    style SSE fill:#fff9c4
    style INIT fill:#f3e5f5
    style INDEX fill:#f3e5f5
    style RETR fill:#f3e5f5
    style GEN fill:#f3e5f5
    style ENV fill:#e8f5e9
    style CFG fill:#e8f5e9
```

---

## Component Specifications

Refer to [components.md](./design/components.md)

---

## Data Flow

Refer to [dataflow.md](./design/dataflow.md)

---

## Technical Stack

### Core Technologies

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **Backend** | FastAPI | 0.115.0 | Async web framework |
| | uvicorn | 0.32.0 | ASGI server |
| | Python | 3.9+ | Runtime |
| **RAG Framework** | Haystack | 2.8.0 | Pipeline orchestration |
| | Haystack Experimental | 0.3.0 | Chat features |
| **LLM** | Google Gemini | via API | Text generation |
| | haystack-google-genai | 1.0.0 | Integration |
| **Embeddings** | Sentence Transformers | 3.2.0 | Text embeddings |
| **Document Processing** | pypdf | 5.1.0 | PDF extraction |
| **Frontend** | TailwindCSS | CDN | Styling |
| | marked.js | CDN | Markdown rendering |
| | Vanilla JavaScript | ES6+ | Interactivity |
| **Configuration** | python-dotenv | 1.0.1 | Environment variables |

### Dependencies Tree

```
fastapi==0.115.0
├── uvicorn[standard]==0.32.0
├── pydantic==2.9.0
└── python-dotenv==1.0.1

haystack-ai==2.8.0
├── haystack-experimental==0.3.0
└── haystack-integrations-google-genai==1.0.0
    └── google-genai==0.3.0

sentence-transformers==3.2.0
├── torch (auto-installed)
└── transformers (auto-installed)

pypdf==5.1.0
python-multipart==0.0.12
```

---

## Security & Performance

### Security Measures

Refer to [design/security.md](./design/security.md)

### Performance Optimizations

Refer to [design/performance.md](./design/performance.md)

### Scalability Considerations

**Current Limitations**:
* Single-user design (no multi-tenancy)
* In-memory storage (resets on restart)
* No horizontal scaling support
* Local file system only

**Future Scalability Paths**:
1. **Storage**: PostgreSQL with pgvector for persistence
2. **Scaling**: Redis for session management, Celery for background tasks
3. **Multi-user**: User authentication, isolated document stores
4. **Cloud**: S3 for documents, managed Postgres, container deployment

---

## Deployment Architecture

Refer to [design/deployment.md](./design/deployment.md)

---

## Monitoring & Observability

Refer to [design/monitoring.md](./design/monitoring.md)

---

## API Reference
(TODO)

---

## Future Enhancements

### Planned Features

1. **Persistence Layer**
   - PostgreSQL with pgvector extension
   - Automatic backup and restore
   - Incremental indexing

2. **Multi-User Support**
   - User authentication (JWT)
   - Role-based access control
   - Isolated knowledge bases per user/team

3. **Advanced Features**
   - Document update detection
   - Automatic re-indexing
   - Custom prompt templates
   - Export chat history (PDF, Markdown)

4. **Performance**
   - Query result caching
   - FAISS vector index for faster retrieval
   - Batch query processing
   - GPU acceleration for embeddings

5. **Integration**
   - REST API client libraries
   - Slack/Discord bot integration
   - Google Drive connector
   - Notion integration

6. **Admin Features**
   - Usage analytics dashboard
   - Cost tracking (API usage)
   - System metrics visualization
   - User management interface

---

## Glossary

**RAG (Retrieval-Augmented Generation)**: Technique combining information retrieval with text generation for factual, grounded responses

**BM25**: Ranking function for keyword-based document retrieval (Best Matching 25)

**Embedding**: Dense vector representation of text capturing semantic meaning

**SSE (Server-Sent Events)**: HTTP-based protocol for server-to-client real-time streaming

**Haystack**: Open-source NLP framework for building search systems

**Document Store**: Storage system for searchable documents with metadata

**Pipeline**: Sequence of processing components for data transformation

**Top-K**: Selecting K highest-scoring results from a larger set

**Chunk**: Small segment of text from a larger document

**Reciprocal Rank Fusion**: Algorithm for combining multiple ranked result lists

---

## References

* [Haystack Documentation](https://docs.haystack.deepset.ai/)
* [Anthropic Claude AI](https://www.anthropic.com/)
* [Google Gemini API](https://ai.google.dev/docs)
* [Sentence Transformers](https://www.sbert.net/)
* [FastAPI Documentation](https://fastapi.tiangolo.com/)
* [SSE Specification](https://html.spec.whatwg.org/multipage/server-sent-events.html)

---

**Document Version**: 2.0  
**Last Updated**: 2024-02-16  
**Authors**: Development Team  
**Status**: Production Ready

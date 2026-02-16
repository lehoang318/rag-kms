# Data Flow

## RAG Pipeline
```mermaid
flowchart TD
    A[Document Files] --> B{File Type Router}
    
    B -->|.txt| C1[Text Converter]
    B -->|.md| C2[Markdown Converter]
    B -->|.html| C3[HTML Converter]
    B -->|.pdf| C4[PDF Converter]
    B -->|.csv| C5[CSV Converter]
    B -->|.json| C6[JSON Converter]
    
    C1 & C2 & C3 & C4 & C5 & C6 --> D[Document Joiner]
    
    D --> E[Document Cleaner]
    E --> F[Document Splitter<br/>chunk_size=500<br/>overlap=50]
    F --> G[Embedding Generator<br/>SentenceTransformers]
    G --> H[InMemory Document Store<br/>BM25 + Vector Index]
    
    style A fill:#e1f5fe
    style B fill:#fff3e0
    style D fill:#f3e5f5
    style E fill:#e8f5e9
    style F fill:#fce4ec
    style G fill:#f1f8e9
    style H fill:#ede7f6
```

## Document Indexing Flow

```
User Directory
    ↓
File Scanner (recursive)
    ↓
File Type Detection (MIME)
    ↓
Format Conversion (to Document)
    ↓
Text Cleaning & Normalization
    ↓
Chunking (500 words, 50 overlap)
    ↓
Embedding Generation (384-dim vectors)
    ↓
Dual Index Storage
    ├─→ BM25 Index (term frequencies)
    └─→ Vector Index (embeddings)
```

## Query Processing Flow

```
User Query
    ↓
Query Validation & Sanitization
    ↓
Session Management (chat history)
    ↓
Query Embedding Generation
    ↓
Parallel Retrieval
    ├─→ BM25 Search (keyword)
    └─→ Vector Search (semantic)
    ↓
Result Fusion (Reciprocal Rank)
    ↓
Top-K Selection (default: 5)
    ↓
Context Prompt Construction
    ↓
LLM Generation (Gemini) with Tool Use
    ↓
Streaming Response via SSE
    ↓
Chat History Storage
    ↓
Response Display (Markdown rendered)
```

### State Management Flow

```
Application State
├─→ knowledge_base_path: Optional[str]
├─→ rag_initialized: bool
├─→ available_models: List[str]
├─→ rag_system: Optional[RAGSystem]
├─→ sse_queues: Dict[session_id, Queue]
├─→ streaming_state: Dict[session_id, State]
└─→ current_session_id: Optional[str]

RAG State
├─→ document_store: InMemoryDocumentStore
├─→ chat_store: InMemoryChatMessageStore
├─→ chat_history_id: int
├─→ current_response: str
├─→ is_initialized: bool
└─→ pipelines: {indexing, retrieval, rag}
```

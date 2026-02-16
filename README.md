# Knowledge Base Management System

A powerful RAG (Retrieval-Augmented Generation) system built with Haystack framework and Google Gemini AI for intelligent document analysis and retrieval.

## Features

* **Hybrid Retrieval**: Combines BM25 keyword search with semantic embedding search
* **Multi-Format Support**: PDF, Markdown, HTML, CSV, and plain text files
* **Streaming Responses**: Real-time AI responses using Server-Sent Events (SSE)
* **Chat History**: Maintains conversation context across queries
* **Multiple LLM Models**: Support for various Gemini models
* **Web Interface**: Modern, responsive chat interface

## Usage

### Starting the Server

```bash
python server.py
```

The server will start on the configured port (default: 8000)

Access the application at: `http://localhost:8000`

### Using the Application

1. **Welcome Page**: Enter the path to your knowledge base directory
  + Example: `/home/user/documents` or `C:\Users\user\Documents`
  + The system will analyze and index all supported files

2. **Chat Page**: Ask questions about your documents
  + Type your question in the input box
  + Select the desired LLM model (optional)
  + Press Enter or click Send
  + Watch as the AI streams its response in real-time

### Supported File Types

* **Documents**: PDF (`.pdf`)
* **Markup**: Markdown (`.md`), HTML (`.html`, `.htm`)
* **Data**: CSV (`.csv`)
* **Text**: Plain text (`.txt`)

## Configuration Options

### Environment Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `HTTP_PORT` | HTTP server port | 8000 | Yes |
| `GEMINI_API_KEY` | Google Gemini API key | - | Yes |
| `GEMINI_MODEL` | Default Gemini model | gemini-1.5-flash | Yes |
| `EMBEDDING_MODEL` | Sentence Transformers model | all-MiniLM-L6-v2 | Yes |
| `RAG_TOP_K` | Documents to retrieve per query | 5 | Yes |
| `DEBUG` | Enable debug logging | false | No |

### Available Gemini Models

* `gemini-2.5-flash` - Well-rounded capabilities, best for large scale processing, low-latency, high volume tasks that require thinking, and agentic use cases. (recommended)
* `gemini-2.5-flash-lite` - Optimized for cost-efficiency and high throughput. 
* `gemini-2.5-pro` - Capable of reasoning over complex problems in code, math, and STEM, as well as analyzing large datasets, codebases, and documents using long context. 

### Embedding Models

* `sentence-transformers/all-MiniLM-L6-v2` - Fast, 384 dimensions (recommended)
* `sentence-transformers/all-mpnet-base-v2` - Better quality, 768 dimensions
* `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` - Multilingual support

## Installation

* Prerequisites
  + Python 3.9 or higher
  + Google Gemini API key ([Get one here](https://makersuite.google.com/app/apikey))

### 1. Clone or Download the Project

```bash
git clone <your-repo-url>
cd local-knowledge-base
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# On Windows
venv\Scripts\activate

# On macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` and add your configuration:

```bash
HTTP_PORT=8000
GEMINI_API_KEY=your_actual_api_key_here
GEMINI_MODEL=gemini-1.5-flash
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RAG_TOP_K=5
DEBUG=false
```

## Architecture
Refer to [arch.md](./arch.md)

## API Endpoints

### Public Endpoints

* `GET /` - Welcome page
* `GET /chat` - Chat interface
* `GET /health` - Health check

### API Endpoints

* `GET /api/models` - List available LLM models
* `GET /api/status` - Get system status
* `GET /api/rag-stats` - Get RAG statistics
* `POST /api/set-directory` - Initialize knowledge base
* `POST /api/query` - Query without streaming (fallback)
* `POST /api/query-stream` - Query with SSE streaming
* `POST /api/reset` - Reset system state

## Troubleshooting

### Port Already in Use

If port 8000 is already in use, change `HTTP_PORT` in `.env`:

```bash
HTTP_PORT=6996
```

### Gemini API Errors

* Verify your API key is correct
* Check your API quota at [Google AI Studio](https://makersuite.google.com/)
* Ensure the selected model is available in your region

### File Indexing Issues

* Ensure the directory path is absolute
* Check file permissions
* Verify files are in supported formats
* Check logs for specific errors

### Slow Performance

* Reduce `RAG_TOP_K` value for faster retrieval
* Use `gemini-2.5-flash-lite` for faster responses
* Use `all-MiniLM-L6-v2` embedding model for speed
* Consider reducing document chunk size

## Development

### Project Structure

```
.
├── server.py             # HTTP server with SSE streaming
├── rag.py                # RAG system implementation
├── config.py             # Configuration management
├── welcome.html          # Welcome page
├── chat.html             # Chat interface
├── requirements.txt      # Python dependencies
├── .env.example          # Environment template
└── README.md             # This file
```

### Running in Debug Mode

Enable detailed logging:

```bash
DEBUG=true python server.py
```

### Testing API Endpoints

```bash
# Check health
curl http://localhost:8000/health

# Get available models
curl http://localhost:8000/api/models

# Query (non-streaming)
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is this about?", "model": "gemini-1.5-flash"}'
```

## Performance Optimization

### For Large Knowledge Bases

1. Increase chunk size:
   ```python
   RAGSystem(streaming_callback, chunk_size=1000, chunk_overlap=100)
   ```

2. Use more powerful embedding model:
   ```bash
   EMBEDDING_MODEL=sentence-transformers/all-mpnet-base-v2
   ```

3. Increase retrieval count:
   ```bash
   RAG_TOP_K=10
   ```

### For Faster Responses

1. Use smaller chunk size:
   ```python
   RAGSystem(streaming_callback, chunk_size=300, chunk_overlap=30)
   ```

2. Reduce retrieval count:
   ```bash
   RAG_TOP_K=3
   ```

3. Use faster model:
   ```bash
   GEMINI_MODEL=gemini-2.5-flash-lite
   ```

## Security Considerations

* The system prevents access to system directories (`/etc`, `/sys`, `/proc`, `/root`, `/boot`)
* Input validation is performed on all user inputs
* API keys should be kept secure and never committed to version control
* Consider adding authentication for production deployments
* Use HTTPS in production environments

## Limitations

* In-memory document store (resets on restart)
* Limited to local, text-based documents
* No built-in authentication/authorization
* Single-user design (not multi-tenant)
* Requires internet connection for Gemini API

## Future Enhancements

* [ ] Persistent document store (SQLite, PostgreSQL)
* [ ] Document update detection and re-indexing
* [ ] Support for more file formats (DOCX, PPTX, XLSX)
* [ ] Image and table extraction from PDFs
* [ ] Batch document upload via web interface
* [ ] Export chat history
* [ ] Custom prompt templates
* [ ] Support other LLMs (Anthropic, OpenAI, ...)
* [ ] User authentication and authorization
* [ ] Multi-user support with separate knowledge bases

## Support

For issues and questions:

* Check the [Troubleshooting](#troubleshooting) section
* Review [Haystack documentation](https://docs.haystack.deepset.ai/)
* Check [Gemini API documentation](https://ai.google.dev/docs)

## Acknowledgments

* [Haystack](https://haystack.deepset.ai/) by deepset
* [Anthropic Claude AI](https://www.anthropic.com/)
* [Google Gemini AI](https://ai.google.dev/)
* [FastAPI](https://fastapi.tiangolo.com/)
* [Sentence Transformers](https://www.sbert.net/)

"""
RAG System Implementation using Haystack Framework

This module encapsulates the Retrieval-Augmented Generation (RAG) system
for the Local Knowledge Base Management System.
"""

import config

import logging
from pathlib import Path
from typing import List, Dict, Optional, Any, Callable
from datetime import datetime

from google import genai

from haystack import Pipeline, Document
from haystack.components.agents import Agent
from haystack.components.converters import (
    HTMLToDocument,
    MarkdownToDocument,
    PyPDFToDocument,
    TextFileToDocument,
)
from haystack.components.preprocessors import DocumentSplitter, DocumentCleaner
from haystack.components.writers import DocumentWriter
from haystack.components.joiners import DocumentJoiner
from haystack.components.retrievers import (
    InMemoryBM25Retriever,
    InMemoryEmbeddingRetriever,
)
from haystack.components.embedders import (
    SentenceTransformersDocumentEmbedder,
    SentenceTransformersTextEmbedder,
)
from haystack.components.builders import PromptBuilder
from haystack.document_stores.in_memory import InMemoryDocumentStore
from haystack.components.routers import FileTypeRouter
from haystack.dataclasses import ChatMessage
from haystack.dataclasses import StreamingChunk
from haystack.tools import PipelineTool
from haystack.utils import Secret

from haystack_integrations.components.generators.google_genai import (
    GoogleGenAIChatGenerator,
)
from haystack_experimental.chat_message_stores.in_memory import InMemoryChatMessageStore
from haystack_experimental.components.retrievers import ChatMessageRetriever
from haystack_experimental.components.writers import ChatMessageWriter


logger = logging.getLogger(__name__)


def get_available_models() -> List[str]:
    """
    Get list of available Gemini models that support content generation.
    
    Returns:
        List of model IDs
        
    Raises:
        Exception: If unable to connect to Gemini or fetch models
    """
    available_models = []

    # Initialize Gemini client
    logger.info("Connecting to Gemini AI...")
    try:
        gemini_client = genai.Client(api_key=config.GEMINI_API_KEY)
        logger.info("Gemini client initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")
        raise

    # Collect available models from Gemini
    logger.info("Collecting available Gemini models...")
    try:
        models = gemini_client.models.list()

        for model in models:
            model_name = model.name
            # Extract model ID from full name (e.g., "models/gemini-pro" -> "gemini-pro")
            if "/" in model_name:
                model_id = model_name.split("/")[-1]
            else:
                model_id = model_name

            # Only include models that support generateContent
            if "generateContent" in model.supported_actions:
                available_models.append(model_id)
                logger.info(f"  Found model: {model_id}")

        logger.info(f"Available models: {available_models}")

    except Exception as e:
        logger.error(f"Failed to fetch models from Gemini: {e}")
        raise

    if not available_models:
        logger.warning("No generative models found!")

    return available_models


class RAGSystem:
    """
    RAG System for knowledge base management using Haystack framework.

    Features:
    - Hybrid retrieval (BM25 + Embedding)
    - Multi-format document support (PDF, HTML, Markdown, Text, CSV)
    - Chat history integration with InMemoryChatMessageStore
    - Gemini AI integration for response generation
    - Streaming response support
    """

    def __init__(
        self,
        streaming_callback: Callable[[str, bool, Optional[str]], None],
        chunk_size: int = 500,
        chunk_overlap: int = 50
    ):
        """
        Initialize the RAG system.

        Args:
            streaming_callback: Callback function for streaming responses
                Parameters: (content: str, start: bool, finish_reason: Optional[str])
            chunk_size: Size of text chunks for splitting documents
            chunk_overlap: Overlap between chunks
        """
        self.streaming_callback = streaming_callback
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        # Current response accumulator for streaming
        self.current_response = ""

        # Gemini chat generator
        self.llm_model = config.GEMINI_MODEL
        self.chat_generator = GoogleGenAIChatGenerator(
            api_key=Secret.from_token(config.GEMINI_API_KEY),
            model=self.llm_model
        )
        logger.info(f"RAG System created with model: {self.llm_model}")
        logger.info(f"Embedding model: {config.EMBEDDING_MODEL}")

        # Document store
        self.document_store = InMemoryDocumentStore()

        # Chat message store for conversation history
        self.chat_store = InMemoryChatMessageStore()
        self.chat_history_id = 0

        # Pipelines
        self.indexing_pipeline: Optional[Pipeline] = None
        self.retrieval_pipeline: Optional[Pipeline] = None
        self.rag_pipeline: Optional[Pipeline] = None

        # Initialization status
        self.is_initialized = False

    def initialize(self, knowledge_base_path: str) -> Dict[str, Any]:
        """
        Initialize the RAG system with a knowledge base directory.

        Args:
            knowledge_base_path: Path to the knowledge base directory

        Returns:
            Dictionary with initialization statistics

        Raises:
            ValueError: If path doesn't exist or is not a directory
            Exception: If initialization fails
        """
        try:
            kb_path = Path(knowledge_base_path)

            if not kb_path.exists():
                raise ValueError(f"Path does not exist: {knowledge_base_path}")

            if not kb_path.is_dir():
                raise ValueError(f"Path is not a directory: {knowledge_base_path}")

            logger.info(f"Initializing RAG system for: {knowledge_base_path}")

            # Build indexing pipeline
            self._build_indexing_pipeline()

            # Build retrieval pipeline
            self._build_retrieval_pipeline()

            # Build RAG pipeline with chat
            self._build_rag_pipeline()

            # Index documents
            stats = self._index_documents(kb_path)

            self.is_initialized = True
            logger.info("RAG system initialized successfully")

            return stats

        except Exception as e:
            logger.error(f"Failed to initialize RAG system: {e}", exc_info=True)
            raise

    def _build_indexing_pipeline(self):
        """Build the document indexing pipeline with multi-format support."""
        logger.info("Building indexing pipeline...")

        # Create file type router
        file_router = FileTypeRouter(
            mime_types=[
                "text/plain",
                "text/html",
                "text/markdown",
                "application/pdf",
                "text/csv",
            ]
        )

        # Create converters
        text_converter = TextFileToDocument()
        html_converter = HTMLToDocument()
        markdown_converter = MarkdownToDocument()
        pdf_converter = PyPDFToDocument()
        csv_converter = TextFileToDocument()  # CSV treated as text

        # Document cleaner
        cleaner = DocumentCleaner(
            remove_empty_lines=True,
            remove_extra_whitespaces=True,
            remove_repeated_substrings=False,
        )

        # Document splitter
        splitter = DocumentSplitter(
            split_by="word",
            split_length=self.chunk_size,
            split_overlap=self.chunk_overlap,
        )

        # Document embedder
        doc_embedder = SentenceTransformersDocumentEmbedder(
            model=config.EMBEDDING_MODEL
        )
        doc_embedder.warm_up()

        # Document writer
        writer = DocumentWriter(document_store=self.document_store)

        # Build pipeline
        self.indexing_pipeline = Pipeline()

        # Add components
        self.indexing_pipeline.add_component("router", file_router)
        self.indexing_pipeline.add_component("text_converter", text_converter)
        self.indexing_pipeline.add_component("html_converter", html_converter)
        self.indexing_pipeline.add_component("markdown_converter", markdown_converter)
        self.indexing_pipeline.add_component("pdf_converter", pdf_converter)
        self.indexing_pipeline.add_component("csv_converter", csv_converter)
        self.indexing_pipeline.add_component("joiner", DocumentJoiner())
        self.indexing_pipeline.add_component("cleaner", cleaner)
        self.indexing_pipeline.add_component("splitter", splitter)
        self.indexing_pipeline.add_component("embedder", doc_embedder)
        self.indexing_pipeline.add_component("writer", writer)

        # Connect components
        self.indexing_pipeline.connect("router.text/plain", "text_converter.sources")
        self.indexing_pipeline.connect("router.text/html", "html_converter.sources")
        self.indexing_pipeline.connect(
            "router.text/markdown", "markdown_converter.sources"
        )
        self.indexing_pipeline.connect(
            "router.application/pdf", "pdf_converter.sources"
        )
        self.indexing_pipeline.connect("router.text/csv", "csv_converter.sources")
        self.indexing_pipeline.connect("text_converter.documents", "joiner.documents")
        self.indexing_pipeline.connect("html_converter.documents", "joiner.documents")
        self.indexing_pipeline.connect(
            "markdown_converter.documents", "joiner.documents"
        )
        self.indexing_pipeline.connect("pdf_converter.documents", "joiner.documents")
        self.indexing_pipeline.connect("csv_converter.documents", "joiner.documents")

        self.indexing_pipeline.connect("joiner.documents", "cleaner.documents")
        self.indexing_pipeline.connect("cleaner.documents", "splitter.documents")
        self.indexing_pipeline.connect("splitter.documents", "embedder.documents")
        self.indexing_pipeline.connect("embedder.documents", "writer.documents")

        logger.info("Indexing pipeline built successfully")

    def _build_retrieval_pipeline(self):
        """Build the hybrid document retrieval pipeline."""
        logger.info("Building retrieval pipeline...")
        self.retrieval_pipeline = Pipeline()

        # Text embedder for query
        text_embedder = SentenceTransformersTextEmbedder(model=config.EMBEDDING_MODEL)
        text_embedder.warm_up()

        # Embedding retriever (semantic)
        embedding_retriever = InMemoryEmbeddingRetriever(
            document_store=self.document_store, top_k=config.RAG_TOP_K
        )

        # BM25 retriever (keyword-based)
        bm25_retriever = InMemoryBM25Retriever(
            document_store=self.document_store, top_k=config.RAG_TOP_K
        )

        # Document joiner for hybrid results
        doc_joiner = DocumentJoiner(join_mode="reciprocal_rank_fusion")

        self.retrieval_pipeline.add_component("text_embedder", text_embedder)
        self.retrieval_pipeline.add_component(
            "embedding_retriever", embedding_retriever
        )
        self.retrieval_pipeline.add_component("bm25_retriever", bm25_retriever)
        self.retrieval_pipeline.add_component("doc_joiner", doc_joiner)
        self.retrieval_pipeline.add_component(
            "builder",
            PromptBuilder(
                template="""
        Supporting documents:
        {%- if documents|length > 0 %}
        {%- for doc in documents %}
        Document [{{ loop.index }}]:
        {{ doc.content }}
        {% endfor -%}
        {%- else %}
        No relevant documents found.
        {% endif %}
        """,
                required_variables="*",
            ),
        )

        self.retrieval_pipeline.connect("text_embedder", "embedding_retriever")
        self.retrieval_pipeline.connect("embedding_retriever", "doc_joiner")
        self.retrieval_pipeline.connect("bm25_retriever", "doc_joiner")
        self.retrieval_pipeline.connect("doc_joiner", "builder.documents")

        logger.info("Retrieval pipeline built successfully")

    def _build_rag_pipeline(self):
        """Build the complete RAG pipeline with chat history and Gemini generator."""
        logger.info("Building RAG pipeline with conversational support...")

        # Build pipeline
        self.rag_pipeline = Pipeline()

        # Create retrieval tool
        retrieval_tool = PipelineTool(
            pipeline=self.retrieval_pipeline,
            name="retrieval_tool",
            description="A tool for fetching information from the knowledge base.",
            input_mapping={"query": ["text_embedder.text", "bm25_retriever.query"]},
            output_mapping={"builder.prompt": "retrieval_output"},
        )

        # Create agent with retrieval tool
        self.rag_pipeline.add_component(
            "agent",
            Agent(
                system_prompt="""You are a helpful AI assistant that answers users' questions based on the knowledge base.
When users ask questions, use the `retrieval_tool` to fetch supporting documents from the knowledge base.
Provide accurate, concise answers based on the retrieved information.
If the information is not in the knowledge base, clearly state that you don't have that information.
Stay helpful and professional in your responses.""",
                chat_generator=self.chat_generator,
                tools=[retrieval_tool],
                streaming_callback=self.streaming_chunk,
            ),
        )

        # Components for chat history storage and retrieval
        self.rag_pipeline.add_component(
            "message_retriever", ChatMessageRetriever(self.chat_store)
        )
        self.rag_pipeline.add_component(
            "message_writer", ChatMessageWriter(self.chat_store)
        )

        # Connections for the pipeline
        self.rag_pipeline.connect("message_retriever.messages", "agent.messages")
        self.rag_pipeline.connect("agent.messages", "message_writer")

        logger.info("RAG pipeline built successfully")

    def _index_documents(self, kb_path: Path) -> Dict[str, Any]:
        """
        Index all documents in the knowledge base directory.

        Args:
            kb_path: Path to knowledge base directory

        Returns:
            Statistics about indexed documents
        """
        logger.info(f"Indexing documents from: {kb_path}")

        # Supported file extensions
        supported_extensions = {
            ".txt", ".md", ".html", ".htm", ".pdf", ".csv"
        }

        # Collect all files
        files_to_index = []
        for ext in supported_extensions:
            files_to_index.extend(kb_path.rglob(f"*{ext}"))

        logger.info(f"Found {len(files_to_index)} files to index")

        if not files_to_index:
            logger.warning("No supported files found in directory")
            return {
                "total_files": 0,
                "indexed_files": 0,
                "failed_files": 0,
                "total_chunks": 0,
            }

        # Index files
        indexed_count = 0
        failed_count = 0
        failed_files = []

        for file_path in files_to_index:
            try:
                logger.debug(f"Indexing: {file_path}")

                # Run indexing pipeline
                result = self.indexing_pipeline.run(
                    {"router": {"sources": [file_path]}}
                )

                indexed_count += 1

            except Exception as e:
                logger.error(f"Failed to index {file_path}: {e}")
                failed_count += 1
                failed_files.append(str(file_path))

        # Get document count
        total_chunks = self.document_store.count_documents()

        stats = {
            "total_files": len(files_to_index),
            "indexed_files": indexed_count,
            "failed_files": failed_count,
            "failed_file_list": failed_files if failed_files else None,
            "total_chunks": total_chunks,
            "timestamp": datetime.now().isoformat(),
        }

        logger.info(f"Indexing complete: {stats}")
        return stats

    def query(
        self, llm_model: str, query: str, session_id: str = "default"
    ) -> Dict[str, Any]:
        """
        Query the knowledge base with conversational context.

        Args:
            llm_model: LLM Model Name
            query: User query string
            session_id: Session ID for chat history management

        Returns:
            Dictionary containing response and metadata

        Raises:
            RuntimeError: If RAG system is not initialized
        """
        if not self.is_initialized:
            raise RuntimeError("RAG system not initialized. Call initialize() first.")

        # Update model if changed
        if llm_model and (llm_model != self.llm_model):
            self.llm_model = llm_model
            self.chat_generator = GoogleGenAIChatGenerator(
                api_key=Secret.from_token(config.GEMINI_API_KEY),
                model=self.llm_model
            )
            self._build_rag_pipeline()
            logger.info(f"RAG System now using: {self.llm_model}")

        try:
            logger.info(f"Processing query: {query[:100]}...")

            # Reset response accumulator
            self.current_response = ""

            # Create chat history ID
            txt_chat_history_id = f"{session_id}.{self.chat_history_id}"

            # Run RAG pipeline
            result = self.rag_pipeline.run(
                data={
                    "message_retriever": {
                        "current_messages": [ChatMessage.from_user(query)],
                        "chat_history_id": txt_chat_history_id,
                    },
                    "message_writer": {"chat_history_id": txt_chat_history_id},
                }
            )

            # Extract the response from the result
            response_text = self.current_response

            # Alternative: extract from result messages if available
            if result and "agent" in result and "messages" in result["agent"]:
                messages = result["agent"]["messages"]
                for msg in messages:
                    if hasattr(msg, 'role') and msg.role.value == 'assistant':
                        if hasattr(msg, 'content'):
                            response_text = msg.content
                            break

            # Only increment chat history on successful completion
            self.chat_history_id += 1

            logger.info(f"Query completed successfully. Response length: {len(response_text)}")

            return {
                "status": "success",
                "response": response_text,
                "error": None
            }

        except Exception as e:
            logger.error(f"Query failed: {e}", exc_info=True)
            return {
                "status": "failed",
                "response": None,
                "error": str(e)
            }

    def streaming_chunk(self, chunk: StreamingChunk):
        """
        Handle streaming chunks from the LLM.
        
        Args:
            chunk: StreamingChunk from Haystack
        """
        # Accumulate response
        self.current_response += chunk.content

        # Call the external streaming callback
        self.streaming_callback(chunk.content, chunk.start, chunk.finish_reason)

    def reset(self):
        """Reset the RAG system, clearing all documents and history."""
        logger.info("Resetting RAG system...")

        # Clear document store
        self.document_store = InMemoryDocumentStore()

        # Clear chat history
        self.chat_store = InMemoryChatMessageStore()
        self.chat_history_id = 0

        # Clear response accumulator
        self.current_response = ""

        # Reset pipelines
        self.indexing_pipeline = None
        self.retrieval_pipeline = None
        self.rag_pipeline = None

        # Reset initialization flag
        self.is_initialized = False

        logger.info("RAG system reset complete")

    def get_stats(self) -> Dict[str, Any]:
        """
        Get current RAG system statistics.

        Returns:
            Dictionary with system statistics
        """
        return {
            "is_initialized": self.is_initialized,
            "total_documents": self.document_store.count_documents(),
            "llm_model": self.llm_model,
            "embedding_model": config.EMBEDDING_MODEL,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "top_k": config.RAG_TOP_K,
        }

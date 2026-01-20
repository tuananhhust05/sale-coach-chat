# Sale Coach Chat - System Architecture

## Overview

Sale Coach Chat is a Retrieval-Augmented Generation (RAG) chatbot system that enables intelligent conversations based on uploaded documents. The system combines vector search, large language models, and a modern web interface to provide contextual responses.

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend Layer                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  Chat UI     │  │ Documents UI │  │  Static      │     │
│  │  (HTML/JS)   │  │  (HTML/JS)   │  │  Assets      │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ HTTP/SSE
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Application                       │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  API Endpoints                                        │  │
│  │  - /api/chat/stream (SSE)                            │  │
│  │  - /api/chat (REST)                                  │  │
│  │  - /api/conversations                                │  │
│  │  - /api/upload                                       │  │
│  │  - /api/documents                                    │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│   MongoDB     │   │   Qdrant     │   │   Groq API   │
│  (Metadata)   │   │  (Vectors)   │   │    (LLM)    │
└──────────────┘   └──────────────┘   └──────────────┘
```

## Core Components

### 1. Frontend Layer

#### 1.1 Chat Interface (`templates/index.html`, `static/js/chat.js`)
- **Technology**: Vanilla JavaScript, HTML5, CSS3
- **Features**:
  - Real-time streaming chat interface
  - Conversation management (create, load, delete)
  - ChatGPT-like UI with dark/light theme support
  - Message formatting with markdown support
  - Auto-scroll and responsive design

#### 1.2 Documents Management (`templates/documents.html`, `static/js/documents.js`)
- **Features**:
  - Document upload interface
  - Document list with metadata
  - Document deletion
  - Apple-inspired design

#### 1.3 Styling (`static/css/style.css`)
- Modern, minimalist design
- Dark theme by default (ChatGPT-style)
- Responsive layout
- Smooth animations and transitions

### 2. Backend Layer

#### 2.1 FastAPI Application (`main.py`)

**Key Features**:
- RESTful API endpoints
- Server-Sent Events (SSE) for streaming responses
- CORS middleware for cross-origin requests
- Auto-dependency installation on startup
- Jinja2 templating for HTML rendering

**API Endpoints**:

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Chat interface page |
| GET | `/documents` | Documents management page |
| GET | `/health` | Health check endpoint |
| POST | `/api/conversations` | Create new conversation |
| GET | `/api/conversations/{user_id}` | Get user conversations |
| GET | `/api/conversations/{user_id}/{conversation_id}` | Get conversation details |
| DELETE | `/api/conversations/{user_id}/{conversation_id}` | Delete conversation |
| POST | `/api/chat/stream` | Streaming chat with RAG |
| POST | `/api/chat` | Non-streaming chat with RAG |
| POST | `/api/upload` | Upload and vectorize document |
| GET | `/api/documents` | Get all documents (shared) |
| DELETE | `/api/documents/{document_id}` | Delete document and vectors |

#### 2.2 LLM Client (`llm_client.py`)

**GroqLLM Class**:
- **Purpose**: Interface with Groq API for LLM operations
- **Methods**:
  - `generate_response()`: Generate non-streaming response
  - `generate_response_stream()`: Generate streaming response
  - `generate_title()`: Generate conversation title from first message
- **Configuration**: Uses Groq API with configurable model (default: `llama-3.3-70b-versatile`)

#### 2.3 Vectorizer (`vectorizer.py`)

**Vectorizer Class**:
- **Model**: `all-MiniLM-L6-v2` (Sentence Transformers)
- **Vector Dimension**: 384
- **Methods**:
  - `encode()`: Encode list of texts to vectors
  - `encode_single()`: Encode single text to vector
- **Purpose**: Convert text into numerical vectors for semantic search

#### 2.4 Document Processor (`document_processor.py`)

**DocumentProcessor Class**:
- **Supported Formats**: PDF, DOCX, TXT
- **Chunking Strategy**:
  - Chunk size: 500 characters (default)
  - Overlap: 50 characters (default)
  - Sentence-aware chunking
- **Methods**:
  - `extract_text()`: Extract text from various file formats
  - `chunk_text()`: Split text into overlapping chunks

### 3. Data Layer

#### 3.1 MongoDB (`database.py` - MongoDB Class)

**Collections**:

1. **conversations**
   - `conversation_id` (UUID)
   - `user_id` (String)
   - `messages` (Array of message objects)
   - `title` (String, generated by LLM)
   - `created_at` (DateTime)
   - `updated_at` (DateTime)

2. **documents**
   - `document_id` (UUID)
   - `filename` (String)
   - `uploaded_at` (DateTime)
   - **Note**: Documents are shared across all users (no `user_id`)

**Key Methods**:
- `create_conversation()`: Create new conversation
- `get_conversation()`: Retrieve conversation by ID
- `get_user_conversations()`: Get all conversations for a user
- `add_message()`: Add message to conversation
- `update_conversation_title()`: Update conversation title
- `delete_conversation()`: Delete conversation
- `save_document_metadata()`: Save document metadata

#### 3.2 Qdrant Vector Database (`database.py` - QdrantDB Class)

**Collection**: `documents`
- **Vector Size**: 384 dimensions
- **Distance Metric**: Cosine similarity
- **Metadata Stored**:
  - `document_id`
  - `filename`
  - `chunk_index`
  - `total_chunks`
  - `text` (original chunk text)

**Key Methods**:
- `add_vectors()`: Store document chunks as vectors
- `search()`: Semantic search for relevant chunks
- `delete_document_vectors()`: Delete all vectors for a document

### 4. Configuration (`config.py`)

**Settings Class**:
- MongoDB connection URL and database name
- Qdrant connection URL and collection name
- Groq API configuration (API key, base URL, model)
- Application host and port
- Environment variable support via `.env` file

## Data Flow

### Chat Flow (RAG Pipeline)

```
1. User sends message
   │
   ▼
2. Save user message to MongoDB
   │
   ▼
3. Generate conversation title (if first message)
   │
   ▼
4. Vectorize user query (Sentence Transformers)
   │
   ▼
5. Search Qdrant for similar chunks (semantic search)
   │
   ▼
6. Build context from top-k results
   │
   ▼
7. Retrieve conversation history from MongoDB
   │
   ▼
8. Send to Groq LLM with context and history
   │
   ▼
9. Stream response chunks to frontend (SSE)
   │
   ▼
10. Save assistant response to MongoDB
```

### Document Upload Flow

```
1. User uploads document (PDF/DOCX/TXT)
   │
   ▼
2. Extract text from document
   │
   ▼
3. Chunk text into overlapping segments
   │
   ▼
4. Vectorize all chunks (Sentence Transformers)
   │
   ▼
5. Store vectors in Qdrant with metadata
   │
   ▼
6. Save document metadata in MongoDB
```

## Key Design Decisions

### 1. Shared Knowledge Base
- **Decision**: Documents are shared across all users
- **Rationale**: Creates a unified knowledge base accessible to everyone
- **Implementation**: No `user_id` in document metadata or Qdrant vectors

### 2. Streaming Responses
- **Decision**: Use Server-Sent Events (SSE) for real-time streaming
- **Rationale**: Better user experience with immediate feedback
- **Implementation**: `/api/chat/stream` endpoint with chunk-by-chunk delivery

### 3. Conversation Title Generation
- **Decision**: Use LLM to generate titles from first message
- **Rationale**: More meaningful conversation titles than truncated messages
- **Implementation**: Separate LLM call with optimized prompt for title generation

### 4. Vector Search Strategy
- **Decision**: Semantic search with cosine similarity
- **Rationale**: Better context retrieval than keyword matching
- **Implementation**: Qdrant with 384-dimensional vectors from `all-MiniLM-L6-v2`

### 5. Chunking Strategy
- **Decision**: Sentence-aware chunking with overlap
- **Rationale**: Preserves context across chunk boundaries
- **Implementation**: 500-character chunks with 50-character overlap

## Technology Stack

### Backend
- **Framework**: FastAPI 0.104.1
- **ASGI Server**: Uvicorn
- **Database**: MongoDB (via PyMongo)
- **Vector Database**: Qdrant
- **LLM Provider**: Groq API
- **Vectorization**: Sentence Transformers (`all-MiniLM-L6-v2`)
- **Document Processing**: PyPDF2, python-docx

### Frontend
- **Framework**: Vanilla JavaScript
- **Styling**: Custom CSS (ChatGPT-inspired)
- **Icons**: Bootstrap Icons
- **Communication**: Fetch API, Server-Sent Events

### Infrastructure
- **Containerization**: Docker, Docker Compose
- **Configuration**: Environment variables via `.env`

## Security Considerations

1. **XSS Prevention**: HTML escaping in `formatMessageContent()`
2. **CORS**: Configured for development (should be restricted in production)
3. **Input Validation**: File type and size validation for uploads
4. **User Isolation**: Conversations are user-specific (MongoDB filtering)

## Scalability Considerations

### Current Limitations
- Single instance deployment
- In-memory vectorizer model loading
- No caching layer
- No rate limiting

### Potential Improvements
1. **Horizontal Scaling**: Add load balancer, multiple FastAPI instances
2. **Caching**: Redis for frequently accessed conversations
3. **Model Optimization**: Use GPU for vectorization, batch processing
4. **Rate Limiting**: Implement per-user rate limits
5. **Monitoring**: Add logging, metrics, and health checks
6. **Database Optimization**: Indexes on MongoDB collections

## Deployment

### Docker Compose Setup
- MongoDB service
- Qdrant service
- Application service
- Network configuration

### Environment Variables
- `GROQ_API_KEY`: Groq API key
- `MONGODB_URL`: MongoDB connection string
- `QDRANT_URL`: Qdrant connection string
- `APP_HOST`: Application host (default: 0.0.0.0)
- `APP_PORT`: Application port (default: 8000)

## File Structure

```
rag_chat_bot/
├── main.py                 # FastAPI application
├── config.py              # Configuration management
├── database.py           # MongoDB and Qdrant clients
├── vectorizer.py         # Text vectorization
├── document_processor.py  # Document extraction and chunking
├── llm_client.py         # Groq LLM client
├── migrations.py          # Database migrations
├── requirements.txt      # Python dependencies
├── docker-compose.yml    # Docker services
├── Dockerfile           # Application container
├── templates/           # HTML templates
│   ├── index.html
│   └── documents.html
└── static/              # Static assets
    ├── css/
    │   └── style.css
    └── js/
        ├── chat.js
        ├── documents.js
        └── utils.js
```

## API Request/Response Examples

### Create Conversation
```http
POST /api/conversations?user_id=user123
```

### Stream Chat
```http
POST /api/chat/stream
Content-Type: application/json

{
  "user_id": "user123",
  "message": "What is the main topic?",
  "conversation_id": "optional-conversation-id"
}
```

**Response** (SSE):
```
data: {"conversation_id": "abc-123"}
data: {"title": "Main Topic Discussion"}
data: {"chunk": "The main topic"}
data: {"chunk": " is about"}
data: {"done": true}
```

### Upload Document
```http
POST /api/upload
Content-Type: multipart/form-data

file: <binary>
```

## Performance Characteristics

- **Vector Search**: ~10-50ms (depends on collection size)
- **LLM Response**: ~500-2000ms (depends on model and response length)
- **Document Processing**: ~100-500ms per page (depends on document size)
- **Vectorization**: ~10-50ms per chunk (CPU-bound)

## Future Enhancements

1. **Multi-modal Support**: Image and table extraction from documents
2. **Advanced Chunking**: Hierarchical chunking, metadata-aware chunking
3. **Hybrid Search**: Combine semantic and keyword search
4. **Conversation Analytics**: Track usage, popular queries
5. **User Authentication**: Add proper user management
6. **Document Versioning**: Track document updates
7. **Export/Import**: Conversation export, document backup

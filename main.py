from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, StreamingResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape
import json
from pydantic import BaseModel
from typing import List, Optional
import uuid
import logging
from datetime import datetime

from database import mongodb, qdrant_db
from vectorizer import vectorizer
from document_processor import document_processor
from llm_client import get_groq_llm
from migrations import run_migrations
import os
import subprocess
import sys

# Auto-install requirements on startup
def ensure_requirements_installed():
    """Install all requirements from requirements.txt on startup"""
    requirements_path = os.path.join(os.path.dirname(__file__), "requirements.txt")
    
    print("📦 Installing dependencies from requirements.txt...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-r", requirements_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        print("✅ Dependencies installed successfully from requirements.txt")
    except Exception as e:
        print(f"⚠️ Warning: Failed to install requirements: {e}")
        print(f"⚠️ Please run manually: pip install -r {requirements_path}")

# Install requirements on startup
ensure_requirements_installed()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="RAG Chat Bot API", version="1.0.0")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
jinja_env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "xml"])
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Chạy migrations khi app khởi động"""
    logger.info("🚀 Application starting up...")
    try:
        run_migrations()
        logger.info("✅ Application started successfully!")
    except Exception as e:
        logger.error(f"❌ Failed to start application: {str(e)}")
        # Không raise exception để app vẫn có thể start, nhưng log lỗi
        # Nếu muốn app không start khi migration fail, uncomment dòng dưới:
        # raise


# Request/Response Models
class ChatRequest(BaseModel):
    user_id: str
    message: str
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    conversation_id: str
    response: str
    message_id: Optional[str] = None


class ConversationResponse(BaseModel):
    conversation_id: str
    user_id: str
    created_at: str
    updated_at: str
    message_count: int
    title: Optional[str] = None


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    chunks_count: int
    message: str


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """Trang chat chính"""
    template = jinja_env.get_template("index.html")
    return HTMLResponse(content=template.render())


@app.get("/documents", response_class=HTMLResponse)
async def documents_page(request: Request):
    """Trang quản lý documents"""
    template = jinja_env.get_template("documents.html")
    return HTMLResponse(content=template.render())


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.post("/api/conversations", response_model=ConversationResponse)
async def create_conversation(user_id: str):
    """Tạo cuộc trò chuyện mới cho user"""
    try:
        conversation_id = mongodb.create_conversation(user_id)
        conversation = mongodb.get_conversation(conversation_id)
        
        return ConversationResponse(
            conversation_id=conversation_id,
            user_id=user_id,
            created_at=conversation["created_at"].isoformat(),
            updated_at=conversation["updated_at"].isoformat(),
            message_count=0
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating conversation: {str(e)}")


@app.get("/api/conversations/{user_id}", response_model=List[ConversationResponse])
async def get_user_conversations(user_id: str):
    """Lấy tất cả cuộc trò chuyện của user"""
    try:
        conversations = mongodb.get_user_conversations(user_id)
        
        result = []
        for conv in conversations:
            # Include messages for frontend
            messages = conv.get("messages", [])
            conv_response = {
                "conversation_id": conv["conversation_id"],
                "user_id": conv["user_id"],
                "created_at": conv["created_at"].isoformat(),
                "updated_at": conv["updated_at"].isoformat(),
                "message_count": len(messages),
                "title": conv.get("title"),
                "messages": [
                    {
                        "role": msg["role"],
                        "content": msg["content"],
                        "created_at": msg.get("timestamp", conv["created_at"]).isoformat()
                    }
                    for msg in messages
                ]
            }
            result.append(conv_response)
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting conversations: {str(e)}")


@app.get("/api/conversations/{user_id}/{conversation_id}")
async def get_conversation(user_id: str, conversation_id: str):
    """Lấy chi tiết một cuộc trò chuyện"""
    try:
        conversation = mongodb.get_conversation(conversation_id)
        if not conversation or conversation["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        messages = conversation.get("messages", [])
        return {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "created_at": conversation["created_at"].isoformat(),
            "updated_at": conversation["updated_at"].isoformat(),
            "messages": [
                {
                    "role": msg["role"],
                    "content": msg["content"],
                    "created_at": msg.get("timestamp", conversation["created_at"]).isoformat()
                }
                for msg in messages
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting conversation: {str(e)}")


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """Streaming API chat with RAG"""
    async def generate():
        try:
            # Create or get conversation
            is_new_conversation = False
            if request.conversation_id:
                conversation = mongodb.get_conversation(request.conversation_id)
                if not conversation:
                    yield f"data: {json.dumps({'error': 'Conversation not found'})}\n\n"
                    return
                conversation_id = request.conversation_id
                # Check if this is the first message (no messages yet)
                messages = conversation.get("messages", [])
                is_first_message = len(messages) == 0
            else:
                conversation_id = mongodb.create_conversation(request.user_id)
                is_new_conversation = True
                is_first_message = True
                yield f"data: {json.dumps({'conversation_id': conversation_id})}\n\n"
            
            # Save user message
            mongodb.add_message(conversation_id, "user", request.message)
            
            # Generate title if this is the first message
            if is_first_message:
                try:
                    groq = get_groq_llm()
                    title = groq.generate_title(request.message)
                    mongodb.update_conversation_title(conversation_id, title)
                    yield f"data: {json.dumps({'title': title})}\n\n"
                except Exception as e:
                    logger.warning(f"Failed to generate title: {str(e)}")
                    # Fallback to truncated message
                    title = request.message[:60] if len(request.message) > 60 else request.message
                    mongodb.update_conversation_title(conversation_id, title)
            
            # Vectorize query
            query_vector = vectorizer.encode_single(request.message)
            
            # Search context from Qdrant (shared across all users)
            search_results = qdrant_db.search(query_vector, limit=5)
            
            # Create context from search results
            context = "\n\n".join([
                f"[{i+1}] {result['text']}" 
                for i, result in enumerate(search_results)
                if result['score'] > 0.5
            ])
            
            # Get conversation history from MongoDB
            recent_messages = mongodb.get_messages(conversation_id, limit=10)
            chat_history = [
                {"role": msg["role"], "content": msg["content"]}
                for msg in recent_messages[:-1]  # Exclude last message (current user message)
            ]
            
            # Add current message to history
            chat_history.append({"role": "user", "content": request.message})
            
            # Stream response from Groq LLM
            if 'groq' not in locals():
                groq = get_groq_llm()
            full_response = ""
            
            for chunk in groq.generate_response_stream(chat_history, context):
                full_response += chunk
                yield f"data: {json.dumps({'chunk': chunk})}\n\n"
            
            # Save assistant response
            mongodb.add_message(conversation_id, "assistant", full_response)
            yield f"data: {json.dumps({'done': True, 'conversation_id': conversation_id})}\n\n"
            
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Non-streaming API chat with RAG (for compatibility)"""
    try:
        # Create or get conversation
        if request.conversation_id:
            conversation = mongodb.get_conversation(request.conversation_id)
            if not conversation:
                raise HTTPException(status_code=404, detail="Conversation not found")
            conversation_id = request.conversation_id
            messages = conversation.get("messages", [])
            is_first_message = len(messages) == 0
        else:
            conversation_id = mongodb.create_conversation(request.user_id)
            is_first_message = True
        
        # Save user message
        mongodb.add_message(conversation_id, "user", request.message)
        
        # Generate title if this is the first message
        if is_first_message:
            try:
                groq = get_groq_llm()
                title = groq.generate_title(request.message)
                mongodb.update_conversation_title(conversation_id, title)
            except Exception as e:
                logger.warning(f"Failed to generate title: {str(e)}")
                # Fallback to truncated message
                title = request.message[:60] if len(request.message) > 60 else request.message
                mongodb.update_conversation_title(conversation_id, title)
        
        # Vectorize query
        query_vector = vectorizer.encode_single(request.message)
        
        # Search context from Qdrant (shared across all users)
        search_results = qdrant_db.search(query_vector, limit=5)
        
        # Create context from search results
        context = "\n\n".join([
            f"[{i+1}] {result['text']}" 
            for i, result in enumerate(search_results)
            if result['score'] > 0.5
        ])
        
        # Get conversation history from MongoDB
        recent_messages = mongodb.get_messages(conversation_id, limit=10)
        chat_history = [
            {"role": msg["role"], "content": msg["content"]}
            for msg in recent_messages[:-1]
        ]
        
        # Add current message to history
        chat_history.append({"role": "user", "content": request.message})
        
        # Call Groq LLM
        groq = get_groq_llm()
        response_text = groq.generate_response(chat_history, context)
        
        # Save assistant response
        mongodb.add_message(conversation_id, "assistant", response_text)
        
        return ChatResponse(
            conversation_id=conversation_id,
            response=response_text
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in chat: {str(e)}")


@app.post("/api/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Form(...)
):
    """Upload document và vector hóa để sử dụng trong RAG"""
    try:
        # Đọc file content
        file_content = await file.read()
        
        # Trích xuất text
        text = document_processor.extract_text(file_content, file.filename)
        
        # Chia thành chunks
        chunks = document_processor.chunk_text(text)
        
        if not chunks:
            raise HTTPException(status_code=400, detail="No text extracted from document")
        
        # Vector hóa chunks
        vectors = vectorizer.encode(chunks)
        
        # Tạo document ID
        doc_id = str(uuid.uuid4())
        
        # Lưu metadata vào MongoDB
        mongodb.save_document_metadata(doc_id, file.filename, user_id)
        
        # Tạo metadata cho mỗi chunk
        metadata_list = [
            {
                "document_id": doc_id,
                "filename": file.filename,
                "user_id": user_id,
                "chunk_index": i,
                "total_chunks": len(chunks)
            }
            for i in range(len(chunks))
        ]
        
        # Lưu vectors vào Qdrant
        qdrant_db.add_vectors(vectors, chunks, metadata_list)
        
        return UploadResponse(
            document_id=doc_id,
            filename=file.filename,
            chunks_count=len(chunks),
            message=f"Document uploaded and vectorized successfully. {len(chunks)} chunks created."
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading document: {str(e)}")


@app.get("/api/documents/{user_id}")
async def get_user_documents(user_id: str):
    """Lấy danh sách documents của user"""
    try:
        documents = list(mongodb.documents.find({"user_id": user_id}).sort("uploaded_at", -1))
        
        return [
            {
                "document_id": doc["document_id"],
                "filename": doc["filename"],
                "uploaded_at": doc["uploaded_at"].isoformat()
            }
            for doc in documents
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting documents: {str(e)}")


@app.delete("/api/conversations/{user_id}/{conversation_id}")
async def delete_conversation(user_id: str, conversation_id: str):
    """Xóa cuộc trò chuyện"""
    try:
        deleted = mongodb.delete_conversation(conversation_id, user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return {"message": "Conversation deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting conversation: {str(e)}")


@app.delete("/api/documents/{user_id}/{document_id}")
async def delete_document(user_id: str, document_id: str):
    """Xóa document và tất cả vectors liên quan"""
    try:
        # Kiểm tra document có tồn tại và thuộc về user không
        doc = mongodb.documents.find_one({
            "document_id": document_id,
            "user_id": user_id
        })
        
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Xóa vectors từ Qdrant
        deleted_count = qdrant_db.delete_document_vectors(document_id)
        
        # Xóa metadata từ MongoDB
        mongodb.documents.delete_one({"document_id": document_id})
        
        return {
            "message": "Document deleted successfully",
            "vectors_deleted": deleted_count
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting document: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    from config import settings
    uvicorn.run(app, host=settings.app_host, port=settings.app_port)

# RAG Chat Bot

Hệ thống RAG (Retrieval-Augmented Generation) Chat Bot sử dụng Qdrant, MongoDB và Groq LLM.

## Tính năng

- ✅ Quản lý cuộc trò chuyện (MongoDB)
- ✅ Vector hóa documents (Sentence Transformers)
- ✅ Tìm kiếm context (Qdrant)
- ✅ Chat với Groq LLM
- ✅ Upload và xử lý documents (PDF, DOCX, TXT)

## Cấu trúc

- `main.py`: FastAPI application với các endpoints
- `database.py`: MongoDB và Qdrant connections
- `vectorizer.py`: Vector hóa text sử dụng Sentence Transformers
- `document_processor.py`: Xử lý và chia nhỏ documents
- `llm_client.py`: Client cho Groq LLM
- `config.py`: Cấu hình ứng dụng

## Cài đặt và chạy

### 1. Tạo file .env

Copy `.env.example` thành `.env` và điền thông tin:

```bash
cp .env.example .env
```

Cập nhật `GROQ_API_KEY` trong file `.env`.

### 2. Chạy với Docker Compose

```bash
docker-compose up --build
```

### 3. Hoặc chạy thủ công

```bash
# Cài đặt dependencies
pip install -r requirements.txt

# Chạy MongoDB và Qdrant (hoặc dùng docker-compose chỉ cho 2 services này)
docker-compose up mongodb qdrant

# Chạy ứng dụng
python main.py
```

## API Endpoints

### 1. Tạo cuộc trò chuyện

```bash
POST /api/conversations?user_id=user123
```

### 2. Lấy danh sách cuộc trò chuyện

```bash
GET /api/conversations/{user_id}
```

### 3. Chat

```bash
POST /api/chat
Content-Type: application/json

{
  "user_id": "user123",
  "message": "Xin chào, bạn có thể giúp tôi không?",
  "conversation_id": "optional-conversation-id"
}
```

### 4. Upload Document

```bash
POST /api/upload
Content-Type: multipart/form-data

file: <file>
user_id: user123
```

### 5. Lấy danh sách documents

```bash
GET /api/documents/{user_id}
```

## Ví dụ sử dụng

### Upload document

```bash
curl -X POST "http://localhost:8000/api/upload" \
  -F "file=@document.pdf" \
  -F "user_id=user123"
```

### Chat

```bash
curl -X POST "http://localhost:8000/api/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "message": "Tóm tắt nội dung document vừa upload"
  }'
```

## Lưu ý

- Cần có Groq API key để sử dụng LLM
- Model vector hóa: `all-MiniLM-L6-v2` (384 dimensions)
- Documents được chia thành chunks 500 ký tự với overlap 50 ký tự
- Chỉ lấy context có độ tương đồng > 0.5 trong search

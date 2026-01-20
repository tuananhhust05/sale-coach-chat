from pymongo import MongoClient
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import List, Dict, Any
import uuid
from config import settings


class MongoDB:
    def __init__(self):
        self.client = MongoClient(settings.mongodb_url)
        self.db = self.client[settings.mongodb_db_name]
        self.conversations = self.db.conversations
        self.documents = self.db.documents
    
    def create_conversation(self, user_id: str) -> str:
        """Tạo cuộc trò chuyện mới cho user"""
        conversation_id = str(uuid.uuid4())
        conversation = {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "messages": [],
            "title": None,
            "created_at": None,
            "updated_at": None
        }
        from datetime import datetime
        conversation["created_at"] = datetime.utcnow()
        conversation["updated_at"] = datetime.utcnow()
        
        self.conversations.insert_one(conversation)
        return conversation_id
    
    def update_conversation_title(self, conversation_id: str, title: str):
        """Cập nhật title cho cuộc trò chuyện"""
        from datetime import datetime
        self.conversations.update_one(
            {"conversation_id": conversation_id},
            {
                "$set": {
                    "title": title,
                    "updated_at": datetime.utcnow()
                }
            }
        )
    
    def get_conversation(self, conversation_id: str) -> Dict[str, Any]:
        """Lấy thông tin cuộc trò chuyện"""
        return self.conversations.find_one({"conversation_id": conversation_id})
    
    def get_user_conversations(self, user_id: str) -> List[Dict[str, Any]]:
        """Lấy tất cả cuộc trò chuyện của user"""
        return list(self.conversations.find({"user_id": user_id}).sort("updated_at", -1))
    
    def add_message(self, conversation_id: str, role: str, content: str):
        """Thêm message vào cuộc trò chuyện"""
        from datetime import datetime
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow()
        }
        self.conversations.update_one(
            {"conversation_id": conversation_id},
            {
                "$push": {"messages": message},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )
    
    def get_messages(self, conversation_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Lấy các message gần nhất của cuộc trò chuyện"""
        conversation = self.get_conversation(conversation_id)
        if conversation and "messages" in conversation:
            return conversation["messages"][-limit:]
        return []
    
    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        """Xóa cuộc trò chuyện"""
        result = self.conversations.delete_one({
            "conversation_id": conversation_id,
            "user_id": user_id
        })
        return result.deleted_count > 0
    
    def save_document_metadata(self, doc_id: str, filename: str, user_id: str):
        """Lưu metadata của document"""
        from datetime import datetime
        doc_metadata = {
            "document_id": doc_id,
            "filename": filename,
            "user_id": user_id,
            "uploaded_at": datetime.utcnow()
        }
        self.documents.insert_one(doc_metadata)


class QdrantDB:
    def __init__(self):
        self.client = QdrantClient(url=settings.qdrant_url)
        self.collection_name = settings.qdrant_collection_name
        self._ensure_collection()
    
    def _ensure_collection(self):
        """Đảm bảo collection tồn tại"""
        # Migrations sẽ được chạy trong startup event
        # Method này giữ lại để đảm bảo collection tồn tại nếu migrations chưa chạy
        try:
            collections = self.client.get_collections().collections
            collection_names = [col.name for col in collections]
            
            if self.collection_name not in collection_names:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=384,  # sentence-transformers all-MiniLM-L6-v2
                        distance=Distance.COSINE
                    )
                )
        except Exception:
            # Nếu có lỗi, migrations sẽ xử lý
            pass
    
    def add_vectors(self, vectors: List[List[float]], texts: List[str], 
                   metadata: List[Dict[str, Any]]):
        """Thêm vectors vào Qdrant"""
        points = []
        for i, (vector, text, meta) in enumerate(zip(vectors, texts, metadata)):
            points.append(
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={
                        "text": text,
                        **meta
                    }
                )
            )
        
        self.client.upsert(
            collection_name=self.collection_name,
            points=points
        )
    
    def search(self, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        """Tìm kiếm vectors tương tự"""
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=limit
        )
        
        return [
            {
                "score": result.score,
                "text": result.payload.get("text", ""),
                "metadata": {k: v for k, v in result.payload.items() if k != "text"}
            }
            for result in results
        ]
    
    def delete_document_vectors(self, document_id: str) -> int:
        """Xóa tất cả vectors của một document từ Qdrant"""
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        
        # Tìm tất cả points có document_id
        scroll_result = self.client.scroll(
            collection_name=self.collection_name,
            scroll_filter=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id)
                    )
                ]
            ),
            limit=10000  # Lấy tối đa 10000 points
        )
        
        if scroll_result[0]:  # Có points
            point_ids = [point.id for point in scroll_result[0]]
            # Xóa các points
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=point_ids
            )
            return len(point_ids)
        return 0


# Global instances
mongodb = MongoDB()
qdrant_db = QdrantDB()

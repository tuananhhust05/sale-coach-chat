"""
Migration script để setup MongoDB indexes và Qdrant collections
Chạy tự động khi app khởi động
"""
import logging
from pymongo import IndexModel, ASCENDING, DESCENDING
from qdrant_client.models import Distance, VectorParams

from database import mongodb, qdrant_db
from config import settings

logger = logging.getLogger(__name__)


def setup_mongodb_indexes():
    """Setup indexes cho MongoDB collections"""
    try:
        # Indexes cho conversations collection
        conversations_indexes = [
            IndexModel([("conversation_id", ASCENDING)], unique=True),
            IndexModel([("user_id", ASCENDING), ("updated_at", DESCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
        ]
        mongodb.conversations.create_indexes(conversations_indexes)
        logger.info("✅ MongoDB conversations indexes created")
        
        # Indexes cho documents collection
        documents_indexes = [
            IndexModel([("document_id", ASCENDING)], unique=True),
            IndexModel([("user_id", ASCENDING), ("uploaded_at", DESCENDING)]),
            IndexModel([("uploaded_at", DESCENDING)]),
        ]
        mongodb.documents.create_indexes(documents_indexes)
        logger.info("✅ MongoDB documents indexes created")
        
    except Exception as e:
        logger.error(f"❌ Error setting up MongoDB indexes: {str(e)}")
        raise


def setup_qdrant_collection():
    """Setup Qdrant collection nếu chưa tồn tại"""
    try:
        collections = qdrant_db.client.get_collections().collections
        collection_names = [col.name for col in collections]
        
        if settings.qdrant_collection_name not in collection_names:
            qdrant_db.client.create_collection(
                collection_name=settings.qdrant_collection_name,
                vectors_config=VectorParams(
                    size=384,  # sentence-transformers all-MiniLM-L6-v2
                    distance=Distance.COSINE
                )
            )
            logger.info(f"✅ Qdrant collection '{settings.qdrant_collection_name}' created")
        else:
            logger.info(f"✅ Qdrant collection '{settings.qdrant_collection_name}' already exists")
            
    except Exception as e:
        logger.error(f"❌ Error setting up Qdrant collection: {str(e)}")
        raise


def run_migrations():
    """Chạy tất cả migrations"""
    logger.info("🚀 Starting database migrations...")
    
    try:
        # Test MongoDB connection
        mongodb.client.admin.command('ping')
        logger.info("✅ MongoDB connection successful")
        
        # Setup MongoDB indexes
        setup_mongodb_indexes()
        
        # Test Qdrant connection
        qdrant_db.client.get_collections()
        logger.info("✅ Qdrant connection successful")
        
        # Setup Qdrant collection
        setup_qdrant_collection()
        
        logger.info("✅ All migrations completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Migration failed: {str(e)}")
        raise

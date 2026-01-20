from sentence_transformers import SentenceTransformer
from typing import List
import os


class Vectorizer:
    def __init__(self):
        # Sử dụng model nhẹ và nhanh
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
    
    def encode(self, texts: List[str]) -> List[List[float]]:
        """Vector hóa danh sách texts"""
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()
    
    def encode_single(self, text: str) -> List[float]:
        """Vector hóa một text"""
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()


# Global instance
vectorizer = Vectorizer()

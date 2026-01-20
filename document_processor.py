import PyPDF2
from docx import Document
from typing import List, Tuple
import io
import re


class DocumentProcessor:
    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
    
    def extract_text_from_pdf(self, file_content: bytes) -> str:
        """Trích xuất text từ PDF"""
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    
    def extract_text_from_docx(self, file_content: bytes) -> str:
        """Trích xuất text từ DOCX"""
        docx_file = io.BytesIO(file_content)
        doc = Document(docx_file)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text
    
    def extract_text_from_txt(self, file_content: bytes) -> str:
        """Trích xuất text từ TXT"""
        return file_content.decode('utf-8')
    
    def extract_text(self, file_content: bytes, filename: str) -> str:
        """Trích xuất text từ file dựa trên extension"""
        filename_lower = filename.lower()
        
        if filename_lower.endswith('.pdf'):
            return self.extract_text_from_pdf(file_content)
        elif filename_lower.endswith('.docx'):
            return self.extract_text_from_docx(file_content)
        elif filename_lower.endswith('.txt'):
            return self.extract_text_from_txt(file_content)
        else:
            # Thử decode như text
            try:
                return file_content.decode('utf-8')
            except:
                raise ValueError(f"Unsupported file type: {filename}")
    
    def chunk_text(self, text: str) -> List[str]:
        """Chia text thành các chunks"""
        # Làm sạch text
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        # Chia thành sentences
        sentences = re.split(r'[.!?]\s+', text)
        
        chunks = []
        current_chunk = ""
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # Nếu thêm sentence này vượt quá chunk_size
            if len(current_chunk) + len(sentence) + 1 > self.chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    # Giữ lại phần cuối để overlap
                    words = current_chunk.split()
                    overlap_words = words[-self.chunk_overlap//10:] if len(words) > self.chunk_overlap//10 else words
                    current_chunk = ' '.join(overlap_words) + ' ' + sentence
                else:
                    # Nếu sentence quá dài, chia nhỏ hơn
                    if len(sentence) > self.chunk_size:
                        words = sentence.split()
                        temp_chunk = ""
                        for word in words:
                            if len(temp_chunk) + len(word) + 1 > self.chunk_size:
                                if temp_chunk:
                                    chunks.append(temp_chunk.strip())
                                temp_chunk = word
                            else:
                                temp_chunk += ' ' + word if temp_chunk else word
                        if temp_chunk:
                            current_chunk = temp_chunk
                    else:
                        current_chunk = sentence
            else:
                current_chunk += ' ' + sentence if current_chunk else sentence
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks


# Global instance
document_processor = DocumentProcessor()

from openai import OpenAI
from typing import List, Dict
from config import settings
import logging

logger = logging.getLogger(__name__)


class GroqLLM:
    def __init__(self):
        api_key = settings.api_key
        if not api_key:
            raise ValueError("GROQ_API_KEY is not set")
        
        self.client = OpenAI(
            api_key=api_key,
            base_url=settings.base_url
        )
        self.model = settings.model
    
    def generate_response(self, messages: List[Dict[str, str]], 
                         context: str = "") -> str:
        """Generate response from LLM with context"""
        
        # Create system message with context
        system_message = {
            "role": "system",
            "content": "You are an intelligent AI assistant. Please answer questions based on the information provided in the context. If there is no relevant information in the context, please clearly state that you do not have information about that topic."
        }
        
        if context:
            system_message["content"] += f"\n\nContext from documents:\n{context}"
        
        # Prepare messages
        chat_messages = [system_message] + messages
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=chat_messages,
                temperature=0.7,
                max_tokens=2000
            )
            
            return response.choices[0].message.content.strip()
        except Exception as e:
            raise Exception(f"Error calling Groq API: {str(e)}")
    
    def generate_response_stream(self, messages: List[Dict[str, str]], 
                                 context: str = ""):
        """Generate streaming response from LLM with context (sync generator)"""
        
        # Create system message with context
        system_message = {
            "role": "system",
            "content": "You are an intelligent AI assistant. Please answer questions based on the information provided in the context. If there is no relevant information in the context, please clearly state that you do not have information about that topic."
        }
        
        if context:
            system_message["content"] += f"\n\nContext from documents:\n{context}"
        
        # Prepare messages
        chat_messages = [system_message] + messages
        
        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=chat_messages,
                temperature=0.7,
                max_tokens=2000,
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    content = chunk.choices[0].delta.content
                    yield content
        except Exception as e:
            raise Exception(f"Error calling Groq API: {str(e)}")
    
    def generate_title(self, first_message: str) -> str:
        """Generate a short title (max 60 characters) from the first user message"""
        system_message = {
            "role": "system",
            "content": "You are a helpful assistant. Generate a short, concise title (maximum 60 characters) for a conversation based on the first user message. The title should summarize the main topic or question. Return only the title, no quotes or extra text."
        }
        
        user_message = {
            "role": "user",
            "content": f"Generate a title for this conversation: {first_message}"
        }
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[system_message, user_message],
                temperature=0.3,
                max_tokens=30
            )
            
            title = response.choices[0].message.content.strip()
            # Remove quotes if present
            title = title.strip('"').strip("'").strip()
            # Limit to 60 characters
            if len(title) > 60:
                title = title[:57] + "..."
            return title
        except Exception as e:
            # Fallback to truncated message if LLM fails
            logger.warning(f"Failed to generate title: {str(e)}")
            if len(first_message) > 60:
                return first_message[:57] + "..."
            return first_message


# Global instance (sẽ được khởi tạo khi cần)
groq_llm = None

def get_groq_llm():
    global groq_llm
    if groq_llm is None:
        groq_llm = GroqLLM()
    return groq_llm

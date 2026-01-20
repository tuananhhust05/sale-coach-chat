// Chat page functionality

const userId = getUserId();
let currentConversationId = null;
let currentStreamController = null;

// DOM elements
const chatMessages = document.getElementById('chatMessages');
const chatForm = document.getElementById('chatForm');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const newChatBtn = document.getElementById('newChatBtn');
const conversationsList = document.getElementById('conversationsList');
const themeToggle = document.getElementById('themeToggle');
const documentsBtn = document.getElementById('documentsBtn');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadConversations();
    setupEventListeners();
    
    if (themeToggle) {
        themeToggle.addEventListener('click', toggleTheme);
    }
    
    if (documentsBtn) {
        documentsBtn.addEventListener('click', () => {
            window.location.href = '/documents';
        });
    }
    
    // Enable send button when input has text
    messageInput.addEventListener('input', () => {
        sendBtn.disabled = !messageInput.value.trim();
    });
});

function setupEventListeners() {
    // Chat form
    chatForm.addEventListener('submit', handleSendMessage);
    
    // Auto-resize textarea
    messageInput.addEventListener('input', () => {
        messageInput.style.height = 'auto';
        messageInput.style.height = messageInput.scrollHeight + 'px';
    });
    
    // Enter to send (Shift+Enter for new line)
    messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (!sendBtn.disabled) {
                handleSendMessage(e);
            }
        }
    });
    
    // New chat button
    newChatBtn.addEventListener('click', startNewConversation);
}

async function loadConversations() {
    try {
        const conversations = await apiCall(`/conversations/${userId}`);
        renderConversations(conversations);
    } catch (error) {
        console.error('Error loading conversations:', error);
    }
}

function renderConversations(conversations) {
    conversationsList.innerHTML = '';
    
    if (conversations.length === 0) {
        conversationsList.innerHTML = '<div class="empty-state" style="padding: 24px; color: var(--text-secondary);">No conversations yet</div>';
        return;
    }
    
    conversations.forEach(conv => {
        const convItem = document.createElement('div');
        convItem.className = 'conversation-item';
        if (conv.conversation_id === currentConversationId) {
            convItem.classList.add('active');
        }
        
        const title = getConversationTitle(conv);
        convItem.innerHTML = `
            <div class="conversation-title" onclick="loadConversation('${conv.conversation_id}')">
                ${truncateText(title, 40)}
            </div>
            <div class="conversation-delete" onclick="deleteConversation('${conv.conversation_id}', event)">
                <i class="bi bi-trash"></i>
            </div>
        `;
        
        conversationsList.appendChild(convItem);
    });
}

function getConversationTitle(conversation) {
    // Use title if available
    if (conversation.title) {
        return conversation.title;
    }
    // Fallback to first user message
    if (conversation.messages && conversation.messages.length > 0) {
        const firstUserMessage = conversation.messages.find(m => m.role === 'user');
        if (firstUserMessage) {
            return firstUserMessage.content.length > 60 
                ? firstUserMessage.content.substring(0, 57) + '...' 
                : firstUserMessage.content;
        }
    }
    return `Chat ${formatDate(conversation.created_at)}`;
}

async function loadConversation(conversationId) {
    currentConversationId = conversationId;
    loadConversations(); // Refresh list to show active state
    
    try {
        // Get conversation messages
        const conversation = await apiCall(`/conversations/${userId}/${conversationId}`);
        
        if (!conversation) return;
        
        // Clear messages
        chatMessages.innerHTML = '';
        
        // Render messages
        if (conversation.messages && conversation.messages.length > 0) {
            conversation.messages.forEach(msg => {
                // Trim content when loading from database
                const trimmedContent = msg.content ? msg.content.trim() : '';
                addMessageToChat(msg.role, trimmedContent);
            });
        } else {
            showWelcomeMessage();
        }
        
        scrollToBottom();
    } catch (error) {
        console.error('Error loading conversation:', error);
        // Fallback: try to get from conversations list
        try {
            const conversations = await apiCall(`/conversations/${userId}`);
            const currentConv = conversations.find(c => c.conversation_id === conversationId);
            if (currentConv && currentConv.messages) {
                chatMessages.innerHTML = '';
                currentConv.messages.forEach(msg => {
                    // Trim content when loading from database
                    const trimmedContent = msg.content ? msg.content.trim() : '';
                    addMessageToChat(msg.role, trimmedContent);
                });
                scrollToBottom();
            }
        } catch (e) {
            console.error('Fallback also failed:', e);
        }
    }
}

async function startNewConversation() {
    currentConversationId = null;
    chatMessages.innerHTML = '';
    showWelcomeMessage();
    messageInput.focus();
    loadConversations();
}

function showWelcomeMessage() {
    chatMessages.innerHTML = `
        <div class="welcome-screen">
            <div class="welcome-content">
                <div class="welcome-icon">
                    <svg width="32" height="32" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z" fill="currentColor"/>
                    </svg>
                </div>
                <h1 class="welcome-title">How can I help you today?</h1>
            </div>
        </div>
    `;
}

async function handleSendMessage(e) {
    e.preventDefault();
    
    const message = messageInput.value.trim();
    if (!message) return;
    
    // Disable input
    messageInput.disabled = true;
    sendBtn.disabled = true;
    
    // Remove welcome screen if present
    const welcomeScreen = chatMessages.querySelector('.welcome-screen');
    if (welcomeScreen) {
        welcomeScreen.remove();
    }
    
    // Add user message to chat (already trimmed from input)
    addMessageToChat('user', message);
    messageInput.value = '';
    messageInput.style.height = 'auto';
    
    // Show loading indicator
    const loadingId = addMessageToChat('assistant', '', true);
    
    try {
        // Send message to streaming API
        const response = await fetch(`${API_BASE_URL}/chat/stream`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                user_id: userId,
                message: message,
                conversation_id: currentConversationId
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let fullResponse = '';
        
        // Remove loading indicator
        removeMessage(loadingId);
        
        // Create assistant message for streaming
        const assistantMessageId = addMessageToChat('assistant', '', false);
        const assistantMessageEl = document.getElementById(assistantMessageId);
        const contentEl = assistantMessageEl.querySelector('.message-content');
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));
                        
                        if (data.conversation_id) {
                            currentConversationId = data.conversation_id;
                        }
                        
                        if (data.title) {
                            // Title generated, reload conversations to show new title
                            setTimeout(() => loadConversations(), 100);
                        }
                        
                        if (data.chunk) {
                            fullResponse += data.chunk;
                            // Trim and format the response
                            const formatted = formatMessageContent(fullResponse);
                            contentEl.innerHTML = formatted;
                            scrollToBottom();
                        }
                        
                        if (data.done) {
                            // Save complete response
                            if (data.conversation_id) {
                                currentConversationId = data.conversation_id;
                            }
                            // Reload conversations to ensure title is updated
                            loadConversations();
                        }
                        
                        if (data.error) {
                            throw new Error(data.error);
                        }
                    } catch (e) {
                        console.error('Error parsing SSE data:', e);
                    }
                }
            }
        }
        
        // Final scroll
        scrollToBottom();
        
    } catch (error) {
        removeMessage(loadingId);
        addMessageToChat('assistant', 'Sorry, an error occurred. Please try again.');
        console.error('Error sending message:', error);
    } finally {
        // Re-enable input
        messageInput.disabled = false;
        sendBtn.disabled = false;
        messageInput.focus();
    }
}

function addMessageToChat(role, content, isLoading = false) {
    const messageId = 'msg_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    
    // Create message group container
    const messageGroup = document.createElement('div');
    messageGroup.className = `message-group ${role}`;
    messageGroup.id = messageId;
    
    // Create message wrapper
    const messageWrapper = document.createElement('div');
    messageWrapper.className = 'message-wrapper';
    
    if (isLoading) {
        messageWrapper.innerHTML = `
            <div class="message-content-wrapper">
                <div class="message-content">
                    <div class="typing-indicator">
                        <span></span>
                        <span></span>
                        <span></span>
                    </div>
                </div>
            </div>
        `;
    } else {
        const formattedContent = formatMessageContent(content);
        // Create elements programmatically to avoid any whitespace issues
        const wrapper = document.createElement('div');
        wrapper.className = 'message-content-wrapper';
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.innerHTML = formattedContent;
        wrapper.appendChild(contentDiv);
        messageWrapper.appendChild(wrapper);
    }
    
    messageGroup.appendChild(messageWrapper);
    chatMessages.appendChild(messageGroup);
    scrollToBottom();
    
    return messageId;
}

function removeMessage(messageId) {
    const message = document.getElementById(messageId);
    if (message) {
        message.remove();
    }
}

function formatMessageContent(content) {
    if (!content) return '';
    
    // Convert to string and trim aggressively
    content = String(content).trim();
    
    // Remove leading and trailing newlines/whitespace
    content = content.replace(/^[\s\n\r]+|[\s\n\r]+$/g, '');
    
    if (!content) return '';
    
    // Escape HTML first to prevent XSS
    const escapeHtml = (text) => {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML.trim();
    };
    
    // Convert markdown-like formatting to HTML
    let formatted = escapeHtml(content)
        .replace(/\n/g, '<br>')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/`([^`]+)`/g, '<code>$1</code>');
    
    // Remove any leading/trailing <br> tags that might create whitespace
    formatted = formatted.replace(/^(<br\s*\/?>)+|(<br\s*\/?>)+$/gi, '');
    
    // Remove any whitespace-only text nodes by removing spaces/tabs at start/end
    formatted = formatted.replace(/^[\s\u00A0]+|[\s\u00A0]+$/g, '');
    
    // Final trim to remove any remaining whitespace (including non-breaking spaces)
    formatted = formatted.trim();
    
    // Remove any leading/trailing whitespace from HTML tags
    formatted = formatted.replace(/^[\s\n\r\t]+|[\s\n\r\t]+$/g, '');
    
    return formatted;
}

function scrollToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function deleteConversation(conversationId, event) {
    event.stopPropagation();
    
    if (!confirm('Are you sure you want to delete this conversation?')) {
        return;
    }
    
    try {
        await apiCall(`/conversations/${userId}/${conversationId}`, {
            method: 'DELETE'
        });
        
        if (currentConversationId === conversationId) {
            startNewConversation();
        }
        loadConversations();
    } catch (error) {
        console.error('Error deleting conversation:', error);
        alert('Could not delete conversation');
    }
}

// Make functions available globally
window.loadConversation = loadConversation;
window.deleteConversation = deleteConversation;

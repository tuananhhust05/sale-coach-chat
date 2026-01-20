// Documents page functionality

const userId = getUserId();

// DOM elements
const fileInput = document.getElementById('fileInput');
const documentsList = document.getElementById('documentsList');
const loadingDocs = document.getElementById('loadingDocs');
const themeToggle = document.getElementById('themeToggle');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadDocuments();
    setupEventListeners();
    
    if (themeToggle) {
        themeToggle.addEventListener('click', toggleTheme);
    }
});

function setupEventListeners() {
    fileInput.addEventListener('change', handleFileUpload);
}

async function loadDocuments() {
    try {
        loadingDocs.style.display = 'block';
        const documents = await apiCall(`/documents/${userId}`);
        renderDocuments(documents);
    } catch (error) {
        console.error('Error loading documents:', error);
        documentsList.innerHTML = '<div class="empty-state">Error loading documents</div>';
    } finally {
        loadingDocs.style.display = 'none';
    }
}

function renderDocuments(documents) {
    if (documents.length === 0) {
        documentsList.innerHTML = `
            <div class="empty-state">
                <h2>No documents yet</h2>
                <p>Upload your first document to get started</p>
            </div>
        `;
        return;
    }
    
    documentsList.innerHTML = documents.map(doc => `
        <div class="document-card">
            <div class="document-name">📄 ${doc.filename}</div>
            <div class="document-meta">
                <span>Uploaded: ${formatDate(doc.uploaded_at)}</span>
                <span>ID: ${doc.document_id.substring(0, 8)}...</span>
            </div>
            <div class="document-actions">
                <button class="document-btn" onclick="viewDocument('${doc.document_id}')">
                    View Details
                </button>
                <button class="document-btn delete" onclick="deleteDocument('${doc.document_id}')">
                    Delete
                </button>
            </div>
        </div>
    `).join('');
}

async function handleFileUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    // Validate file type
    const allowedTypes = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'text/plain'];
    if (!allowedTypes.includes(file.type) && !file.name.match(/\.(pdf|docx|txt)$/i)) {
        alert('Only PDF, DOCX, and TXT files are supported');
        fileInput.value = '';
        return;
    }
    
    // Validate file size (max 10MB)
    if (file.size > 10 * 1024 * 1024) {
        alert('File is too large. Please choose a file smaller than 10MB');
        fileInput.value = '';
        return;
    }
    
    // Show loading
    const loadingCard = document.createElement('div');
    loadingCard.className = 'document-card';
    loadingCard.innerHTML = `
        <div class="document-name">📄 ${file.name}</div>
        <div class="loading">Uploading and processing...</div>
    `;
    documentsList.insertBefore(loadingCard, documentsList.firstChild);
    
    try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('user_id', userId);
        
        const response = await fetch(`${API_BASE_URL}/upload`, {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Upload failed');
        }
        
        const result = await response.json();
        
        // Remove loading card
        loadingCard.remove();
        
        // Show success message
        alert(`Upload successful! ${result.chunks_count} chunks created.`);
        
        // Reload documents
        loadDocuments();
        
    } catch (error) {
        loadingCard.remove();
        console.error('Error uploading file:', error);
        alert('Error uploading: ' + error.message);
    } finally {
        fileInput.value = '';
    }
}

async function deleteDocument(documentId) {
    if (!confirm('Are you sure you want to delete this document? All related chunks will be deleted.')) {
        return;
    }
    
    try {
        await apiCall(`/documents/${userId}/${documentId}`, { method: 'DELETE' });
        loadDocuments();
    } catch (error) {
        console.error('Error deleting document:', error);
        alert('Could not delete document');
    }
}

function viewDocument(documentId) {
    alert(`Document ID: ${documentId}\n\nDetailed view feature will be added later.`);
}

// Make functions available globally
window.deleteDocument = deleteDocument;
window.viewDocument = viewDocument;

// Configuration
const API_URL = 'http://localhost:8082';

// State
let currentImageFile = null;
let weights = {
    shape: 0.5,
    pendant: 0.2,
    color: 0.3
};

// Initialize on page load
document.addEventListener('DOMContentLoaded', async () => {
    initializeEventListeners();
    updateSystemStatus();
    setInterval(updateSystemStatus, 5000); // Update status every 5 seconds
});

// Event Listeners
function initializeEventListeners() {
    // Tab switching
    document.querySelectorAll('.tab-button').forEach(button => {
        button.addEventListener('click', switchTab);
    });

    // Search tab
    const searchUploadArea = document.getElementById('searchUploadArea');
    searchUploadArea.addEventListener('click', () => {
        const input = document.getElementById('searchImageInput');
        if (input) {
            input.value = ''; // Reset to allow re-selecting the same file
            input.click();
        }
    });
    document.getElementById('searchUploadArea').addEventListener('dragover', handleDragOver);
    document.getElementById('searchUploadArea').addEventListener('drop', (e) => handleDrop(e, 'search'));
    document.getElementById('searchImageInput').addEventListener('change', (e) => handleSearchImageSelect(e));

    document.getElementById('searchButton').addEventListener('click', performSearch);
    document.getElementById('resetButton').addEventListener('click', resetSearch);

    // Weight sliders
    document.getElementById('shapeWeight').addEventListener('input', updateWeights);
    document.getElementById('pendantWeight').addEventListener('input', updateWeights);
    document.getElementById('colorWeight').addEventListener('input', updateWeights);

    // Upload tab
    const batchUploadArea = document.getElementById('batchUploadArea');
    batchUploadArea.addEventListener('click', () => {
        const input = document.getElementById('batchImageInput');
        if (input) {
            input.value = '';
            input.click();
        }
    });
    document.getElementById('batchUploadArea').addEventListener('dragover', handleDragOver);
    document.getElementById('batchUploadArea').addEventListener('drop', (e) => handleDrop(e, 'batch'));
    document.getElementById('batchImageInput').addEventListener('change', handleBatchImageSelect);

    // Gallery tab
    document.getElementById('galleryRefreshButton').addEventListener('click', loadGallery);
    document.getElementById('galleryClearButton').addEventListener('click', clearAllImages);
}

// Tab Switching
function switchTab(event) {
    const tabName = event.target.dataset.tab;
    
    // Remove active class from all tabs
    document.querySelectorAll('.tab-button').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
    
    // Add active class to clicked tab
    event.target.classList.add('active');
    document.getElementById(`${tabName}-tab`).classList.add('active');

    // Trigger special actions
    if (tabName === 'gallery') {
        loadGallery();
    }
}

// Search Tab Functions
function handleSearchImageSelect(event) {
    const file = event.target.files[0];
    if (file && file.type.startsWith('image/')) {
        currentImageFile = file;
        document.getElementById('searchButton').disabled = false;
        
        // Read and display image preview
        const reader = new FileReader();
        reader.onload = (e) => {
            const uploadArea = document.getElementById('searchUploadArea');
            uploadArea.style.borderColor = 'var(--success-color)';
            uploadArea.innerHTML = `
                <div class="image-preview">
                    <img src="${e.target.result}" alt="Preview">
                    <div class="preview-overlay">
                        <div class="preview-filename">${file.name}</div>
                        <div class="change-image">Click to change</div>
                    </div>
                </div>
            `;
        };
        reader.readAsDataURL(file);
    }
}

function updateWeights() {
    const shape = parseFloat(document.getElementById('shapeWeight').value);
    const pendant = parseFloat(document.getElementById('pendantWeight').value);
    const color = parseFloat(document.getElementById('colorWeight').value);
    
    weights = { shape, pendant, color };
    
    // Update display
    document.getElementById('shapeWeightValue').textContent = shape.toFixed(2);
    document.getElementById('pendantWeightValue').textContent = pendant.toFixed(2);
    document.getElementById('colorWeightValue').textContent = color.toFixed(2);
    
    const total = shape + pendant + color;
    document.getElementById('totalWeight').textContent = total.toFixed(2);
}

async function performSearch() {
    if (!currentImageFile) {
        showError('searchErrorMessage', 'Please select an image first');
        return;
    }

    const formData = new FormData();
    formData.append('file', currentImageFile);
    formData.append('shape_weight', weights.shape);
    formData.append('pendant_weight', weights.pendant);
    formData.append('color_weight', weights.color);

    // Show loading
    document.getElementById('searchLoading').style.display = 'block';
    document.getElementById('searchResults').style.display = 'none';
    document.getElementById('noResultsMessage').style.display = 'none';
    document.getElementById('searchErrorMessage').style.display = 'none';
    document.getElementById('searchButton').disabled = true;

    try {
        const response = await fetch(`${API_URL}/search`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Search failed');
        }

        const data = await response.json();

        if (data.results && data.results.length > 0) {
            displayResults(data.results);
            document.getElementById('searchResults').style.display = 'block';
        } else {
            document.getElementById('noResultsMessage').style.display = 'block';
        }
    } catch (error) {
        console.error('Search error:', error);
        showError('searchErrorMessage', `Error: ${error.message}`);
    } finally {
        document.getElementById('searchLoading').style.display = 'none';
        document.getElementById('searchButton').disabled = false;
    }
}

function displayResults(results) {
    const grid = document.getElementById('resultsGrid');
    
    // Remove any existing threshold info from previous searches
    const existingThresholdInfo = grid.parentElement.querySelector('.threshold-info');
    if (existingThresholdInfo) {
        existingThresholdInfo.remove();
    }
    
    grid.innerHTML = '';

    // Add threshold info header
    const thresholdInfo = document.createElement('div');
    thresholdInfo.className = 'threshold-info';
    thresholdInfo.innerHTML = `<p>Found: ${results.length} match(es) | Sorted by relevance</p>`;
    grid.parentElement.insertBefore(thresholdInfo, grid);

    // Create image preview popup (hidden by default)
    let previewPopup = document.getElementById('imagePreviewPopup');
    if (!previewPopup) {
        previewPopup = document.createElement('div');
        previewPopup.id = 'imagePreviewPopup';
        previewPopup.className = 'image-preview-popup';
        previewPopup.style.width = '450px';
        previewPopup.style.height = '550px';
        previewPopup.innerHTML = '<img id="previewPopupImage" src="" alt="Preview" class="preview-popup-image" style="width: 100%; height: 100%; object-fit: contain; border-radius: 8px;">';
        document.body.appendChild(previewPopup);
    }

    results.forEach((result, index) => {
        const card = document.createElement('div');
        card.className = 'result-card';
        if (index === 0) card.classList.add('top-match');

        const imageUrl = `${API_URL}/images/${result.image_id}`;
        const finalScore = result.score * 100;
        
        card.innerHTML = `
            <img src="${imageUrl}" alt="${result.filename}" class="result-image" onerror="this.src='data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22200%22 height=%22200%22%3E%3Crect fill=%22%23e9ecef%22 width=%22200%22 height=%22200%22/%3E%3Ctext x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22%23999%22%3EImage not found%3C/text%3E%3C/svg%3E'">
            <div class="result-info">
                <div class="result-filename">${result.filename}</div>
                <div class="result-scores">
                    <div class="score-item">
                        <span class="score-label">🔗 Shape:</span>
                        <span class="score-value">${(result.shape_score * 100).toFixed(1)}%</span>
                    </div>
                    <div class="score-item">
                        <span class="score-label">💎 Pendant:</span>
                        <span class="score-value">${(result.pendant_score * 100).toFixed(1)}%</span>
                    </div>
                    <div class="score-item">
                        <span class="score-label">🎨 Color:</span>
                        <span class="score-value">${(result.color_score * 100).toFixed(1)}%</span>
                    </div>
                    <div class="final-score">
                        Final Score: ${finalScore.toFixed(1)}%
                    </div>
                </div>
            </div>
        `;

        // Add hover event listeners for image preview
        const resultImage = card.querySelector('.result-image');
        resultImage.style.cursor = 'pointer';
        
        resultImage.addEventListener('mouseenter', function(e) {
            const popupImg = document.getElementById('previewPopupImage');
            popupImg.src = imageUrl;
            previewPopup.style.display = 'block';
            previewPopup.style.visibility = 'visible';
            previewPopup.style.opacity = '1';
            // Center the popup in the viewport
            const popupWidth = 450;
            const popupHeight = 550;
            previewPopup.style.left = ((window.innerWidth - popupWidth) / 2) + 'px';
            previewPopup.style.top = ((window.innerHeight - popupHeight) / 2) + 'px';
        });

        resultImage.addEventListener('mousemove', function(e) {
            // Do nothing - popup stays centered
        });

        resultImage.addEventListener('mouseleave', function(e) {
            previewPopup.style.display = 'none';
        });

        grid.appendChild(card);
    });
}

function resetSearch() {
    currentImageFile = null;
    document.getElementById('searchImageInput').value = '';
    const uploadArea = document.getElementById('searchUploadArea');
    uploadArea.style.borderColor = 'var(--primary-color)';
    uploadArea.innerHTML = `
        <div class="upload-placeholder">
            <span class="upload-icon">📸</span>
            <p>Drag & drop an image here or click to browse</p>
            <p class="text-small">Supported: JPG, PNG, BMP, TIFF</p>
        </div>
    `;
    document.getElementById('searchButton').disabled = true;
    document.getElementById('searchResults').style.display = 'none';
    document.getElementById('noResultsMessage').style.display = 'none';
    document.getElementById('searchErrorMessage').style.display = 'none';
    
    // Clear threshold info
    const existingThresholdInfo = document.getElementById('resultsGrid').parentElement.querySelector('.threshold-info');
    if (existingThresholdInfo) {
        existingThresholdInfo.remove();
    }
}

// Upload Tab Functions
async function handleBatchImageSelect(event) {
    const files = Array.from(event.target.files).filter(f => f.type.startsWith('image/'));
    
    if (files.length === 0) {
        showError('uploadErrorMessage', 'No valid image files selected');
        return;
    }

    document.getElementById('uploadProgress').style.display = 'block';
    document.getElementById('uploadStats').style.display = 'grid';
    document.getElementById('uploadErrorMessage').style.display = 'none';

    const progressItems = document.getElementById('progressItems');
    progressItems.innerHTML = '';

    let uploadedCount = 0;
    let failedCount = 0;

    for (const file of files) {
        const itemId = `progress-${Date.now()}-${Math.random()}`;
        const progressItem = document.createElement('div');
        progressItem.id = itemId;
        progressItem.className = 'progress-item';
        progressItem.innerHTML = `
            <span class="progress-item-name">${file.name}</span>
            <span class="progress-item-status uploading">Uploading...</span>
        `;
        progressItems.appendChild(progressItem);

        try {
            const formData = new FormData();
            formData.append('file', file);

            const response = await fetch(`${API_URL}/upload`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            progressItem.querySelector('.progress-item-status').className = 'progress-item-status success';
            progressItem.querySelector('.progress-item-status').textContent = '✓ Success';
            uploadedCount++;
        } catch (error) {
            console.error(`Upload error for ${file.name}:`, error);
            progressItem.querySelector('.progress-item-status').className = 'progress-item-status error';
            progressItem.querySelector('.progress-item-status').textContent = '✗ Failed';
            failedCount++;
        }
    }

    // Update stats
    document.getElementById('uploadedCount').textContent = uploadedCount;
    document.getElementById('failedCount').textContent = failedCount;

    // Get updated total
    await updateSystemStatus();
}

// Gallery Tab Functions
async function loadGallery() {
    const galleryGrid = document.getElementById('galleryGrid');
    const galleryLoading = document.getElementById('galleryLoading');
    const galleryEmpty = document.getElementById('galleryEmptyMessage');

    galleryLoading.style.display = 'block';
    galleryGrid.innerHTML = '';
    galleryEmpty.style.display = 'none';

    try {
        const response = await fetch(`${API_URL}/images?limit=100`);
        if (!response.ok) throw new Error('Failed to load gallery');

        const data = await response.json();

        if (data.images && data.images.length > 0) {
            data.images.forEach(img => {
                const item = document.createElement('div');
                item.className = 'gallery-item';
                const imageUrl = `${API_URL}/images/${img.image_id}`;
                
                item.innerHTML = `
                    <img src="${imageUrl}" alt="${img.filename}" class="gallery-image" onerror="this.src='data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22150%22 height=%22150%22%3E%3Crect fill=%22%23e9ecef%22 width=%22150%22 height=%22150%22/%3E%3Ctext x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22%23999%22 font-size=%2212%22%3E?%3C/text%3E%3C/svg%3E'">
                    <div class="gallery-overlay">
                        <span>${img.filename}</span>
                    </div>
                `;

                galleryGrid.appendChild(item);
            });
        } else {
            galleryEmpty.style.display = 'block';
        }
    } catch (error) {
        console.error('Gallery error:', error);
        galleryEmpty.innerHTML = '<p>❌ Failed to load gallery</p>';
        galleryEmpty.style.display = 'block';
    } finally {
        galleryLoading.style.display = 'none';
    }
}

async function clearAllImages() {
    if (!confirm('Are you sure you want to clear all indexed images? This cannot be undone.')) {
        return;
    }

    try {
        const response = await fetch(`${API_URL}/reindex`, {
            method: 'POST'
        });

        if (!response.ok) throw new Error('Failed to clear images');

        alert('All images have been cleared.');
        await loadGallery();
        await updateSystemStatus();
    } catch (error) {
        console.error('Clear error:', error);
        alert(`Error: ${error.message}`);
    }
}

// Utilities
function handleDragOver(event) {
    event.preventDefault();
    event.currentTarget.classList.add('dragover');
}

function handleDrop(event, type) {
    event.preventDefault();
    event.currentTarget.classList.remove('dragover');

    const files = event.dataTransfer.files;
    if (type === 'search' && files.length > 0) {
        document.getElementById('searchImageInput').files = files;
        const changeEvent = new Event('change', { bubbles: true });
        document.getElementById('searchImageInput').dispatchEvent(changeEvent);
    } else if (type === 'batch') {
        document.getElementById('batchImageInput').files = files;
        const changeEvent = new Event('change', { bubbles: true });
        document.getElementById('batchImageInput').dispatchEvent(changeEvent);
    }
}

async function updateSystemStatus() {
    try {
        const response = await fetch(`${API_URL}/status`);
        if (!response.ok) throw new Error('Status check failed');

        const data = await response.json();
        
        document.getElementById('statusText').textContent = 
            `✓ ${data.total_indexed_images} images indexed • ${data.device.toUpperCase()}`;

        document.getElementById('totalIndexedCount').textContent = data.total_indexed_images;
    } catch (error) {
        console.error('Status error:', error);
        document.getElementById('statusText').textContent = '⚠ Connecting to server...';
    }
}

function showError(elementId, message) {
    const element = document.getElementById(elementId);
    element.style.display = 'block';
    element.querySelector('p').textContent = message;
}

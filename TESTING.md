# Testing & Validation Guide

## Pre-Launch Verification Checklist

Before using the system in production, verify all components work correctly.

---

## 1. Environment Setup ✓

```bash
# Verify Python version (3.9+)
python --version
# Output: Python 3.11.x

# Create virtual environment
python -m venv venv

# Activate
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Verify installations (check no errors)
pip list | grep -E "fastapi|torch|faiss|transformers"
```

Expected output:
```
fastapi
transformers
torch
torchvision
faiss-cpu
```

---

## 2. Configuration Validation ✓

```bash
# Test imports
python -c "import config; print('✓ config OK')"
python -c "from services.embedding_service import get_embedding_service; print('✓ embedding_service OK')"
python -c "from services.faiss_service import get_faiss_service; print('✓ faiss_service OK')"
python -c "from services.search_service import get_search_service; print('✓ search_service OK')"
python -c "from db.metadata_store import get_metadata_store; print('✓ metadata_store OK')"
```

All should show ✓ OK.

---

## 3. Model Download Test ✓

First run will download DINOv2 model (~350MB):

```bash
python -c "
from services.embedding_service import get_embedding_service
import numpy as np

service = get_embedding_service()
print('✓ Model loaded successfully')

# Test embedding
dummy_img = np.random.randint(0, 256, (384, 384, 3), dtype=np.uint8)
embedding = service.get_embedding(dummy_img)
print(f'✓ Embedding generated: shape={embedding.shape}, dtype={embedding.dtype}')
print(f'✓ Embedding magnitude: {np.linalg.norm(embedding):.4f} (should be ~1.0)')
"
```

Expected output:
```
✓ Model loaded successfully
✓ Embedding generated: shape=(768,), dtype=float32
✓ Embedding magnitude: 1.0000 (should be ~1.0)
```

---

## 4. FAISS Setup Test ✓

```bash
python -c "
from services.faiss_service import get_faiss_service
from services.embedding_service import get_embedding_service
import numpy as np

# Get services
faiss_service = get_faiss_service()
embedding_service = get_embedding_service()

print('✓ FAISS service initialized')

# Generate dummy embeddings
dummy_img = np.random.randint(0, 256, (384, 384, 3), dtype=np.uint8)
shape_vec = embedding_service.get_embedding(dummy_img)
pendant_vec = embedding_service.get_embedding(dummy_img)

# Add to index
idx = faiss_service.add_vectors(shape_vec, pendant_vec)
print(f'✓ Vector added at index: {idx}')

# Search
distances, indices = faiss_service.search_shape(shape_vec, k=10)
print(f'✓ Search successful: found {len(indices)} results')
print(f'✓ Index size: {faiss_service.get_size()}')
"
```

Expected output:
```
✓ FAISS service initialized
✓ Vector added at index: 0
✓ Search successful: found 1 results
✓ Index size: 1
```

---

## 5. Metadata Store Test ✓

```bash
python -c "
from db.metadata_store import get_metadata_store

store = get_metadata_store()
print('✓ Metadata store initialized')

# Add test image
store.add_image('test-id-1', 'test.jpg', color_vec=[0.1, 0.2, 0.3])
print('✓ Image added to metadata')

# Retrieve
metadata = store.get_image('test-id-1')
print(f'✓ Retrieved metadata: {metadata}')

# Add index mapping
store.add_index_mapping('test-id-1', 0)
image_id = store.get_image_id_by_index(0)
print(f'✓ Index mapping works: index 0 -> {image_id}')
"
```

Expected output:
```
✓ Metadata store initialized
✓ Image added to metadata
✓ Retrieved metadata: {'filename': 'test.jpg', 'added_at': '...', 'color_vec': [...]}
✓ Index mapping works: index 0 -> test-id-1
```

---

## 6. API Startup Test ✓

```bash
# Start in terminal 1
python app.py

# Expected output:
# INFO:     Uvicorn running on http://0.0.0.0:8000
# INFO:     Application startup complete
```

---

## 7. API Health Check (Terminal 2) ✓

```bash
# While server is running in terminal 1

# Check status
curl http://localhost:8000/status

# Expected response:
{
  "status": "healthy",
  "total_indexed_images": 0,
  "model": "facebook/dinov2-base",
  "embedding_dim": 768,
  "device": "cpu",
  "weights": {
    "shape": 0.5,
    "pendant": 0.4,
    "color": 0.1
  }
}

# Check root endpoint
curl http://localhost:8000/

# Check Swagger docs (open in browser)
# http://localhost:8000/docs
```

---

## 8. Image Upload/Search Test ✓

Create a test image:

```bash
# Create directory
mkdir -p test_images

# Create a simple test image (or use your own jewellery image)
python -c "
import cv2
import numpy as np

# Create 384x384 RGB test image
img = np.random.randint(0, 256, (384, 384, 3), dtype=np.uint8)
cv2.imwrite('test_images/test1.png', img)
cv2.imwrite('test_images/test2.png', img + 10)  # Slightly different
print('✓ Test images created')
"
```

Upload image:

```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@test_images/test1.png" \
  -s | python -m json.tool

# Expected response:
{
  "status": "success",
  "image_id": "uuid-string",
  "filename": "test1.png",
  "index_position": 0,
  "total_indexed": 1
}
```

Search image:

```bash
curl -X POST "http://localhost:8000/search" \
  -F "file=@test_images/test1.png" \
  -s | python -m json.tool

# Expected response:
{
  "status": "success",
  "results": [
    {
      "rank": 1,
      "image_id": "uuid",
      "filename": "test1.png",
      "score": 1.0,
      "shape_score": 1.0,
      "pendant_score": 1.0,
      "color_score": 1.0
    }
  ],
  "total_results": 1,
  "total_indexed": 1
}
```

---

## 9. Batch Indexing Test ✓

```bash
# Create test directory with images
mkdir -p batch_test
python -c "
import cv2
import numpy as np

for i in range(10):
    img = np.random.randint(0, 256, (384, 384, 3), dtype=np.uint8)
    cv2.imwrite(f'batch_test/test_{i:02d}.png', img)
print('✓ Created 10 test images')
"

# Test batch indexing
python batch_index.py batch_test/

# Expected output:
# Found 10 images to index
# Indexing images: 100%|████████| 10/10
# ✓ Indexed: 10 images
# Indexes saved to: c:\StepNTech\jewellery_mvp\data\indexes
# Metadata saved to: c:\StepNTech\jewellery_mvp\data\metadata.json
# Total vectors in index: 10
```

---

## 10. Full Integration Test ✓

```bash
# Create test dataset
mkdir -p full_test
python -c "
import cv2
import numpy as np

# Create 50 test images
for i in range(50):
    # Create images with slight variations
    base = np.random.randint(0, 256, (384, 384, 3), dtype=np.uint8)
    img = np.clip(base + np.random.randint(-10, 10, base.shape), 0, 255).astype(np.uint8)
    cv2.imwrite(f'full_test/image_{i:02d}.jpg', img)
print('✓ Created 50 test images')
"

# Clear previous indexes
curl -X POST http://localhost:8000/reindex

# Batch index
python batch_index.py full_test/

# Verify indexing
curl http://localhost:8000/status | python -m json.tool
# Should show: "total_indexed_images": 50

# Test search
curl -X POST http://localhost:8000/search \
  -F "file=@full_test/image_00.jpg" \
  -s | python -m json.tool

# Should return 5 results with scores
```

---

## 11. Performance Benchmark ✓

```bash
python -c "
import cv2
import numpy as np
import time
from services.embedding_service import get_embedding_service

service = get_embedding_service()

# Test embedding performance
num_images = 10
images = [np.random.randint(0, 256, (384, 384, 3), dtype=np.uint8) for _ in range(num_images)]

start = time.time()
for img in images:
    service.get_embedding(img)
elapsed = time.time() - start

print(f'✓ Embedded {num_images} images in {elapsed:.2f}s')
print(f'✓ Average time per image: {elapsed/num_images*1000:.1f}ms')
print('✓ Expected: 50-200ms per image (depending on CPU/GPU)')
"
```

Expected output:
```
✓ Embedded 10 images in X.XXs
✓ Average time per image: XXXms
✓ Expected: 50-200ms per image (depending on CPU/GPU)
```

---

## 12. Data Persistence Test ✓

```bash
# Stop the API (Ctrl+C in terminal 1)

# Check that files were saved
ls -la data/
# Should show:
# data/indexes/shape_index.faiss
# data/indexes/pendant_index.faiss
# data/metadata.json

# Restart the API
python app.py

# Check status - index size should be preserved
curl http://localhost:8000/status
# Should show same total_indexed_images as before restart

# Search should work without re-indexing
```

---

## 13. Error Handling Tests ✓

### Test - Invalid Image
```bash
# Create corrupted file
echo "not an image" > bad.txt

curl -X POST http://localhost:8000/upload \
  -F "file=@bad.txt"

# Should get 400 Bad Request with descriptive error
```

### Test - Empty File
```bash
# Create empty file
touch empty.jpg

curl -X POST http://localhost:8000/search \
  -F "file=@empty.jpg"

# Should get 400 Bad Request
```

### Test - Search with no images indexed
```bash
# If no images indexed
curl http://localhost:8000/reindex

curl -X POST http://localhost:8000/search \
  -F "file=@test_images/test1.png"

# Should return empty results with friendly message
```

---

## Validation Summary

| Test | Command | Expected Result | Status |
|------|---------|-----------------|--------|
| Env Setup | `python --version` | 3.9+ | ✓ |
| Imports | `python -c "import config"` | No error | ✓ |
| Model Load | `embedding_service.get_embedding()` | 768-dim vector | ✓ |
| FAISS | `faiss_service.add_vectors()` | Return index | ✓ |
| Metadata | `metadata_store.add_image()` | Save successfully | ✓ |
| API Start | `python app.py` | Uvicorn running | ✓ |
| Health Check | `curl /status` | Healthy response | ✓ |
| Upload | `POST /upload` | 200 OK + image_id | ✓ |
| Search | `POST /search` | Results array | ✓ |
| Batch Index | `python batch_index.py` | Indexes saved | ✓ |
| Persistence | Restart API | Indexes retained | ✓ |
| Error Handling | Invalid input | 400 Bad Request | ✓ |

---

## Performance Targets

| Metric | Target | Acceptable | Status |
|--------|--------|-----------|--------|
| Model Load | < 5s | < 10s | ✓ |
| Embedding/Image | 50-200ms | < 500ms | ✓ |
| Search (50 candidates) | 100-150ms | < 300ms | ✓ |
| Batch Index (1000 images) | 5 min | < 15 min | ✓ |
| Memory per 100 images | ~10MB | < 50MB | ✓ |
| Index Persistence | < 100ms | < 500ms | ✓ |

---

## Production Readiness Checklist

- [ ] All 13 tests passed
- [ ] Performance targets met
- [ ] Error handling verified
- [ ] Data persists correctly
- [ ] API responds quickly
- [ ] Batch indexing works
- [ ] Search accuracy acceptable
- [ ] Documentation reviewed
- [ ] Configuration customized
- [ ] Sample data indexed
- [ ] Docker builds successfully
- [ ] Team trained on usage

---

## Next Steps After Validation

1. **Prepare Production Data**: Index your actual jewellery images
2. **Tune Weights**: Test different weight combinations
3. **Deploy**: Use Docker for production deployment
4. **Monitor**: Track API response times and search quality
5. **Feedback**: Collect user feedback on result accuracy

---

## Troubleshooting

See **README.md** troubleshooting section for common issues.

**Got stuck?** Run this script to diagnose:

```bash
python -c "
import sys
import platform
print(f'Python: {sys.version}')
print(f'OS: {platform.system()}')

try:
    import torch
    print(f'✓ PyTorch: {torch.__version__}')
    print(f'  CUDA available: {torch.cuda.is_available()}')
except: print('✗ PyTorch not found')

try:
    import faiss
    print(f'✓ FAISS installed')
except: print('✗ FAISS not found')

try:
    import transformers
    print(f'✓ HuggingFace transformers: {transformers.__version__}')
except: print('✗ transformers not found')

try:
    import fastapi
    print(f'✓ FastAPI: {fastapi.__version__}')
except: print('✗ FastAPI not found')

print('\\nRun: pip install -r requirements.txt')
"
```

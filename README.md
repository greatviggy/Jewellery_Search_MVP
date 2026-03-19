# Jewellery Image Search - Production System

A production-ready FastAPI service for similarity-based jewellery image search using DINOv2 embeddings and FAISS indexing.

## Features

- **Real Embeddings**: DINOv2 model for high-quality image embeddings (768-dim vectors)
- **Robust Preprocessing**: Fixed-size image resizing (384x384), normalization, and region splitting
- **Dual-Index FAISS**: Separate indexes for chain (shape) and pendant embeddings
- **HSV Color Features**: Normalized HSV histograms for color similarity
- **Two-Stage Search**: 
  - Stage 1: Retrieve top-50 using shape index (fast)
  - Stage 2: Re-rank with pendant + color scores
- **Weighted Scoring**: Configurable weights (shape=0.5, pendant=0.4, color=0.1)
- **Persistent Storage**: FAISS indexes and JSON metadata saved to disk
- **REST API**: Clean, documented endpoints with comprehensive error handling
- **Batch Indexing**: Script for preprocessing images and building indexes

## Architecture

```
jewellery_mvp/
├── app.py                    # Main FastAPI application
├── config.py                 # Configuration and constants
├── batch_index.py           # Batch indexing script
├── requirements.txt         # Python dependencies
├── services/
│   ├── __init__.py
│   ├── embedding_service.py  # DINOv2 embedding generation
│   ├── faiss_service.py      # FAISS index management
│   └── search_service.py     # Two-stage search logic
├── utils/
│   ├── __init__.py
│   ├── preprocessing.py      # Image preprocessing pipeline
│   ├── color.py             # HSV histogram extraction
│   └── crop.py              # Image region cropping
├── db/
│   ├── __init__.py
│   └── metadata_store.py     # JSON metadata storage
└── data/
    └── [auto-created]
        ├── indexes/         # FAISS index files
        └── metadata.json    # Image metadata
```

## Installation

### 1. Clone and Setup

```bash
cd c:\StepNTech\jewellery_mvp
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configuration (Optional)

Edit `config.py` for customization:

```python
MODEL_NAME = "facebook/dinov2-base"     # DINOv2 model
IMAGE_SIZE = 384                        # Image resize dimension
DEVICE = "cuda"                         # "cuda" or "cpu"
WEIGHT_SHAPE = 0.5                      # Shape weight
WEIGHT_PENDANT = 0.4                    # Pendant weight
WEIGHT_COLOR = 0.1                      # Color weight
```

## Usage

### Option 1: Batch Index Images (Recommended for startup)

```bash
# Prepare directory with images
mkdir images
# Place your jewellery images here

# Run batch indexing
python batch_index.py images/

# Output:
# ✓ Indexed: 150 images
# Indexes saved to: c:\StepNTech\jewellery_mvp\data\indexes
# Total vectors in index: 150
```

### Option 2: Index Images via API

```bash
# Start server
python app.py
# or: uvicorn app:app --reload

# In another terminal, upload image
curl -X POST "http://localhost:8000/upload" \
  -F "file=@image.jpg"

# Response:
{
  "status": "success",
  "image_id": "uuid-string",
  "filename": "image.jpg",
  "index_position": 0,
  "total_indexed": 1
}
```

### Option 3: Search for Similar Images

```bash
curl -X POST "http://localhost:8000/search" \
  -F "file=@query.jpg"

# Response:
{
  "status": "success",
  "results": [
    {
      "rank": 1,
      "image_id": "uuid",
      "filename": "similar_image.jpg",
      "score": 0.8234,
      "shape_score": 0.85,
      "pendant_score": 0.82,
      "color_score": 0.71
    }
  ],
  "total_results": 5,
  "total_indexed": 150
}
```

## API Endpoints

### POST `/upload`
Upload and index an image.

**Request**: Multipart form-data with image file  
**Response**: Image ID, metadata, index position

### POST `/search`
Search for similar images.

**Request**: Multipart form-data with query image  
**Response**: Top-5 results with similarity scores (shape, pendant, color)

### GET `/status`
Get system status and configuration.

**Response**: Indexed image count, model info, weights

### GET `/images`
List all indexed images with pagination.

**Query params**: `limit=100`, `offset=0`  
**Response**: Paginated image list with metadata

### DELETE `/images/{image_id}`
Remove image metadata.

**Response**: Confirmation message

### POST `/reindex`
Clear all indexes for fresh start.

**Response**: Confirmation message

### GET `/`
API documentation and endpoints overview.

## Similarity Scoring

Final score combines three components:

```
score = 0.5 * shape_score + 0.4 * pendant_score + 0.1 * color_score
```

### Component Details

1. **Shape Score (0.5 weight)**
   - Cosine similarity of chain region embeddings
   - Captures overall shape and structure

2. **Pendant Score (0.4 weight)**
   - Cosine similarity of pendant region embeddings
   - Captures pendant design and details

3. **Color Score (0.1 weight)**
   - Cosine similarity of HSV histograms
   - Captures material/color properties

## Image Preprocessing

1. **Region Splitting**
   - Top 60%: Chain (shape focus)
   - Bottom 40%: Pendant (design focus)

2. **Resizing**: All regions → 384×384

3. **Normalization**: ImageNet statistics
   - Mean: [0.485, 0.456, 0.406]
   - Std: [0.229, 0.224, 0.225]

## Search Pipeline

### Stage 1: Initial Retrieval
- Query shape embedding → FAISS shape index
- Retrieve top-50 candidates (fast cosine similarity)

### Stage 2: Re-ranking
- Compute pendant + color scores for top-50
- Weighted combination of all three components
- Return top-5 final results

## Performance Notes

- **Embedding**: ~100-200ms per image (GPU: ~50ms)
- **Search (50 candidates)**: ~100-150ms
- **Batch indexing**: ~2-5 min per 1000 images
- **FAISS search**: O(n) but highly optimized in C++
- **Memory**: ~1GB for 10,000 images

## Metadata Storage

All image metadata stored in `data/metadata.json`:

```json
{
  "images": {
    "image-uuid": {
      "filename": "image.jpg",
      "added_at": "2024-01-15T10:30:00",
      "color_vec": [0.1, 0.2, ...]
    }
  },
  "index_mapping": ["image-uuid-1", "image-uuid-2", ...]
}
```

## Error Handling

The API includes comprehensive error handling:

- **400 Bad Request**: Invalid/empty/corrupted image
- **500 Internal Server Error**: Processing failures
- **Detailed messages**: Explains what went wrong

## Extension Points

### Custom Model
Replace DINOv2 in `services/embedding_service.py`:

```python
MODEL_NAME = "openai/clip-vit-base-patch32"
EMBEDDING_DIM = 512
```

### Custom Weights
Adjust in `config.py`:

```python
WEIGHT_SHAPE = 0.6
WEIGHT_PENDANT = 0.3
WEIGHT_COLOR = 0.1
```

### Custom Color Feature
Modify `utils/color.py` for alternative color representations.

## Production Deployment

### Docker (Recommended)

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Environment Variables

```bash
USE_CUDA=0              # Set to "1" for GPU
LOG_LEVEL=INFO
```

### Hardware Requirements

- **CPU**: 4+ cores for production
- **RAM**: 8GB minimum (16GB recommended)
- **GPU** (Optional): Any CUDA-compatible GPU for 2-3x speedup
- **Storage**: ~1GB per 10,000 images

## Troubleshooting

### "CUDA out of memory"
```bash
# Use CPU instead
export USE_CUDA=0
python app.py
```

### "Model download timeout"
The DINOv2 model (~350MB) downloads on first run. Ensure internet connection.

### Search returns no results
- Check if images are indexed: `GET /status`
- Run batch indexing: `python batch_index.py images/`

## Performance Optimization

1. **GPU Usage**: Set `USE_CUDA=1` for embedding generation (2-3x faster)
2. **Batch Indexing**: Process images in batches via `batch_index.py`
3. **Index Persistence**: Indexes persist to disk; no recomputation needed
4. **Two-Stage Search**: Reduces full index scan to top-50 candidates

## License

Open-source. Uses Facebook DINOv2 and MetaAI libraries.

## Next Steps

1. Install dependencies: `pip install -r requirements.txt`
2. Prepare image dataset in a folder
3. Run: `python batch_index.py <image_folder>`
4. Start server: `python app.py`
5. Test with: `curl -X POST "http://localhost:8000/search" -F "file=@test.jpg"`

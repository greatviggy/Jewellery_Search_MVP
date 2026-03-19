# Quick Start Guide

## 1. Installation (5 minutes)

```bash
# Navigate to project
cd c:\StepNTech\jewellery_mvp

# Create virtual environment
python -m venv venv

# Activate
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## 2. Prepare Images (Variable)

```bash
# Create images directory
mkdir images

# Add your jewellery images to the images/ folder
# Supported formats: .jpg, .jpeg, .png, .bmp, .tiff
```

## 3. Batch Index Images (1-2 min per 100 images)

```bash
python batch_index.py images/

# Output:
# Found 150 images to index
# Indexing images: 100%|████████| 150/150
# ✓ Indexed: 150 images
# ✓ Indexes saved to: data/indexes
# ✓ Metadata saved to: data/metadata.json
```

## 4. Start the API Server

```bash
# Option 1: Direct execution
python app.py

# Option 2: With uvicorn (production recommended)
uvicorn app:app --host 0.0.0.0 --port 8000 --reload

# Output:
# INFO:     Application startup complete
# INFO:     Uvicorn running on http://0.0.0.0:8000
```

## 5. Test the API

### In a new terminal, run:

```bash
# 1. Check status
python demo.py

# 2. Search for similar images
python demo.py --search images/sample.jpg

# 3. Upload a new image
python demo.py --upload images/new_image.jpg
```

### Or use curl:

```bash
# Search
curl -X POST "http://localhost:8000/search" \
  -F "file=@images/sample.jpg"

# Upload
curl -X POST "http://localhost:8000/upload" \
  -F "file=@images/new_image.jpg"

# Get status
curl "http://localhost:8000/status"
```

## 6. View API Documentation

Open in browser: **http://localhost:8000/docs**

(Swagger UI with interactive testing)

## File Structure

```
jewellery_mvp/
├── app.py                     # Main application
├── batch_index.py            # Batch indexing script
├── config.py                 # Configuration
├── requirements.txt          # Dependencies
├── README.md                 # Full documentation
├── QUICKSTART.md             # This file
├── demo.py                   # Demo script
├── services/
│   ├── embedding_service.py  # DINOv2 embeddings
│   ├── faiss_service.py      # Vector indexing
│   └── search_service.py     # Search logic
├── utils/
│   ├── preprocessing.py      # Image processing
│   ├── color.py             # Color features
│   └── crop.py              # Region cropping
├── db/
│   └── metadata_store.py     # Metadata storage
└── data/                     # Auto-created
    ├── indexes/              # FAISS index files
    └── metadata.json         # Image metadata
```

## Configuration

Edit `config.py` to customize:

- **MODEL_NAME**: Change embedding model
- **IMAGE_SIZE**: Image resolution (384 recommended)
- **DEVICE**: "cpu" or "cuda" (GPU)
- **WEIGHT_SHAPE/PENDANT/COLOR**: Similarity score weights

## Common Commands

```bash
# View system status
curl http://localhost:8000/status

# List all indexed images
curl http://localhost:8000/images

# Delete image metadata
curl -X DELETE http://localhost:8000/images/image-id

# Clear all indexes (careful!)
curl -X POST http://localhost:8000/reindex
```

## Troubleshooting

### "Module not found" or "import error"
```bash
# Ensure venv is activated and all dependencies installed
pip install -r requirements.txt
```

### API not responding
```bash
# Check if server is running
# Start it: python app.py
```

### Search returns no results
```bash
# Check if images are indexed
curl http://localhost:8000/status

# If total_indexed_images is 0, run:
python batch_index.py images/
```

### "CUDA out of memory"
```bash
# Edit config.py
DEVICE = "cpu"  # Use CPU instead of GPU
```

### Slow embeddings
```bash
# GPU acceleration (if available)
# Edit config.py
DEVICE = "cuda"

# Requirements: CUDA 11.8+ and NVIDIA GPU
# pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

## Performance Tips

1. **Use GPU** if available (5-10x faster embeddings)
2. **Batch index** images upfront with `batch_index.py`
3. **Index persistence**: Indexes are saved; no recomputation needed
4. **Two-stage search**: Fast initial retrieval, then re-ranking

## Next Steps

- See **README.md** for full documentation
- Check **config.py** for customization options
- Review **services/** for implementation details
- Explore API at **http://localhost:8000/docs**

## Support

For issues:
1. Check error messages in terminal
2. Review README.md troubleshooting section
3. Check API logs: `http://localhost:8000/docs`

"""Production-ready FastAPI app for jewellery image search.

A RESTful API service for similarity-based jewellery image retrieval using:
- DINOv2 embeddings (768-dim vectors)
- FAISS indexes for fast similarity search
- HSV color histograms for color-based retrieval
- Two-stage search: (1) shape-based retrieval, (2) pendant+color re-ranking

Endpoints:
    POST /upload - Upload and index a new image
    POST /search - Search for similar images
    GET /images/{image_id} - Retrieve indexed image
    GET /images - List all indexed images
    GET /stats - Get index statistics
    GET /health - Health check

Configuration:
    See config.py for model, path, and search parameters
"""

import uuid
from io import BytesIO
import cv2
import numpy as np
import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Form
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import config
from services.embedding_service import get_embedding_service
from services.faiss_service import get_faiss_service
from services.search_service import get_search_service
from db.metadata_store import get_metadata_store
from utils.preprocessing import preprocess_image
from utils.color import get_color_histogram

# Global service instances (initialized in lifespan)
embedding_service = None  # DINOv2 embedding generator
faiss_service = None      # FAISS index manager
search_service = None     # Search and ranking logic
metadata_store = None     # Image metadata storage


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown lifecycle.
    
    Startup:
        - Load DINOv2 model
        - Initialize FAISS indexes (load from disk or create new)
        - Load metadata store
    
    Shutdown:
        - Save FAISS indexes to disk
        - Save metadata to JSON
    """
    global embedding_service, faiss_service, search_service, metadata_store
    
    # Startup
    print("Initializing services...")
    embedding_service = get_embedding_service()
    faiss_service = get_faiss_service()
    search_service = get_search_service()
    metadata_store = get_metadata_store()
    print(f"Services initialized. Current index size: {faiss_service.get_size()}")
    
    yield
    
    # Shutdown
    print("Saving indexes...")
    faiss_service.save()
    metadata_store.save()
    print("Services shutdown complete")


app = FastAPI(
    title="Jewellery Image Search API",
    description="Production-ready API for jewellery similarity search",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (for development)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure uploads directory exists
uploads_dir = Path(config.DATA_DIR) / "uploads"
uploads_dir.mkdir(parents=True, exist_ok=True)



def read_image_from_bytes(contents: bytes) -> np.ndarray:
    """Read image from bytes and convert to RGB."""
    try:
        image = cv2.imdecode(np.frombuffer(contents, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Could not decode image")
        # Convert BGR to RGB
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return image
    except Exception as e:
        raise ValueError(f"Image reading failed: {str(e)}")


@app.post("/upload")
async def upload_image(file: UploadFile = File(...)):
    """
    Upload and index an image.
    
    Returns:
        - image_id: Unique identifier for the image
        - filename: Original filename
        - index_position: Position in FAISS index
        - timestamp: When image was added
    """
    try:
        # Read file
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file")
        
        # Read image
        image = read_image_from_bytes(contents)
        
        # Preprocess
        image_resized, chain_region, pendant_region = preprocess_image(image)
        
        # Generate embeddings
        shape_embedding = embedding_service.get_embedding(chain_region)
        pendant_embedding = embedding_service.get_embedding(pendant_region)
        
        # Generate color histogram
        color_histogram = get_color_histogram(image_resized)
        
        # Add to FAISS indexes
        faiss_index = faiss_service.add_vectors(shape_embedding, pendant_embedding)
        
        # Generate unique ID
        image_id = str(uuid.uuid4())
        
        # Save image file locally
        file_ext = Path(file.filename).suffix.lower() if file.filename else ".jpg"
        image_filename = f"{image_id}{file_ext}"
        image_path = uploads_dir / image_filename
        
        # Save using OpenCV
        image_bgr = cv2.cvtColor(image_resized, cv2.COLOR_RGB2BGR)
        cv2.imwrite(str(image_path), image_bgr)
        
        # Store metadata
        metadata_store.add_image(
            image_id=image_id,
            filename=file.filename,
            color_vec=color_histogram.tolist(),
            image_path=str(image_path),
            shape_vec=shape_embedding.tolist(),
            pendant_vec=pendant_embedding.tolist()
        )
        metadata_store.add_index_mapping(image_id, faiss_index)
        
        # Save changes
        faiss_service.save()
        metadata_store.save()
        
        return {
            "status": "success",
            "image_id": image_id,
            "filename": file.filename,
            "index_position": faiss_index,
            "total_indexed": faiss_service.get_size()
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/search")
async def search_image(
    file: UploadFile = File(...),
    shape_weight: float = Form(None),
    pendant_weight: float = Form(None),
    color_weight: float = Form(None),
    confidence_threshold: float = Form(0.0)
):
    """
    Search for similar images.
    
    Form Parameters:
        shape_weight: Custom weight for shape similarity (0-1)
        pendant_weight: Custom weight for pendant similarity (0-1)
        color_weight: Custom weight for color similarity (0-1)
        confidence_threshold: Minimum confidence score to include results (0-1, default: 0.0)
    
    Returns:
        - results: List of similar images with scores above threshold
        - query_info: Metadata about the query
    """
    try:
        if faiss_service.get_size() == 0:
            return {
                "status": "success",
                "results": [],
                "message": "No images indexed yet"
            }
        
        # Read file
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Empty file")
        
        # Read image
        image = read_image_from_bytes(contents)
        
        # Preprocess
        image_resized, chain_region, pendant_region = preprocess_image(image)
        
        # Generate embeddings
        shape_embedding = embedding_service.get_embedding(chain_region)
        pendant_embedding = embedding_service.get_embedding(pendant_region)
        
        # Generate color histogram
        color_histogram = get_color_histogram(image_resized)
        
        # Search with custom weights
        results = search_service.search(
            shape_embedding,
            pendant_embedding,
            color_histogram,
            shape_weight=shape_weight,
            pendant_weight=pendant_weight,
            color_weight=color_weight
        )
        
        # Filter results by confidence threshold
        print(f"DEBUG: confidence_threshold = {confidence_threshold}, type = {type(confidence_threshold)}")
        print(f"DEBUG: Total results before filtering: {len(results)}")
        filtered_results = [r for r in results if r["score"] >= confidence_threshold]
        print(f"DEBUG: Total results after filtering: {len(filtered_results)}")
        for idx, r in enumerate(filtered_results[:3]):  # Show first 3
            print(f"DEBUG: Result {idx}: score={r['score']}, threshold={confidence_threshold}, passes={r['score'] >= confidence_threshold}")
        
        # Format results
        formatted_results = [
            {
                "rank": idx + 1,
                "image_id": r["image_id"],
                "filename": r["filename"],
                "score": round(r["score"], 4),
                "shape_score": round(r["shape_score"], 4),
                "pendant_score": round(r["pendant_score"], 4),
                "color_score": round(r["color_score"], 4)
            }
            for idx, r in enumerate(filtered_results)
        ]
        
        return {
            "status": "success",
            "results": formatted_results,
            "total_results": len(formatted_results),
            "total_indexed": faiss_service.get_size()
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.get("/status")
async def get_status():
    """Get system status and statistics."""
    return {
        "status": "healthy",
        "total_indexed_images": faiss_service.get_size(),
        "model": config.MODEL_NAME,
        "embedding_dim": config.EMBEDDING_DIM,
        "device": config.DEVICE,
        "weights": {
            "shape": config.WEIGHT_SHAPE,
            "pendant": config.WEIGHT_PENDANT,
            "color": config.WEIGHT_COLOR
        }
    }


@app.get("/images/{image_id}")
async def serve_image(image_id: str):
    """Serve an image file by ID."""
    try:
        metadata = metadata_store.get_image(image_id)
        if not metadata:
            raise HTTPException(status_code=404, detail="Image not found")
        
        image_path = metadata.get("image_path")
        if not image_path or not os.path.exists(image_path):
            # Try to find image in uploads directory
            for ext in ['.jpg', '.png', '.bmp', '.tiff']:
                potential_path = uploads_dir / f"{image_id}{ext}"
                if potential_path.exists():
                    return FileResponse(str(potential_path), media_type="image/jpeg")
            
            raise HTTPException(status_code=404, detail="Image file not found on disk")
        
        # Determine media type from extension
        path_ext = Path(image_path).suffix.lower()
        media_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.bmp': 'image/bmp',
            '.tiff': 'image/tiff'
        }
        media_type = media_types.get(path_ext, 'application/octet-stream')
        
        return FileResponse(image_path, media_type=media_type)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error serving image: {str(e)}")


@app.get("/images")
async def list_images(limit: int = 100, offset: int = 0):
    """List indexed images with metadata."""
    all_images = metadata_store.get_all_images()
    
    # Apply pagination
    image_items = list(all_images.items())[offset:offset + limit]
    
    formatted_images = [
        {
            "image_id": img_id,
            "filename": metadata.get("filename", "unknown"),
            "added_at": metadata.get("added_at"),
        }
        for img_id, metadata in image_items
    ]
    
    return {
        "status": "success",
        "images": formatted_images,
        "total": len(all_images),
        "offset": offset,
        "limit": limit
    }


@app.delete("/images/{image_id}")
async def delete_image(image_id: str):
    """Delete an indexed image (note: does not remove from FAISS index, only metadata)."""
    try:
        metadata_store.delete_image(image_id)
        return {
            "status": "success",
            "message": f"Image {image_id} removed from metadata"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reindex")
async def reindex():
    """Clear all indexes (use with batch_index.py to rebuild)."""
    try:
        faiss_service.clear()
        metadata_store.clear()
        faiss_service.save()
        metadata_store.save()
        return {
            "status": "success",
            "message": "All indexes cleared. Ready for reindexing with batch_index.py"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api")
async def api_root():
    """API documentation."""
    return {
        "name": "Jewellery Image Search API",
        "version": "1.0.0",
        "endpoints": {
            "POST /upload": "Upload and index a new image",
            "POST /search": "Search for similar images",
            "GET /status": "Get system status",
            "GET /images": "List all indexed images",
            "GET /images/{image_id}": "Serve image file",
            "DELETE /images/{image_id}": "Delete image metadata",
            "POST /reindex": "Clear all indexes"
        },
        "ui": "/",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }


# Mount frontend static files at the end (after all routes are defined)
frontend_path = Path(__file__).parent / "frontend"
if frontend_path.exists():
    try:
        app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")
    except Exception as e:
        print(f"Warning: Could not mount frontend: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


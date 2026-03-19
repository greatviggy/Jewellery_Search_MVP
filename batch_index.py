"""Batch indexing script for bulk processing of image collections.

This script processes directories of images, generating embeddings and
building FAISS indexes for efficient similarity search.

Usage:
    python batch_index.py /path/to/images

Steps for each image:
    1. Read and validate image file
    2. Preprocess: resize, split into chain/pendant
    3. Generate embeddings: DINOv2 for chain and pendant
    4. Extract color features: HSV histogram
    5. Add to FAISS indexes
    6. Store metadata

Output:
    - Updates data/indexes/shape_index.faiss
    - Updates data/indexes/pendant_index.faiss
    - Updates data/metadata.json
"""

import os
import cv2
import argparse
import uuid
from pathlib import Path
from tqdm import tqdm

import config
from services.embedding_service import get_embedding_service
from services.faiss_service import get_faiss_service
from db.metadata_store import get_metadata_store
from utils.preprocessing import preprocess_image
from utils.color import get_color_histogram


def index_images(image_dir: str) -> None:
    """Index all images in a directory and build FAISS indexes.
    
    Walks through directory, identifies valid image files, generates
    embeddings, and adds to FAISS indexes. Handles errors gracefully.
    
    Args:
        image_dir: Path to directory containing image files
    
    Supported formats: .jpg, .jpeg, .png, .bmp, .tiff
    """
    image_dir = Path(image_dir)
    if not image_dir.exists():
        print(f"Error: Directory {image_dir} does not exist")
        return
    
    # Initialize services
    # Get singleton instances that manage embeddings, indexes, and metadata
    embedding_service = get_embedding_service()
    faiss_service = get_faiss_service()
    metadata_store = get_metadata_store()
    
    # Identify all image files (case-insensitive extension matching)
    image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff'}
    image_files = [
        f for f in image_dir.iterdir()
        if f.is_file() and f.suffix.lower() in image_extensions
    ]
    
    if not image_files:
        print(f"No images found in {image_dir}")
        return
    
    print(f"Found {len(image_files)} images to index")
    
    failed_images = []
    
    # Process each image
    for image_path in tqdm(image_files, desc="Indexing images"):
        try:
            # Read image
            image = cv2.imread(str(image_path))
            if image is None:
                print(f"  Warning: Failed to read {image_path.name}")
                failed_images.append(str(image_path))
                continue
            
            # Convert BGR to RGB
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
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
            
            # Store metadata
            metadata_store.add_image(
                image_id=image_id,
                filename=image_path.name,
                color_vec=color_histogram.tolist(),
                image_path=str(image_path),
                shape_vec=shape_embedding.tolist(),
                pendant_vec=pendant_embedding.tolist()
            )
            metadata_store.add_index_mapping(image_id, faiss_index)
            
        except Exception as e:
            print(f"  Error processing {image_path.name}: {e}")
            failed_images.append(str(image_path))
    
    # Save indexes and metadata
    faiss_service.save()
    metadata_store.save()
    
    # Summary
    print(f"\n✓ Indexed: {len(image_files) - len(failed_images)} images")
    if failed_images:
        print(f"✗ Failed: {len(failed_images)} images")
        for f in failed_images:
            print(f"  - {f}")
    
    print(f"\nIndexes saved to: {config.INDEXES_DIR}")
    print(f"Metadata saved to: {config.METADATA_DB}")
    print(f"Total vectors in index: {faiss_service.get_size()}")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Batch index images for similarity search"
    )
    parser.add_argument(
        "image_dir",
        help="Directory containing images to index"
    )
    
    args = parser.parse_args()
    
    print("=" * 50)
    print("Batch Image Indexing")
    print("=" * 50)
    print(f"Image directory: {args.image_dir}")
    print(f"Model: {config.MODEL_NAME}")
    print(f"Device: {config.DEVICE}")
    print("=" * 50)
    
    index_images(args.image_dir)


if __name__ == "__main__":
    main()

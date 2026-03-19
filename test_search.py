#!/usr/bin/env python
"""Test script to debug search issue."""
import json
import cv2
import numpy as np
from services.embedding_service import get_embedding_service
from services.faiss_service import get_faiss_service
from services.search_service import get_search_service
from db.metadata_store import get_metadata_store
from utils.preprocessing import preprocess_image
from utils.color import get_color_histogram

# Load metadata to find the image
metadata = json.load(open('data/metadata.json'))
images = metadata['images']
index_mapping = metadata['index_mapping']

# Find the target image
target_image_id = None
target_filename = None
target_faiss_index = None

for image_id, img_data in images.items():
    if 'CGL24GMAL00920' in img_data['filename']:
        target_image_id = image_id
        target_filename = img_data['filename']
        target_faiss_index = index_mapping.index(image_id) if image_id in index_mapping else -1
        break

print(f"Target Image Found:")
print(f"  Filename: {target_filename}")
print(f"  Image ID: {target_image_id}")
print(f"  FAISS Index: {target_faiss_index}")
print(f"  Total indexed: {len(index_mapping)}")
print()

# Initialize services
embedding_service = get_embedding_service()
faiss_service = get_faiss_service()
search_service = get_search_service()
metadata_store = get_metadata_store()

# Reconstruct the image and search with it
image_path = f"data/images/{target_filename}"
print(f"Loading image: {image_path}")

image = cv2.imread(image_path)
if image is None:
    print(f"ERROR: Could not read image")
    exit(1)

# Convert BGR to RGB
image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
image_resized, chain_region, pendant_region = preprocess_image(image)

# Generate embeddings
print("Generating embeddings...")
shape_embedding = embedding_service.get_embedding(chain_region)
pendant_embedding = embedding_service.get_embedding(pendant_region)
color_histogram = get_color_histogram(image_resized)

print(f"Shape embedding shape: {shape_embedding.shape}")
print(f"Pendant embedding shape: {pendant_embedding.shape}")
print(f"Color histogram shape: {color_histogram.shape}")
print()

# Search
print("Searching...")
results = search_service.search(shape_embedding, pendant_embedding, color_histogram)

print(f"Total results returned: {len(results)}")
print()

# Check if target image is in results
found = False
for idx, result in enumerate(results):
    print(f"{idx+1}. {result['filename']}")
    print(f"   Image ID: {result['image_id']}")
    print(f"   Score: {result['score']:.4f}")
    if result['image_id'] == target_image_id:
        found = True
        print(f"   ✓ THIS IS OUR IMAGE")
    print()

if not found:
    print(f"✗ Target image NOT FOUND in results!")
    
    # Check if it's in the FAISS index at least
    print(f"\nDirect FAISS test:")
    print(f"FAISS index size: {faiss_service.get_size()}")
    
    # Try to reconstruct the vector from the target index
    if target_faiss_index >= 0 and target_faiss_index < faiss_service.get_size():
        print(f"Attempting to reconstruct vector at position {target_faiss_index}...")
        try:
            stored_shape = faiss_service.reconstruct_vector("shape", target_faiss_index)
            stored_pendant = faiss_service.reconstruct_vector("pendant", target_faiss_index)
            if stored_shape is not None:
                print(f"✓ Shape vector reconstructed successfully")
                # Check similarity
                sim = np.dot(shape_embedding, stored_shape)
                print(f"  Self-similarity: {sim:.4f}")
            else:
                print(f"✗ Failed to reconstruct shape vector")
        except Exception as e:
            print(f"✗ Error during reconstruction: {e}")

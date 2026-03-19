"""Global configuration module for jewellery search system.

This module centralizes all configurable parameters:
- Model architecture and device selection
- Index paths and storage locations
- Search hyperparameters (weights, retrieval count)
- Image preprocessing settings

All paths and parameters should be modified here rather than in individual modules.
"""

import os
from pathlib import Path

# ============================================================================
# DIRECTORY STRUCTURE
# ============================================================================

BASE_DIR = Path(__file__).parent  # Project root directory
DATA_DIR = BASE_DIR / "data"       # All data (images, indexes, metadata)
MODELS_DIR = BASE_DIR / "models"   # Cached model files (e.g., DINOv2)
INDEXES_DIR = DATA_DIR / "indexes" # FAISS index files
METADATA_DB = DATA_DIR / "metadata.json"  # Image metadata storage

# Ensure directories exist at startup
DATA_DIR.mkdir(exist_ok=True)
MODELS_DIR.mkdir(exist_ok=True)
INDEXES_DIR.mkdir(exist_ok=True)

# ============================================================================
# MODEL CONFIGURATION
# ============================================================================

MODEL_NAME = "facebook/dinov2-base"  # DINOv2 base model (ViT-B)
EMBEDDING_DIM = 768  # Output dimension of DINOv2-base (fixed)
DEVICE = "cuda" if os.getenv("USE_CUDA", "0") == "1" else "cpu"  # GPU/CPU selection

# ============================================================================
# IMAGE PREPROCESSING
# ============================================================================

IMAGE_SIZE = 384  # Fixed input size for DINOv2 (must be 384 or 518)
# ImageNet normalization statistics (used in most vision models)
NORMALIZE_MEAN = [0.485, 0.456, 0.406]  # R, G, B channel means
NORMALIZE_STD = [0.229, 0.224, 0.225]   # R, G, B channel standard deviations

# ============================================================================
# FAISS INDEX PATHS
# ============================================================================

# Separate indexes for different jewellery components:
FAISS_INDEX_SHAPE = str(INDEXES_DIR / "shape_index.faiss")      # Chain/shape embeddings
FAISS_INDEX_PENDANT = str(INDEXES_DIR / "pendant_index.faiss")  # Pendant embeddings
FAISS_INDEX_MAPPING = str(INDEXES_DIR / "index_mapping.json")   # FAISS index -> image_id mapping

# ============================================================================
# SEARCH PARAMETERS
# ============================================================================

TOP_K_INITIAL = 50  # Initial retrieval count from shape index (stage 1)
TOP_K_FINAL = 5     # Final results returned to user (after re-ranking in stage 2)

# Weighted scoring for similarity computation (must sum to 1.0)
# - Shape: Focuses on structure (chain, pendant outline)
# - Pendant: Focuses on pendant-specific features
# - Color: HSV color histogram similarity
WEIGHT_SHAPE = 0.5    # Weight for shape similarity score
WEIGHT_PENDANT = 0.4  # Weight for pendant similarity score
WEIGHT_COLOR = 0.1    # Weight for color similarity score

# ============================================================================
# COLOR HISTOGRAM CONFIGURATION
# ============================================================================

COLOR_HIST_BINS = 16  # HSV histogram bins per channel (H, S, V)
# Total histogram size = BINS^3 = 16^3 = 4096 features

# ============================================================================
# IMAGE REGION SPLITTING
# ============================================================================

# Jewellery items are split into chain and pendant regions for separate analysis
CHAIN_RATIO = 0.6    # Top 60% of image used for chain embedding
PENDANT_RATIO = 0.4  # Bottom 40% of image used for pendant embedding

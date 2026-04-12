"""Configuration module for production settings."""
import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
INDEXES_DIR = DATA_DIR / "indexes"
METADATA_DB = DATA_DIR / "metadata.json"

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)
MODELS_DIR.mkdir(exist_ok=True)
INDEXES_DIR.mkdir(exist_ok=True)

# Model configuration
MODEL_NAME = "facebook/dinov2-base"  # DINOv2 base model
EMBEDDING_DIM = 768  # DINOv2 base output dimension
DEVICE = "cuda" if os.getenv("USE_CUDA", "0") == "1" else "cpu"

# Image preprocessing
IMAGE_SIZE = 384
NORMALIZE_MEAN = [0.485, 0.456, 0.406]
NORMALIZE_STD = [0.229, 0.224, 0.225]

# FAISS configuration
FAISS_INDEX_SHAPE = str(INDEXES_DIR / "shape_index.faiss")
FAISS_INDEX_PENDANT = str(INDEXES_DIR / "pendant_index.faiss")
FAISS_INDEX_MAPPING = str(INDEXES_DIR / "index_mapping.json")

# Search configuration
TOP_K_INITIAL = 50  # Initial retrieval from shape index
TOP_K_FINAL = 5  # Final results returned

# Similarity weights (must sum to 1.0)
# Prioritize shape for structural features (row count, design pattern)
WEIGHT_SHAPE = 0.5
WEIGHT_PENDANT = 0.2
WEIGHT_COLOR = 0.3

# Color histogram configuration
COLOR_HIST_BINS = 40  # LAB histogram bins per channel (balanced discriminativeness)

# Minimum color similarity threshold - pieces with different colors are filtered out
MIN_COLOR_SIMILARITY = 0.75  # If color score is below 75%, exclude from results (strict color matching)

# Image crop ratios (chain vs pendant)
CHAIN_RATIO = 0.6  # Top 60% for chain
PENDANT_RATIO = 0.4  # Bottom 40% for pendant

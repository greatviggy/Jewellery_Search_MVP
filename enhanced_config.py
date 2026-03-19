"""Enhanced configuration for new features (backward compatible).

This module provides feature flags and weights for the new improvements:
1. Enhanced color features (LAB + dominant colors)
2. Texture detection
3. Ensemble embeddings
4. Improved region extraction

Design:
- All features DISABLED (False) by default
- Zero weight by default when enabled
- Can be toggled via environment variables
- Doesn't affect existing config.py

Usage:
    import enhanced_config as econfig
    
    # Check if feature is enabled
    if econfig.ENABLE_TEXTURE_FEATURES:
        # Use texture detection
        pass
    
    # Check weights (zero by default)
    lab_weight = econfig.WEIGHT_LAB_COLOR  # 0.0
    texture_weight = econfig.WEIGHT_TEXTURE  # 0.0
"""

import os

# ============================================================================
# FEATURE FLAGS (all disabled by default - zero impact on existing system)
# ============================================================================

# Enhanced color features: LAB color space + dominant colors + metal tone
ENABLE_ENHANCED_COLORS = os.getenv("ENABLE_ENHANCED_COLORS", "false").lower() == "true"

# Texture and finish detection: Polished vs matte, patterns, etc
ENABLE_TEXTURE_DETECTION = os.getenv("ENABLE_TEXTURE_DETECTION", "false").lower() == "true"

# Ensemble embeddings: Multiple model embeddings combined
ENABLE_ENSEMBLE_EMBEDDING = os.getenv("ENABLE_ENSEMBLE_EMBEDDING", "false").lower() == "true"

# Improved region extraction: Better chain/pendant/gem separation
ENABLE_IMPROVED_REGIONS = os.getenv("ENABLE_IMPROVED_REGIONS", "false").lower() == "true"

# ============================================================================
# FEATURE WEIGHTS (all zero by default - no impact on scoring)
# ============================================================================

# When enabled, control how much each new feature contributes to search scores
# Range: [0.0, 1.0], default: 0.0 (no contribution)

# LAB color similarity weight (0.0 = disabled, existing HSV used)
WEIGHT_LAB_COLOR = float(os.getenv("WEIGHT_LAB_COLOR", "0.0"))

# Texture similarity weight (0.0 = disabled)
WEIGHT_TEXTURE = float(os.getenv("WEIGHT_TEXTURE", "0.0"))

# Ensemble embedding weight (0.0 = disabled, existing DINOv2-base used)
WEIGHT_ENSEMBLE = float(os.getenv("WEIGHT_ENSEMBLE", "0.0"))

# Dominant colors weight (combined with LAB color features)
WEIGHT_DOMINANT_COLORS = float(os.getenv("WEIGHT_DOMINANT_COLORS", "0.0"))

# Metal tone weight (specialized for jewelry metals)
WEIGHT_METAL_TONE = float(os.getenv("WEIGHT_METAL_TONE", "0.0"))

# ============================================================================
# ENSEMBLE EMBEDDING WEIGHTS (if enabled)
# ============================================================================

# How to combine multiple model embeddings
# Must sum to 1.0

ENSEMBLE_WEIGHT_BASE = float(os.getenv("ENSEMBLE_WEIGHT_BASE", "0.5"))  # DINOv2-base
ENSEMBLE_WEIGHT_LARGE = float(os.getenv("ENSEMBLE_WEIGHT_LARGE", "0.3"))  # DINOv2-large
ENSEMBLE_WEIGHT_RESNET = float(os.getenv("ENSEMBLE_WEIGHT_RESNET", "0.2"))  # ResNet-50

# ============================================================================
# TEXTURE DETECTION SETTINGS
# ============================================================================

# Edge density threshold for finish classification
TEXTURE_EDGE_DENSITY_POLISHED = float(os.getenv("TEXTURE_EDGE_DENSITY_POLISHED", "0.1"))
TEXTURE_EDGE_DENSITY_SATIN = float(os.getenv("TEXTURE_EDGE_DENSITY_SATIN", "0.25"))

# ============================================================================
# REGION EXTRACTION SETTINGS
# ============================================================================

# Adaptive region extraction options
use_adaptive_regions = os.getenv("USE_ADAPTIVE_REGIONS", "false").lower() == "true"

# ============================================================================
# ROTATION NORMALIZATION SETTINGS
# ============================================================================

# Detect and correct tilted jewelry images for better matching
# Disabled by default (zero impact on existing system)
ENABLE_ROTATION_NORMALIZATION = os.getenv(
    "ENABLE_ROTATION_NORMALIZATION", 
    "false"
).lower() == "true"

# Maximum angle to correct (degrees). Angles beyond this are treated as
# intentional poses and not corrected. Default: 45°
ROTATION_MAX_ANGLE = float(os.getenv("ROTATION_MAX_ANGLE", "45.0"))

# Background color for padding when rotating (RGB in cv2: BGR)
# White: (255, 255, 255) - default for jewelry
ROTATION_BACKGROUND_COLOR = tuple(
    int(x) for x in os.getenv("ROTATION_BACKGROUND_COLOR", "255,255,255").split(",")
)

# weight for rotation penalty in ranking (if enabled alongside other features)
# Used to slightly prefer images that didn't require rotation correction
WEIGHT_ROTATION_PENALTY = float(os.getenv("WEIGHT_ROTATION_PENALTY", "0.0"))

# ============================================================================
# QUICKSTART CONFIGS (commented examples)
# ============================================================================

# To enable ALL new features with reasonable defaults, set environment variables:
"""
# Enable all features
ENABLE_ENHANCED_COLORS=true
ENABLE_TEXTURE_DETECTION=true
ENABLE_ENSEMBLE_EMBEDDING=true
ENABLE_IMPROVED_REGIONS=true

# Set feature weights (these are additive to existing scoring)
WEIGHT_LAB_COLOR=0.1        # Add 10% LAB color bonus
WEIGHT_TEXTURE=0.05         # Add 5% texture bonus
WEIGHT_ENSEMBLE=0.1         # Add 10% ensemble bonus

# Or in code:
import enhanced_config as econfig
econfig.ENABLE_ENHANCED_COLORS = True
econfig.WEIGHT_LAB_COLOR = 0.1
"""

def get_enabled_features() -> dict:
    """Get summary of all enabled features.
    
    Returns:
        Dict with boolean flags for each feature
    """
    return {
        'enhanced_colors': ENABLE_ENHANCED_COLORS,
        'texture_detection': ENABLE_TEXTURE_DETECTION,
        'ensemble_embedding': ENABLE_ENSEMBLE_EMBEDDING,
        'improved_regions': ENABLE_IMPROVED_REGIONS,
        'rotation_normalization': ENABLE_ROTATION_NORMALIZATION,
    }


def get_active_weights() -> dict:
    """Get summary of all non-zero weights.
    
    Returns:
        Dict with weight values (excludes zero weights)
    """
    return {
        'lab_color': WEIGHT_LAB_COLOR if WEIGHT_LAB_COLOR > 0 else None,
        'texture': WEIGHT_TEXTURE if WEIGHT_TEXTURE > 0 else None,
        'ensemble': WEIGHT_ENSEMBLE if WEIGHT_ENSEMBLE > 0 else None,
        'dominant_colors': WEIGHT_DOMINANT_COLORS if WEIGHT_DOMINANT_COLORS > 0 else None,
        'metal_tone': WEIGHT_METAL_TONE if WEIGHT_METAL_TONE > 0 else None,
        'rotation_penalty': WEIGHT_ROTATION_PENALTY if WEIGHT_ROTATION_PENALTY > 0 else None,
    }


def is_enhanced_mode() -> bool:
    """Check if any enhanced features are enabled.
    
    Returns:
        True if any feature or weight is active
    """
    has_feature = any(get_enabled_features().values())
    has_weight = any(w is not None for w in get_active_weights().values())
    return has_feature or has_weight

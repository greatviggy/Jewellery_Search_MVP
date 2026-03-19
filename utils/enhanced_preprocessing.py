"""Enhanced preprocessing with support for new features (backward compatible).

This module extends preprocessing.py with optional computation of:
1. Enhanced color features (LAB, dominant colors, metal tone)
2. Texture/finish descriptors
3. Ensemble embeddings
4. Improved region extraction

Key Design:
- All new features are OPTIONAL and stored separately
- Existing preprocessing still works unchanged
- No breaking changes to API
- Features only computed if requested

Usage:
    # Old way (still works):
    image_resized, chain_region, pendant_region = preprocess_image(image)
    
    # New way (with additional features):
    features = preprocess_image_enhanced(image, compute_all=True)
    features['shape_vec']  # Original embedding
    features['lab_hist']  # New: LAB color
    features['texture']  # New: Texture descriptor
    features['ensemble']  # New: Multi-model embedding
    features['regions_improved']  # New: Better segmentation
"""

import cv2
import numpy as np
from typing import Tuple, Dict
import config


def preprocess_image_enhanced(
    image: np.ndarray,
    compute_colors: bool = True,
    compute_texture: bool = True,
    compute_ensemble: bool = False,
    compute_regions: bool = True
) -> Dict:
    """Enhanced preprocessing with optional advanced features (backward compatible).
    
    Extends basic preprocessing to include:
    - Advanced color features (LAB, dominant colors, metal tone)
    - Texture descriptors (finish, sparkle, patterns)
    - Ensemble embeddings (multiple models)
    - Improved region segmentation
    
    All features are optional and can be disabled for performance.
    Original preprocessing still included and works unchanged.
    
    Args:
        image: Input image (BGR or RGB)
        compute_colors: Extract enhanced color features [default: True]
        compute_texture: Extract texture descriptors [default: True]
        compute_ensemble: Generate ensemble embeddings [default: False, slower]
        compute_regions: Use improved region extraction [default: True]
    
    Returns:
        Dict with keys:
            # Original (always present):
            - 'image': Resized full image (384, 384, 3)
            - 'chain_region': Chain region (top 60%)
            - 'pendant_region': Pendant region (bottom 40%)
            
            # Optional color features:
            - 'color_features': Dict with hsv_hist, lab_hist, dominant_colors, metal_tone
            
            # Optional texture features:
            - 'texture_features': Dict with edge_density, lbp_hist, texture_descriptor, finishes
            
            # Optional ensemble embeddings (for later use in embedding computation):
            - 'use_ensemble': Boolean flag for embedding service
            
            # Optional improved regions:
            - 'regions_improved': Dict with adaptive chain/pendant/gems
    
    Note:
        Embeddings are computed separately by embedding service.
        This function only provides region information for embedding computation.
    """
    from utils.preprocessing import preprocess_image
    
    # Ensure we have valid image
    if image is None or image.size == 0:
        raise ValueError("Invalid image provided")
    
    # Convert BGR to RGB if needed
    if len(image.shape) == 3 and image.shape[2] == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # Original preprocessing (always done)
    image_resized, chain_region, pendant_region = preprocess_image(image)
    
    result = {
        'image': image_resized,
        'chain_region': chain_region,
        'pendant_region': pendant_region,
    }
    
    # Optional: Enhanced color features
    if compute_colors:
        try:
            from utils.enhanced_color import get_enhanced_color_features
            result['color_features'] = get_enhanced_color_features(image_resized)
        except Exception as e:
            print(f"Warning: Could not compute enhanced color features: {e}")
    
    # Optional: Texture features
    if compute_texture:
        try:
            from utils.texture_detection import get_finish_classification
            result['texture_features'] = get_finish_classification(image_resized)
        except Exception as e:
            print(f"Warning: Could not compute texture features: {e}")
    
    # Optional: Ensemble embedding flag
    if compute_ensemble:
        result['use_ensemble'] = True
    else:
        result['use_ensemble'] = False
    
    # Optional: Improved region extraction
    if compute_regions:
        try:
            from utils.improved_regions import get_improved_regions
            result['regions_improved'] = get_improved_regions(image_resized)
        except Exception as e:
            print(f"Warning: Could not compute improved regions: {e}")
    
    return result


def prepare_metadata_with_new_features(
    preprocess_result: Dict,
    shape_embedding: np.ndarray,
    pendant_embedding: np.ndarray,
    filename: str = None
) -> Dict:
    """Prepare metadata dict with all features for storage (backward compatible).
    
    Takes preprocessing results and embeddings, creates metadata dict
    that includes both old and new features.
    
    Args:
        preprocess_result: Result from preprocess_image_enhanced()
        shape_embedding: Shape/chain embedding vector
        pendant_embedding: Pendant embedding vector
        filename: Original filename (optional)
    
    Returns:
        Metadata dict ready for storage. Includes:
            - Original fields: shape_vec, pendant_vec, color_vec, filename
            - New optional fields: only if computed
    """
    metadata = {
        'filename': filename or 'unknown',
        'shape_vec': shape_embedding.tolist() if hasattr(shape_embedding, 'tolist') else shape_embedding,
        'pendant_vec': pendant_embedding.tolist() if hasattr(pendant_embedding, 'tolist') else pendant_embedding,
    }
    
    # Add original color features (always present for backward compatibility)
    # This preserves existing search functionality
    orig_color = preprocess_result.get('color_features', {}).get('hsv_hist')
    if orig_color is not None:
        metadata['color_vec'] = orig_color.tolist() if hasattr(orig_color, 'tolist') else orig_color
    
    # Add enhanced color features (optional)
    if 'color_features' in preprocess_result:
        color_feats = preprocess_result['color_features']
        if 'lab_hist' in color_feats:
            metadata['lab_hist'] = color_feats['lab_hist'].tolist() if hasattr(color_feats['lab_hist'], 'tolist') else color_feats['lab_hist']
        if 'dominant_colors' in color_feats:
            metadata['dominant_colors'] = color_feats['dominant_colors'].tolist() if hasattr(color_feats['dominant_colors'], 'tolist') else color_feats['dominant_colors']
        if 'metal_tone' in color_feats:
            metadata['metal_tone'] = color_feats['metal_tone'].tolist() if hasattr(color_feats['metal_tone'], 'tolist') else color_feats['metal_tone']
    
    # Add texture features (optional)
    if 'texture_features' in preprocess_result:
        texture_feats = preprocess_result['texture_features']
        metadata['texture'] = {
            'edge_density': float(texture_feats.get('edge_density', 0)),
            'likely_finishes': texture_feats.get('likely_finishes', []),
            'lbp_histogram': texture_feats.get('lbp_histogram').tolist() if hasattr(texture_feats.get('lbp_histogram'), 'tolist') else texture_feats.get('lbp_histogram'),
            'descriptor': texture_feats.get('texture_descriptor').tolist() if hasattr(texture_feats.get('texture_descriptor'), 'tolist') else texture_feats.get('texture_descriptor')
        }
    
    # Add ensemble embedding info (optional, actual embeddings stored separately)
    if preprocess_result.get('use_ensemble'):
        metadata['ensemble_enabled'] = True
    
    # Add improved regions info (optional)
    if 'regions_improved' in preprocess_result:
        regions = preprocess_result['regions_improved']
        metadata['regions'] = {
            'chain_ratio': float(regions.get('chain_ratio', 0.6)),
            'gemstones_count': int(regions.get('gemstones', {}).get('count', 0))
        }
    
    return metadata

"""Integration helper for all enhanced features.

This module provides a simple API to use all new features in the main app:
- Automatic feature detection based on enhanced_config
- Unified preprocessing pipeline
- Unified search pipeline
- Backward compatible (works with original code unchanged)

Design:
- Check feature flags at runtime
- Only load/compute features that are enabled
- Fall back to original code if features disabled
- Zero overhead if features disabled

Usage:
    from utils.feature_integration import process_image_with_features
    
    # Returns both original and new features
    features = process_image_with_features(image)
    
    # Use in search
    from utils.feature_integration import search_with_features
    results = search_with_features(shape_vec, pendant_vec, color_vec, image_id)
"""

import numpy as np
from typing import Dict, Optional
import enhanced_config as econfig
from utils.enhanced_preprocessing import preprocess_image_enhanced, prepare_metadata_with_new_features


def process_image_with_features(image: np.ndarray) -> Dict:
    """Process image with conditional feature extraction.
    
    Based on enhanced_config settings, extracts features that are enabled.
    Always returns original preprocessing, optionally adds new features.
    
    Args:
        image: RGB input image
    
    Returns:
        Dict with all available features:
            - Original: image, chain_region, pendant_region
            - Optional: color_features, texture_features, regions_improved, rotation info, etc
    """
    # Determine which features to compute
    compute_colors = econfig.ENABLE_ENHANCED_COLORS
    compute_texture = econfig.ENABLE_TEXTURE_DETECTION
    compute_ensemble = econfig.ENABLE_ENSEMBLE_EMBEDDING
    compute_regions = econfig.ENABLE_IMPROVED_REGIONS
    apply_rotation = econfig.ENABLE_ROTATION_NORMALIZATION
    
    # Process image with requested features
    features = preprocess_image_enhanced(
        image,
        compute_colors=compute_colors,
        compute_texture=compute_texture,
        compute_ensemble=compute_ensemble,
        compute_regions=compute_regions,
        apply_rotation_normalization=apply_rotation,
        rotation_max_angle=econfig.ROTATION_MAX_ANGLE
    )
    
    # Add feature availability info
    features['enhanced_mode'] = econfig.is_enhanced_mode()
    features['active_features'] = econfig.get_enabled_features()
    features['active_weights'] = econfig.get_active_weights()
    
    return features


def prepare_metadata_for_storage(
    preprocessing_result: Dict,
    shape_embedding: np.ndarray,
    pendant_embedding: np.ndarray,
    filename: str = None
) -> Dict:
    """Prepare metadata for storage with new features (if enabled).
    
    Args:
        preprocessing_result: Result from process_image_with_features()
        shape_embedding: Shape/chain embedding
        pendant_embedding: Pendant embedding
        filename: Original filename
    
    Returns:
        Metadata dict ready for storage
    """
    return prepare_metadata_with_new_features(
        preprocessing_result,
        shape_embedding,
        pendant_embedding,
        filename
    )


def search_with_features(
    search_service,
    shape_vec: np.ndarray,
    pendant_vec: np.ndarray,
    color_vec: np.ndarray,
    shape_weight: Optional[float] = None,
    pendant_weight: Optional[float] = None,
    color_weight: Optional[float] = None,
    # Optional new feature vectors (from preprocessing)
    lab_color_vec: Optional[np.ndarray] = None,
    texture_vec: Optional[np.ndarray] = None,
    ensemble_vec: Optional[np.ndarray] = None
) -> list:
    """Search using all available features (if enabled).
    
    Automatically uses enhanced search if features are configured,
    otherwise falls back to original search.
    
    Args:
        search_service: SearchService instance
        shape_vec: Shape embedding
        pendant_vec: Pendant embedding
        color_vec: HSV color histogram
        shape_weight: Custom shape weight
        pendant_weight: Custom pendant weight
        color_weight: Custom color weight
        lab_color_vec: LAB color histogram (optional)
        texture_vec: Texture descriptor (optional)
        ensemble_vec: Ensemble embedding (optional)
    
    Returns:
        List of search results (original or enhanced format)
    """
    # Check if we should use enhanced search
    if not econfig.is_enhanced_mode() or \
       (lab_color_vec is None and texture_vec is None and ensemble_vec is None):
        # Use original search
        return search_service.search(shape_vec, pendant_vec, color_vec, shape_weight, pendant_weight, color_weight)
    
    # Use enhanced search if available
    try:
        from services.enhanced_search_service import get_enhanced_search_service
        enhanced_service = get_enhanced_search_service()
        
        return enhanced_service.search_enhanced(
            shape_vec, pendant_vec, color_vec,
            shape_weight, pendant_weight, color_weight,
            lab_color_weight=econfig.WEIGHT_LAB_COLOR,
            texture_weight=econfig.WEIGHT_TEXTURE,
            ensemble_weight=econfig.WEIGHT_ENSEMBLE,
            lab_color_vec=lab_color_vec,
            texture_vec=texture_vec,
            ensemble_vec=ensemble_vec
        )
    except Exception as e:
        print(f"Warning: Enhanced search failed, falling back to original: {e}")
        return search_service.search(shape_vec, pendant_vec, color_vec, shape_weight, pendant_weight, color_weight)


def get_embeddings_with_features(
    embedding_service,
    chain_region: np.ndarray,
    pendant_region: np.ndarray,
    use_ensemble: bool = False
) -> Dict:
    """Generate embeddings using ensemble if enabled.
    
    Args:
        embedding_service: EmbeddingService instance
        chain_region: Chain/structure region
        pendant_region: Pendant region
        use_ensemble: Whether to use ensemble (from preprocessing)
    
    Returns:
        Dict with embeddings:
            {
                'shape': chain embedding,
                'pendant': pendant embedding,
                'ensemble_base': ensemble base embedding (if ensemble enabled),
                'ensemble_combined': combined ensemble (if ensemble enabled)
            }
    """
    # Always generate original embeddings
    embeddings = {
        'shape': embedding_service.get_embedding(chain_region),
        'pendant': embedding_service.get_embedding(pendant_region)
    }
    
    # Optionally generate ensemble embeddings
    if use_ensemble and econfig.ENABLE_ENSEMBLE_EMBEDDING:
        try:
            from services.ensemble_embedding_service import get_ensemble_embedding_service
            ensemble_service = get_ensemble_embedding_service()
            
            ensemble_results = ensemble_service.get_ensemble_embedding(chain_region)
            embeddings['ensemble_base'] = ensemble_results.get('base')
            embeddings['ensemble_large'] = ensemble_results.get('large')
            embeddings['ensemble_resnet'] = ensemble_results.get('resnet')
            embeddings['ensemble_combined'] = ensemble_results.get('combined')
        except Exception as e:
            print(f"Warning: Could not generate ensemble embeddings: {e}")
    
    return embeddings


def print_feature_status():
    """Print status of all features and weights (for debugging)."""
    print("\n" + "="*60)
    print("ENHANCED FEATURES STATUS")
    print("="*60)
    
    features = econfig.get_enabled_features()
    print("\nEnabled Features:")
    for feature, enabled in features.items():
        status = "✓ ENABLED" if enabled else "✗ Disabled"
        print(f"  {feature}: {status}")
    
    weights = econfig.get_active_weights()
    active_weights = {k: v for k, v in weights.items() if v is not None}
    
    if active_weights:
        print("\nActive Weights (non-zero):")
        for weight, value in active_weights.items():
            print(f"  {weight}: {value:.3f}")
    else:
        print("\nNo active weights (all features have zero weight)")
    
    mode = "ENHANCED MODE" if econfig.is_enhanced_mode() else "STANDARD MODE"
    print(f"\nOperating Mode: {mode}")
    print("="*60 + "\n")

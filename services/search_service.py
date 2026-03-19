"""Search service implementing two-stage retrieval with weighted scoring.

Implements a two-stage search pipeline:

    Stage 1 - Fast Initial Retrieval:
        - Query the shape index with FAISS
        - Retrieve top-50 candidates (IndexFlatIP is exact, no LSH)
        - Fast because we only search one index
    
    Stage 2 - Re-ranking and Scoring:
        - Compute pendant embeddings and HSV color similarities
        - Combine three scores with configurable weights:
            * Shape:   w_shape=0.5    (structure)
            * Pendant: w_pendant=0.4  (detail)
            * Color:   w_color=0.1    (color)
        - Return top-5 ranked results

Weighted Score Formula:
    final_score = (w_shape * shape_sim + w_pendant * pendant_sim + w_color * color_sim)
"""

import numpy as np
from typing import List, Tuple, Dict
import config
from services.faiss_service import get_faiss_service
from db.metadata_store import get_metadata_store


class SearchService:
    """Service implementing two-stage similarity search with weighted re-ranking.
    
    Efficiently searches large collections using shape-based initial retrieval,
    then re-ranks candidates using pendant + color features.
    """
    
    def __init__(self):
        """Initialize search service."""
        self.faiss_service = get_faiss_service()
        self.metadata_store = get_metadata_store()
    
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """
        Compute cosine similarity between two vectors.
        For normalized vectors, this is just dot product.
        """
        return float(np.dot(a, b))
    
    def search(
        self,
        shape_vec: np.ndarray,
        pendant_vec: np.ndarray,
        color_vec: np.ndarray,
        shape_weight: float = None,
        pendant_weight: float = None,
        color_weight: float = None
    ) -> List[Dict]:
        """
        Search for similar images using two-stage retrieval.
        
        Stage 1: Retrieve top-k using shape index
        Stage 2: Re-rank using pendant + color scores
        
        Args:
            shape_vec: Shape embedding
            pendant_vec: Pendant embedding
            color_vec: Color histogram
            shape_weight: Custom shape weight (uses config if None)
            pendant_weight: Custom pendant weight (uses config if None)
            color_weight: Custom color weight (uses config if None)
        
        Returns:
            List of dicts with image_id, filename, and score
        """
        # Use provided weights or fall back to config
        w_shape = shape_weight if shape_weight is not None else config.WEIGHT_SHAPE
        w_pendant = pendant_weight if pendant_weight is not None else config.WEIGHT_PENDANT
        w_color = color_weight if color_weight is not None else config.WEIGHT_COLOR
        
        if self.faiss_service.get_size() == 0:
            return []
        
        # Stage 1: Initial retrieval using shape index
        shape_distances, shape_indices = self.faiss_service.search_shape(
            shape_vec, 
            k=min(config.TOP_K_INITIAL, self.faiss_service.get_size())
        )
        
        # Filter out invalid indices
        valid_indices = [idx for idx in shape_indices if idx >= 0]
        print(f"Debug: Retrieved {len(valid_indices)} valid indices from shape search")
        
        # Stage 2: Re-rank valid results
        results = []
        for faiss_idx in valid_indices:
            # Get metadata
            image_id = self.metadata_store.get_image_id_by_index(faiss_idx)
            if image_id is None:
                print(f"Debug: No image_id mapping for index {faiss_idx}")
                continue
            
            metadata = self.metadata_store.get_image(image_id)
            if metadata is None:
                print(f"Debug: No metadata for image_id {image_id}")
                continue
            
            # Get vectors from metadata (not FAISS)
            shape_stored = np.array(metadata.get("shape_vec", []), dtype=np.float32)
            pendant_stored = np.array(metadata.get("pendant_vec", []), dtype=np.float32)
            color_stored = np.array(metadata.get("color_vec", []), dtype=np.float32)
            
            # Skip if vectors are missing
            if len(shape_stored) == 0 or len(pendant_stored) == 0:
                print(f"Debug: Missing embeddings for {image_id}")
                continue
            
            # Compute similarity scores
            shape_score = self._cosine_similarity(shape_vec, shape_stored)
            pendant_score = self._cosine_similarity(pendant_vec, pendant_stored)
            
            # Color similarity (handle edge cases)
            if len(color_stored) > 0 and len(color_vec) > 0:
                color_score = self._cosine_similarity(color_vec, color_stored)
            else:
                color_score = 0.0
            
            # Weighted combination using provided weights
            final_score = (
                w_shape * shape_score +
                w_pendant * pendant_score +
                w_color * color_score
            )
            
            results.append({
                "image_id": image_id,
                "filename": metadata.get("filename", "unknown"),
                "score": float(final_score),
                "shape_score": float(shape_score),
                "pendant_score": float(pendant_score),
                "color_score": float(color_score)
            })
        
        # Sort by final score
        results.sort(key=lambda x: x["score"], reverse=True)
        
        # Return top-k
        final_results = results[:config.TOP_K_FINAL]
        print(f"Debug: Returning {len(final_results)} results (from {len(results)} total)")
        return final_results


# Global instance
_search_service = None


def get_search_service() -> SearchService:
    """Get search service instance."""
    global _search_service
    if _search_service is None:
        _search_service = SearchService()
    return _search_service

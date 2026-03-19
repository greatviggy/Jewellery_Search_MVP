"""FAISS indexing service for fast similarity search.

Uses FAISS flat indexes for exact nearest neighbor search on DINOv2 embeddings.
Maintains separate indexes for chain (shape) and pendant feature vectors.

Key Concepts:
    - IndexFlatIP: Inner product (cosine) distance on normalized vectors
    - Flat index: No approximation, exact nearest neighbor search
    - Persistent storage: Indexes saved to disk after updates

Usage:
    service = FAISSIndexService()  # Loads or creates indexes
    idx = service.add_vectors(shape_vec, pendant_vec)  # Add to indexes
    distances, indices = service.search_shape(query, k=50)  # Search shape
"""

import faiss
import numpy as np
import os
from typing import Tuple, List
import config
from db.metadata_store import get_metadata_store


class FAISSIndexService:
    """Service for managing dual FAISS indexes (shape and pendant components).
    
    Maintains two IndexFlatIP indexes for fast similarity search:
        - shape_index: Stores chain/structure embeddings
        - pendant_index: Stores pendant-specific embeddings
    
    Both indexes are kept in sync and persisted to disk.
    """
    
    def __init__(self):
        """Initialize FAISS index service."""
        self.shape_index = None
        self.pendant_index = None
        self._load_indexes()
    
    def _load_indexes(self) -> None:
        """Load indexes from disk or create new ones.
        
        Attempts to load existing FAISS index files:
        - If found: loads from disk (preserves previous indexing)
        - If not found: creates empty IndexFlatIP indexes
        
        IndexFlatIP uses inner product (cosine) distance on normalized vectors.
        """
        # Try to load existing shape index from disk
        if os.path.exists(config.FAISS_INDEX_SHAPE):
            try:
                self.shape_index = faiss.read_index(config.FAISS_INDEX_SHAPE)
                print(f"Loaded shape index from {config.FAISS_INDEX_SHAPE}")
            except Exception as e:
                print(f"Warning: Failed to load shape index: {e}")
                self.shape_index = None
        
        # Try to load existing pendant index from disk
        if os.path.exists(config.FAISS_INDEX_PENDANT):
            try:
                self.pendant_index = faiss.read_index(config.FAISS_INDEX_PENDANT)
                print(f"Loaded pendant index from {config.FAISS_INDEX_PENDANT}")
            except Exception as e:
                print(f"Warning: Failed to load pendant index: {e}")
                self.pendant_index = None
        
        # Create new indexes if not loaded
        # IndexFlatIP: exact search, inner product distance
        # Dimension must match embedding dimension (768)
        if self.shape_index is None:
            self.shape_index = faiss.IndexFlatIP(config.EMBEDDING_DIM)
            print("Created new shape index")
        
        if self.pendant_index is None:
            self.pendant_index = faiss.IndexFlatIP(config.EMBEDDING_DIM)
            print("Created new pendant index")
    
    def add_vectors(self, shape_vec: np.ndarray, pendant_vec: np.ndarray) -> int:
        """Add embedding vectors to both indexes.
        
        Adds complementary shape and pendant embeddings to their respective
        FAISS indexes at the same position. Vectors are stored in row-major
        order and indexed by position (0, 1, 2, ...).
        
        Args:
            shape_vec: Shape embedding vector (1D or 2D), shape (768,) or (1, 768)
            pendant_vec: Pendant embedding vector (1D or 2D), shape (768,) or (1, 768)
        
        Returns:
            Index position assigned (total_vectors - 1)
        
        Processing:
            1. Reshape 1D vectors to 2D [1, 768] for FAISS requirement
            2. Convert to float32 (FAISS format requirement)
            3. Add to shape_index
            4. Add to pendant_index (same position)
            5. Return the assigned index
        """
        # Reshape if needed (FAISS requires 2D input)
        if len(shape_vec.shape) == 1:
            shape_vec = shape_vec.reshape(1, -1)
        if len(pendant_vec.shape) == 1:
            pendant_vec = pendant_vec.reshape(1, -1)
        
        # Add to both indexes (same position - synchronized)
        # Both indexes grow together to maintain 1:1 correspondence
        self.shape_index.add(shape_vec.astype(np.float32))
        self.pendant_index.add(pendant_vec.astype(np.float32))
        
        # Return the index position (0-indexed)
        return self.shape_index.ntotal - 1
    
    def search_shape(self, query_vec: np.ndarray, k: int = config.TOP_K_INITIAL) -> Tuple[np.ndarray, np.ndarray]:
        """Search shape index for nearest neighbors (Stage 1 of 2-stage search).
        
        Performs exact nearest neighbor search using IndexFlatIP inner product.
        This is the initial retrieval stage - returns top candidates for re-ranking.
        
        Args:
            query_vec: Query embedding vector (1D or 2D), shape (768,) or (1, 768)
            k: Number of neighbors to retrieve (default: 50)
        
        Returns:
            Tuple of:
                - distances: Inner product scores for top-k neighbors (1D array)
                - indices: Index positions in FAISS of top-k neighbors (1D array)
        
        Notes:
            - IndexFlatIP returns distances in descending order (highest first)
            - For normalized vectors, distance = cosine similarity
            - Indices are used to look up metadata and pendant embeddings
        """
        # Reshape if 1D (FAISS requires 2D input)
        if len(query_vec.shape) == 1:
            query_vec = query_vec.reshape(1, -1)
        
        # Search using IndexFlatIP (exact inner product search)
        # Returns: distances (1, k), indices (1, k)
        distances, indices = self.shape_index.search(query_vec.astype(np.float32), k)
        
        # Return 1D arrays (remove batch dimension)
        return distances[0], indices[0]
    
    def search_pendant(self, query_vec: np.ndarray, indices: List[int]) -> np.ndarray:
        """
        Search pendant index for specific indices.
        
        Args:
            query_vec: Query embedding (1, embedding_dim)
            indices: Specific FAISS indices to search
        
        Returns:
            Array of distances for each index
        """
        if len(query_vec.shape) == 1:
            query_vec = query_vec.reshape(1, -1)
        
        distances = []
        for idx in indices:
            # Reconstruct and compute distance
            vec = self.pendant_index.reconstruct(idx)
            dist = np.dot(query_vec.reshape(-1), vec)
            distances.append(dist)
        
        return np.array(distances, dtype=np.float32)
    
    def reconstruct_vector(self, index_type: str, idx: int) -> np.ndarray:
        """
        Reconstruct vector from index.
        
        Args:
            index_type: "shape" or "pendant"
            idx: Index position
        
        Returns:
            Vector at that position or None if index is invalid
        """
        try:
            # Bounds checking
            if idx < 0 or idx >= self.get_size():
                return None
            
            # Convert to int64 (FAISS C++ binding requirement)
            idx_int64 = np.int64(idx)
            
            if index_type == "shape":
                vec = np.zeros(config.EMBEDDING_DIM, dtype=np.float32)
                self.shape_index.reconstruct(idx_int64, vec)
                return vec
            elif index_type == "pendant":
                vec = np.zeros(config.EMBEDDING_DIM, dtype=np.float32)
                self.pendant_index.reconstruct(idx_int64, vec)
                return vec
            else:
                raise ValueError(f"Invalid index type: {index_type}")
        except Exception as e:
            print(f"Warning: Failed to reconstruct vector at {idx}: {e}")
            return None
    
    def save(self) -> None:
        """Save indexes to disk."""
        os.makedirs(config.INDEXES_DIR, exist_ok=True)
        faiss.write_index(self.shape_index, config.FAISS_INDEX_SHAPE)
        faiss.write_index(self.pendant_index, config.FAISS_INDEX_PENDANT)
        print(f"Saved indexes to {config.INDEXES_DIR}")
    
    def get_size(self) -> int:
        """Get number of vectors in indexes."""
        return self.shape_index.ntotal
    
    def clear(self) -> None:
        """Clear indexes."""
        self.shape_index.reset()
        self.pendant_index.reset()


# Global instance
_faiss_service = None


def get_faiss_service() -> FAISSIndexService:
    """Get FAISS service instance."""
    global _faiss_service
    if _faiss_service is None:
        _faiss_service = FAISSIndexService()
    return _faiss_service

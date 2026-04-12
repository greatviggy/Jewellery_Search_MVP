"""FAISS indexing service for similarity search."""
import faiss
import numpy as np
import os
from typing import Tuple, List
import config
from db.metadata_store import get_metadata_store


class FAISSIndexService:
    """Service for managing FAISS indexes (shape and pendant vectors)."""
    
    def __init__(self):
        """Initialize FAISS index service."""
        self.shape_index = None
        self.pendant_index = None
        self._load_indexes()
    
    def _load_indexes(self) -> None:
        """Load indexes from disk or create new ones."""
        # Try to load existing indexes
        if os.path.exists(config.FAISS_INDEX_SHAPE):
            try:
                self.shape_index = faiss.read_index(config.FAISS_INDEX_SHAPE)
                print(f"Loaded shape index from {config.FAISS_INDEX_SHAPE}")
            except Exception as e:
                print(f"Warning: Failed to load shape index: {e}")
                self.shape_index = None
        
        if os.path.exists(config.FAISS_INDEX_PENDANT):
            try:
                self.pendant_index = faiss.read_index(config.FAISS_INDEX_PENDANT)
                print(f"Loaded pendant index from {config.FAISS_INDEX_PENDANT}")
            except Exception as e:
                print(f"Warning: Failed to load pendant index: {e}")
                self.pendant_index = None
        
        # Create new indexes if not found
        if self.shape_index is None:
            self.shape_index = faiss.IndexFlatIP(config.EMBEDDING_DIM)
            print("Created new shape index")
        
        if self.pendant_index is None:
            self.pendant_index = faiss.IndexFlatIP(config.EMBEDDING_DIM)
            print("Created new pendant index")
    
    def add_vectors(self, shape_vec: np.ndarray, pendant_vec: np.ndarray) -> int:
        """
        Add vectors to indexes.
        
        Args:
            shape_vec: Shape embedding vector (1, embedding_dim)
            pendant_vec: Pendant embedding vector (1, embedding_dim)
        
        Returns:
            Index position assigned
        """
        if len(shape_vec.shape) == 1:
            shape_vec = shape_vec.reshape(1, -1)
        if len(pendant_vec.shape) == 1:
            pendant_vec = pendant_vec.reshape(1, -1)
        
        # Add to both indexes
        self.shape_index.add(shape_vec.astype(np.float32))
        self.pendant_index.add(pendant_vec.astype(np.float32))
        
        # Return the index position (total count - 1)
        return self.shape_index.ntotal - 1
    
    def search_shape(self, query_vec: np.ndarray, k: int = config.TOP_K_INITIAL) -> Tuple[np.ndarray, np.ndarray]:
        """
        Search shape index.
        
        Args:
            query_vec: Query embedding (1, embedding_dim)
            k: Number of results
        
        Returns:
            Tuple of (distances, indices)
        """
        if len(query_vec.shape) == 1:
            query_vec = query_vec.reshape(1, -1)
        
        distances, indices = self.shape_index.search(query_vec.astype(np.float32), k)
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

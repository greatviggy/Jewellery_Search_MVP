"""Metadata storage for indexed images."""
import json
import os
from typing import Dict, List, Optional
from datetime import datetime
import config


class MetadataStore:
    """Simple JSON-based metadata storage."""
    
    def __init__(self, db_path: str = config.METADATA_DB):
        """
        Initialize metadata store.
        
        Args:
            db_path: Path to metadata JSON file
        """
        self.db_path = db_path
        self.data: Dict = self._load()
    
    def _load(self) -> Dict:
        """Load metadata from disk."""
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print(f"Warning: Invalid metadata file at {self.db_path}, starting fresh")
                return {"images": {}, "index_mapping": []}
        return {"images": {}, "index_mapping": []}
    
    def save(self) -> None:
        """Save metadata to disk."""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with open(self.db_path, "w") as f:
            json.dump(self.data, f, indent=2)
    
    def add_image(self, image_id: str, filename: str, **metadata) -> None:
        """
        Add image metadata.
        
        Args:
            image_id: Unique image identifier
            filename: Original filename
            **metadata: Additional metadata (stored as-is)
        """
        self.data["images"][image_id] = {
            "filename": filename,
            "added_at": datetime.utcnow().isoformat(),
            **metadata
        }
        self.save()
    
    def get_image(self, image_id: str) -> Optional[Dict]:
        """Get metadata for a specific image."""
        return self.data["images"].get(image_id)
    
    def get_all_images(self) -> Dict:
        """Get all image metadata."""
        return self.data["images"]
    
    def add_index_mapping(self, image_id: str, faiss_index: int) -> None:
        """
        Map FAISS index position to image ID.
        
        Args:
            image_id: Image identifier
            faiss_index: Position in FAISS index
        """
        # Ensure list is long enough
        while len(self.data["index_mapping"]) <= faiss_index:
            self.data["index_mapping"].append(None)
        
        self.data["index_mapping"][faiss_index] = image_id
        self.save()
    
    def get_image_id_by_index(self, faiss_index: int) -> Optional[str]:
        """Get image ID for FAISS index position."""
        if 0 <= faiss_index < len(self.data["index_mapping"]):
            return self.data["index_mapping"][faiss_index]
        return None
    
    def delete_image(self, image_id: str) -> None:
        """Delete image metadata."""
        if image_id in self.data["images"]:
            del self.data["images"][image_id]
            self.save()
    
    def clear(self) -> None:
        """Clear all metadata."""
        self.data = {"images": {}, "index_mapping": []}
        self.save()


# Global instance
_metadata_store = None


def get_metadata_store() -> MetadataStore:
    """Get metadata store instance."""
    global _metadata_store
    if _metadata_store is None:
        _metadata_store = MetadataStore()
    return _metadata_store

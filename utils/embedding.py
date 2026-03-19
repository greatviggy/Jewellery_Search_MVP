
"""Embedding utilities."""
import numpy as np
from services.embedding_service import get_embedding_service


def get_embedding(image: np.ndarray) -> np.ndarray:
    """
    Get embedding for an image using DINOv2.
    
    Args:
        image: RGB image (values 0-255)
    
    Returns:
        Embedding vector (normalized)
    """
    service = get_embedding_service()
    return service.get_embedding(image)

"""DINOv2 embedding service for image-to-vector conversion.

This module provides high-quality 768-dimensional embeddings using the DINOv2 model.
DINOv2 is a transformer-based model that learns rich image features without labels.

Usage:
    service = EmbeddingService()  # Singleton pattern
    embedding = service.get_embedding(image)  # Get single embedding
    embeddings = service.get_batch_embeddings(images)  # Get batch

Model Details:
    - Name: DINOv2-base (Vision Transformer B/14)
    - Output dimension: 768
    - Device: CPU or CUDA (configurable)
    - Normalization: L2 normalized output
"""

import torch
import numpy as np
from transformers import AutoImageProcessor, AutoModel
import config
from utils.preprocessing import prepare_for_model


class EmbeddingService:
    """Service for generating image embeddings using DINOv2 model.
    
    Features:
        - Loads DINOv2 model once in memory (singleton pattern)
        - Provides single and batch embedding generation
        - Output vectors are L2 normalized for cosine similarity
        - Handles invalid images gracefully
    """
    
    _instance = None
    
    def __new__(cls):
        """Singleton pattern to avoid loading model multiple times."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize the embedding service with DINOv2 model.
        
        Loads the DINOv2-base transformer model from Hugging Face hub.
        Model is loaded once and reused for all embedding requests (efficiency).
        """
        if self._initialized:
            return
        
        # Load model and processor from Hugging Face
        print(f"Loading {config.MODEL_NAME} on device: {config.DEVICE}")
        
        # Processor handles image preprocessing (resizing, normalization)
        self.device = config.DEVICE
        self.processor = AutoImageProcessor.from_pretrained(config.MODEL_NAME)
        
        # Load the transformer model and move to GPU/CPU
        self.model = AutoModel.from_pretrained(config.MODEL_NAME).to(self.device)
        
        # Set to evaluation mode (disable dropout, batch norm updates)
        self.model.eval()
        
        self._initialized = True
        print("Embedding service initialized successfully")
    
    def get_embedding(self, image: np.ndarray) -> np.ndarray:
        """Generate embedding for a single image.
        
        Processes image through DINOv2 transformer to produce a 768-dimensional
        embedding vector. Output is L2-normalized for cosine similarity search.
        
        Args:
            image: RGB image (values 0-255), shape (H, W, 3)
        
        Returns:
            Embedding vector of shape (768,), float32, L2-normalized
        
        Raises:
            ValueError: If image is None or invalid
        """
        if image is None or image.size == 0:
            raise ValueError("Invalid image provided")
        
        # Preprocess image using the model's processor
        # Returns: pixel_values (tensor), attention_mask (tensor)
        inputs = self.processor(images=image, return_tensors="pt")
        
        # Move tensors to correct device (GPU or CPU)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        # Forward pass through DINOv2 transformer
        # No gradients needed (inference mode)
        with torch.no_grad():
            outputs = self.model(**inputs)
        
        # Extract [CLS] token embedding (index 0 of sequence)
        # last_hidden_state shape: (1, seq_len, 768)
        # outputs.last_hidden_state[:, 0, :] extracts [CLS] token: (1, 768)
        embedding = outputs.last_hidden_state[:, 0, :].squeeze(0)
        
        # L2 normalization for cosine similarity
        # For normalized vectors, cosine similarity = dot product
        embedding = torch.nn.functional.normalize(embedding, p=2, dim=0)
        
        return embedding.cpu().numpy().astype(np.float32)
    
    def get_batch_embeddings(self, images: list) -> np.ndarray:
        """
        Generate embeddings for multiple images.
        
        Args:
            images: List of RGB images
        
        Returns:
            Embedding matrix of shape (N, embedding_dim), float32
        """
        embeddings = []
        
        for image in images:
            if image is None or image.size == 0:
                # Create zero embedding for invalid images
                embeddings.append(np.zeros(config.EMBEDDING_DIM, dtype=np.float32))
            else:
                embeddings.append(self.get_embedding(image))
        
        return np.array(embeddings, dtype=np.float32)


# Global instance
_embedding_service = None


def get_embedding_service() -> EmbeddingService:
    """Get singleton instance of embedding service."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service

"""DINOv2 embedding service."""
import torch
import numpy as np
from transformers import AutoImageProcessor, AutoModel
import config
from utils.preprocessing import prepare_for_model


class EmbeddingService:
    """Service for generating image embeddings using DINOv2."""
    
    _instance = None
    
    def __new__(cls):
        """Singleton pattern to avoid loading model multiple times."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize the embedding service with DINOv2 model."""
        if self._initialized:
            return
        
        print(f"Loading {config.MODEL_NAME} on device: {config.DEVICE}")
        
        self.device = config.DEVICE
        self.processor = AutoImageProcessor.from_pretrained(config.MODEL_NAME)
        self.model = AutoModel.from_pretrained(config.MODEL_NAME).to(self.device)
        self.model.eval()
        
        self._initialized = True
        print("Embedding service initialized successfully")
    
    def get_embedding(self, image: np.ndarray) -> np.ndarray:
        """
        Generate embedding for a single image.
        
        Args:
            image: RGB image (values 0-255), shape (H, W, 3)
        
        Returns:
            Embedding vector of shape (embedding_dim,), float32
        """
        if image is None or image.size == 0:
            raise ValueError("Invalid image provided")
        
        # Process image
        inputs = self.processor(images=image, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        # Forward pass
        with torch.no_grad():
            outputs = self.model(**inputs)
        
        # Extract embedding (last hidden state, mean pooling)
        embedding = outputs.last_hidden_state[:, 0, :].squeeze(0)
        
        # L2 normalize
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

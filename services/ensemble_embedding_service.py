"""Ensemble embedding service using multiple models for comprehensive jewelry features.

Combines embeddings from:
1. DINOv2-base (current): General visual features
2. DINOv2-large: More detailed feature extraction
3. ResNet-50: Different architectural perspective

Why ensemble:
- Different models capture different visual aspects
- Combining improves robustness to variations
- Weighted combination leverages strengths of each
- Backward compatible: new embeddings added to metadata

Model Details:
- DINOv2-base: 768-dim, fast, general purpose
- DINOv2-large: 1024-dim, detailed, slower
- ResNet-50: 2048-dim, texture-focused, different perspective

Backward Compatible:
- Existing DINOv2-base embeddings preserved
- New ensemble embeddings stored separately
- Zero weight by default in search
- Can switch between models without reindexing
"""

import torch
import numpy as np
from transformers import AutoImageProcessor, AutoModel
from torchvision import models
import config


class EnsembleEmbeddingService:
    """Service for generating ensemble embeddings from multiple models.
    
    Maintains separate instances of multiple embedding models and combines
    their outputs with configurable weights.
    
    Features:
        - Loads all models once (singleton-like)
        - Provides single and batch embedding generation
        - All outputs L2-normalized
        - Handles invalid images gracefully
    """
    
    _instance = None
    
    def __new__(cls):
        """Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize ensemble with multiple models."""
        if self._initialized:
            return
        
        print("Initializing ensemble embedding service...")
        self.device = config.DEVICE
        
        # Initialize DINOv2-base (current model - always load)
        print("Loading DINOv2-base...")
        self.processor_base = AutoImageProcessor.from_pretrained("facebook/dinov2-base")
        self.model_base = AutoModel.from_pretrained("facebook/dinov2-base").to(self.device)
        self.model_base.eval()
        self.dim_base = 768
        
        # Initialize DINOv2-large (more detailed)
        try:
            print("Loading DINOv2-large...")
            self.processor_large = AutoImageProcessor.from_pretrained("facebook/dinov2-large")
            self.model_large = AutoModel.from_pretrained("facebook/dinov2-large").to(self.device)
            self.model_large.eval()
            self.dim_large = 1024
            self.has_large = True
        except Exception as e:
            print(f"Warning: Could not load DINOv2-large: {e}")
            self.has_large = False
        
        # Initialize ResNet-50 (different perspective)
        try:
            print("Loading ResNet-50...")
            self.model_resnet = models.resnet50(pretrained=True).to(self.device)
            self.model_resnet.eval()
            # Remove classification layer, keep features
            self.model_resnet = torch.nn.Sequential(*list(self.model_resnet.children())[:-1])
            self.dim_resnet = 2048
            self.has_resnet = True
        except Exception as e:
            print(f"Warning: Could not load ResNet50: {e}")
            self.has_resnet = False
        
        self._initialized = True
        print("Ensemble embedding service initialized successfully")
    
    def _get_base_embedding(self, image: np.ndarray) -> np.ndarray:
        """Get DINOv2-base embedding."""
        inputs = self.processor_base(images=image, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = self.model_base(**inputs)
        
        embedding = outputs.last_hidden_state[:, 0, :].squeeze(0)
        embedding = torch.nn.functional.normalize(embedding, p=2, dim=0)
        
        return embedding.cpu().numpy().astype(np.float32)
    
    def _get_large_embedding(self, image: np.ndarray) -> np.ndarray:
        """Get DINOv2-large embedding."""
        if not self.has_large:
            return None
        
        inputs = self.processor_large(images=image, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = self.model_large(**inputs)
        
        embedding = outputs.last_hidden_state[:, 0, :].squeeze(0)
        embedding = torch.nn.functional.normalize(embedding, p=2, dim=0)
        
        return embedding.cpu().numpy().astype(np.float32)
    
    def _get_resnet_embedding(self, image: np.ndarray) -> np.ndarray:
        """Get ResNet-50 embedding (last layer features)."""
        if not self.has_resnet:
            return None
        
        # Preprocess for ResNet (ImageNet normalization)
        image = image.astype(np.float32) / 255.0
        
        # Normalize
        mean = np.array([0.485, 0.456, 0.406]).reshape(1, 1, 3)
        std = np.array([0.229, 0.224, 0.225]).reshape(1, 1, 3)
        image = (image - mean) / (std + 1e-8)
        
        # Convert to tensor and add batch dimension
        tensor = torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0)
        tensor = tensor.to(self.device)
        
        with torch.no_grad():
            embedding = self.model_resnet(tensor)
        
        # Remove spatial dimensions
        embedding = embedding.squeeze()
        embedding = torch.nn.functional.normalize(embedding, p=2, dim=0)
        
        return embedding.cpu().numpy().astype(np.float32)
    
    def get_ensemble_embedding(self, image: np.ndarray) -> dict:
        """Generate ensemble embeddings from all available models.
        
        Args:
            image: RGB image (values 0-255)
        
        Returns:
            Dict with keys:
                - 'base': DINOv2-base embedding (768,)
                - 'large': DINOv2-large embedding (1024,) if available
                - 'resnet': ResNet-50 embedding (2048,) if available
                - 'combined': Concatenated ensemble (768+1024+2048 if all available)
        """
        if image is None or image.size == 0:
            raise ValueError("Invalid image provided")
        
        embeddings = {}
        
        # Get base embedding (always available)
        embeddings['base'] = self._get_base_embedding(image)
        
        # Get large embedding if available
        if self.has_large:
            embeddings['large'] = self._get_large_embedding(image)
        
        # Get ResNet embedding if available
        if self.has_resnet:
            embeddings['resnet'] = self._get_resnet_embedding(image)
        
        # Combine embeddings
        combined_list = [embeddings['base']]
        if self.has_large:
            combined_list.append(embeddings['large'])
        if self.has_resnet:
            combined_list.append(embeddings['resnet'])
        
        # Concatenate and normalize
        combined = np.concatenate(combined_list, axis=0).astype(np.float32)
        combined = combined / (np.linalg.norm(combined) + 1e-8)
        embeddings['combined'] = combined
        
        return embeddings
    
    def get_weighted_ensemble(
        self,
        image: np.ndarray,
        base_weight: float = 0.5,
        large_weight: float = 0.3,
        resnet_weight: float = 0.2
    ) -> np.ndarray:
        """Generate weighted combination of ensemble embeddings.
        
        Weights control how much each model contributes:
        - base: DINOv2-base (current, general)
        - large: DINOv2-large (detailed)
        - resnet: ResNet-50 (different perspective)
        
        Args:
            image: RGB image
            base_weight: Weight for DINOv2-base [0, 1]
            large_weight: Weight for DINOv2-large [0, 1]
            resnet_weight: Weight for ResNet-50 [0, 1]
        
        Returns:
            Weighted ensemble embedding, L2-normalized
        """
        embeddings = self.get_ensemble_embedding(image)
        
        # Normalize weights
        total = base_weight + (large_weight if self.has_large else 0) + (resnet_weight if self.has_resnet else 0)
        base_weight = base_weight / total
        large_weight = (large_weight / total) if self.has_large else 0
        resnet_weight = (resnet_weight / total) if self.has_resnet else 0
        
        # Initialize with base embedding
        weighted_embedding = embeddings['base'] * base_weight
        
        # Add large embedding if available
        if self.has_large:
            # Align dimensions via interpolation or padding
            large_emb = embeddings['large']
            # Normalize to same dimension as base for weighted averaging
            current_dim = embeddings['base'].shape[0]
            if large_emb.shape[0] > current_dim:
                # Truncate
                large_emb = large_emb[:current_dim]
            else:
                # Pad
                large_emb = np.pad(large_emb, (0, current_dim - large_emb.shape[0]))
            weighted_embedding += large_emb * large_weight
        
        # Add ResNet embedding if available
        if self.has_resnet:
            resnet_emb = embeddings['resnet']
            current_dim = embeddings['base'].shape[0]
            if resnet_emb.shape[0] > current_dim:
                # Truncate
                resnet_emb = resnet_emb[:current_dim]
            else:
                # Pad
                resnet_emb = np.pad(resnet_emb, (0, current_dim - resnet_emb.shape[0]))
            weighted_embedding += resnet_emb * resnet_weight
        
        # Normalize result
        weighted_embedding = weighted_embedding / (np.linalg.norm(weighted_embedding) + 1e-8)
        
        return weighted_embedding.astype(np.float32)


# Global instance
_ensemble_service = None


def get_ensemble_embedding_service() -> EnsembleEmbeddingService:
    """Get singleton instance of ensemble embedding service."""
    global _ensemble_service
    if _ensemble_service is None:
        _ensemble_service = EnsembleEmbeddingService()
    return _ensemble_service

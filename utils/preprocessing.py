"""Image preprocessing pipeline for DINOv2 model input.

This module prepares raw images for embedding generation by:
    1. Converting BGR (OpenCV) to RGB
    2. Resizing to 384x384 (model requirement)
    3. Splitting into chain (top 60%) and pendant (bottom 40%) regions
    4. Normalizing with ImageNet statistics
    5. Converting to model input format

All preprocessing follows DINOv2 and ImageNet conventions.
"""

import cv2
import numpy as np
from typing import Tuple
import config


def resize_image(image: np.ndarray, size: int = config.IMAGE_SIZE) -> np.ndarray:
    """Resize image to square using bilinear interpolation.
    
    Args:
        image: Input image (any size)
        size: Target size (width and height are equal)
    
    Returns:
        Resized image of shape (size, size, channels)
    """
    return cv2.resize(image, (size, size))


def normalize_image(image: np.ndarray) -> np.ndarray:
    """Normalize image using ImageNet statistics (standard for vision models).
    
    Converts pixel values from [0, 255] to normalized [-2,2] range using:
        normalized = (pixel / 255 - mean) / std
    
    This standardization improves model performance and convergence.
    Uses standard ImageNet statistics used by DINOv2 and most vision models.
    
    Args:
        image: RGB image with pixel values in [0, 255]
    
    Returns:
        Normalized image with mean=0, std=1 per channel
    """
    # Convert to float and normalize to [0, 1]
    image = image.astype(np.float32) / 255.0
    
    # ImageNet normalization statistics (standard across vision models)
    mean = np.array(config.NORMALIZE_MEAN, dtype=np.float32)
    std = np.array(config.NORMALIZE_STD, dtype=np.float32)
    
    # Apply per-channel normalization: (x - mean) / std
    image = (image - mean) / std
    return image


def preprocess_image(image: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Complete preprocessing pipeline for embedding generation.
    
    Steps:
        1. Convert BGR->RGB if needed (OpenCV reads BGR by default)
        2. Resize to 384x384
        3. Split into chain (top 60%) and pendant (bottom 40%)
    
    Args:
        image: Input image (BGR or RGB)
    
    Returns:
        Tuple of:
            - Resized full image (384, 384, 3)
            - Chain region (top 60%)
            - Pendant region (bottom 40%)
    
    Raises:
        ValueError: If image is invalid or empty
    """
    # Ensure we have valid image
    if image is None or image.size == 0:
        raise ValueError("Invalid image provided")
    
    # Convert BGR to RGB if needed (OpenCV reads as BGR)
    if len(image.shape) == 3 and image.shape[2] == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # Resize to fixed size
    image = resize_image(image)
    
    # Split based on region ratios
    h = image.shape[0]
    chain_end = int(h * config.CHAIN_RATIO)
    
    chain_region = image[:chain_end, :]
    pendant_region = image[chain_end:, :]
    
    return image, chain_region, pendant_region


def prepare_for_model(image: np.ndarray) -> np.ndarray:
    """Prepare image for DINOv2 model input.
    
    Final preprocessing step before passing to embedding model:
        1. Normalize using ImageNet statistics
        2. Add batch dimension if needed
    
    Args:
        image: RGB image with values in [0, 255], shape (H, W, 3) or (B, H, W, 3)
    
    Returns:
        Normalized image ready for model, shape (1, H, W, 3) or batch shape
    """
    # Normalize
    image = normalize_image(image)
    
    # Add batch dimension if needed
    if len(image.shape) == 3:
        image = np.expand_dims(image, 0)
    
    return image

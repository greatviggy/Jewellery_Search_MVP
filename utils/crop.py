
"""Image cropping utilities."""
import numpy as np
import config


def split_image(image: np.ndarray) -> tuple:
    """
    Split image into chain and pendant regions.
    
    Args:
        image: Input image (RGB or BGR)
    
    Returns:
        Tuple of (chain_region, pendant_region)
    """
    if image is None or image.size == 0:
        raise ValueError("Invalid image provided")
    
    h = image.shape[0]
    chain_end = int(h * config.CHAIN_RATIO)
    
    chain = image[:chain_end, :]
    pendant = image[chain_end:, :]
    
    return chain, pendant

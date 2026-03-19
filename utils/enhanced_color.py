"""Enhanced color feature extraction with LAB color space and dominant colors.

This module extends basic HSV color histograms with:
1. LAB color space histograms (perceptually uniform)
2. Dominant colors extraction using k-means clustering
3. Color descriptors optimized for jewelry (gold, silver, gems)

LAB advantages over HSV for jewelry:
- Perceptually uniform: equal distances = equal visual differences
- Better for metals: distinguishes gold, silver, rosegold, platinum
- Better for gemstones: captures subtle color variations
- More robust to lighting changes

Backward Compatible:
- Existing HSV features preserved and returned
- New features added to metadata as optional fields
- Search scores computed but with zero weight by default
"""

import cv2
import numpy as np
from sklearn.cluster import KMeans
import config


def get_lab_histogram(image: np.ndarray, bins: int = config.COLOR_HIST_BINS) -> np.ndarray:
    """Extract LAB color space histogram (perceptually uniform).
    
    LAB is device-independent and perceptually uniform:
    - L: Lightness (0-100)
    - A: Green-Red axis (-127 to +127)
    - B: Blue-Yellow axis (-127 to +127)
    
    Better for jewelry because:
    - Accurately represents metal tones (gold vs silver)
    - Captures gemstone colors more naturally
    - Less sensitive to illumination
    
    Args:
        image: RGB image (values 0-255)
        bins: Histogram bins per channel
    
    Returns:
        Normalized LAB histogram vector, shape (bins^3,)
    """
    # Convert RGB to LAB
    image_lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
    
    # Extract histograms for each channel
    # L: 0-255 (OpenCV uses 0-255, not 0-100)
    hist_l = cv2.calcHist([image_lab], [0], None, [bins], [0, 256])
    # A: 0-255 (centered at 128)
    hist_a = cv2.calcHist([image_lab], [1], None, [bins], [0, 256])
    # B: 0-255 (centered at 128)
    hist_b = cv2.calcHist([image_lab], [2], None, [bins], [0, 256])
    
    # Concatenate and flatten
    histogram = np.concatenate([hist_l.flatten(), hist_a.flatten(), hist_b.flatten()])
    
    # Normalize (L2 normalization for cosine similarity)
    histogram = histogram / (np.linalg.norm(histogram) + 1e-8)
    
    return histogram.astype(np.float32)


def get_dominant_colors(image: np.ndarray, num_colors: int = 5) -> np.ndarray:
    """Extract dominant colors using k-means clustering.
    
    Identifies most prominent colors in image, useful for:
    - Distinguishing gold, silver, rose gold jewelry
    - Identifying gemstone colors
    - Matching similar material finishes
    
    Args:
        image: RGB image (values 0-255)
        num_colors: Number of dominant colors to extract (default: 5)
    
    Returns:
        Flattened dominant colors array, shape (num_colors * 3,) where each 3 is RGB
        Normalized to [0, 1] range for cosine similarity
    """
    # Reshape image to list of pixels
    pixel_values = image.reshape((-1, 3)).astype(np.float32)
    
    # Apply k-means to find dominant colors
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.2)
    _, _, centers = cv2.kmeans(
        pixel_values,
        num_colors,
        None,
        criteria,
        10,
        cv2.KMEANS_RANDOM_CENTERS
    )
    
    # Normalize centers to [0, 1] and flatten
    dominant_colors = centers.astype(np.float32) / 255.0
    dominant_colors_flat = dominant_colors.flatten()
    
    # Normalize for cosine similarity
    dominant_colors_flat = dominant_colors_flat / (np.linalg.norm(dominant_colors_flat) + 1e-8)
    
    return dominant_colors_flat.astype(np.float32)


def get_metal_tone_descriptor(image: np.ndarray) -> np.ndarray:
    """Specialized descriptor for metal tones (gold, silver, rose gold, platinum).
    
    Extracts features that distinguish jewelry metals:
    - Gold/Rose gold: warm tones (high R, moderate G, low B)
    - Silver/Platinum: cool tones (high brightness, neutral R=G=B)
    - Copper: distinctive warm mid-tones
    
    Uses LAB space for perceptual accuracy.
    
    Args:
        image: RGB image (values 0-255)
    
    Returns:
        Metal tone descriptor vector of shape (8,)
        Components: [warmth, coolness, saturation, brightness, etc.]
    """
    # Convert to LAB
    image_lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
    
    # Compute mean values
    l_mean = np.mean(image_lab[:, :, 0]) / 255.0  # Brightness [0-1]
    a_mean = (np.mean(image_lab[:, :, 1]) - 128) / 128.0  # Green-Red axis [-1, 1]
    b_mean = (np.mean(image_lab[:, :, 2]) - 128) / 128.0  # Blue-Yellow axis [-1, 1]
    
    # Compute standard deviations (saturation)
    a_std = np.std(image_lab[:, :, 1]) / 128.0  # A channel variation
    b_std = np.std(image_lab[:, :, 2]) / 128.0  # B channel variation
    
    # RGB-based warmth index
    r_mean = np.mean(image[:, :, 0]) / 255.0
    g_mean = np.mean(image[:, :, 1]) / 255.0
    b_mean_rgb = np.mean(image[:, :, 2]) / 255.0
    
    warmth = (r_mean - b_mean_rgb)  # Positive = warm (gold), Negative = cool (silver)
    coolness = 1.0 - warmth  # Inverse
    
    # Combine into descriptor
    descriptor = np.array([
        l_mean,           # Brightness [0, 1]
        a_mean,           # Green-Red axis [-1, 1]
        b_mean,           # Blue-Yellow axis [-1, 1]
        a_std,            # A channel variation
        b_std,            # B channel variation
        warmth,           # Gold/Rose gold indicator
        coolness,         # Silver/Platinum indicator
        np.mean([a_std, b_std])  # Overall saturation
    ], dtype=np.float32)
    
    # Normalize
    descriptor = descriptor / (np.linalg.norm(descriptor) + 1e-8)
    
    return descriptor


def get_enhanced_color_features(image: np.ndarray) -> dict:
    """Extract all enhanced color features (backward compatible).
    
    Computes:
    1. HSV histogram (existing, preserved)
    2. LAB histogram (new, perceptually uniform)
    3. Dominant colors (new, material-specific)
    4. Metal tone descriptor (new, jewelry-optimized)
    
    Returns dict with all features. Existing code can ignore new fields.
    
    Args:
        image: RGB image (values 0-255)
    
    Returns:
        Dict with keys:
            - 'hsv_hist': Original HSV histogram (shape 4096,)
            - 'lab_hist': LAB histogram (shape 4096,)
            - 'dominant_colors': Top 5 dominant colors (shape 15,)
            - 'metal_tone': Metal tone descriptor (shape 8,)
    """
    from utils.color import get_color_histogram
    
    return {
        'hsv_hist': get_color_histogram(image),
        'lab_hist': get_lab_histogram(image),
        'dominant_colors': get_dominant_colors(image, num_colors=5),
        'metal_tone': get_metal_tone_descriptor(image)
    }

"""Texture and finish detection for jewelry classification.

Detects material properties:
- Polished vs matte finish
- Gemstone sparkle/facet patterns
- Chain mesh/wire patterns
- Surface texture and roughness

Uses computer vision techniques:
- Edge detection (Canny)
- Local binary patterns (LBP)
- Texture descriptors
- Gradient analysis

Backward Compatible:
- New feature added to metadata as optional field
- Zero weight by default in search
- Doesn't affect existing functionality
"""

import cv2
import numpy as np
from skimage import feature  # Local Binary Patterns


def get_edge_density(image: np.ndarray) -> float:
    """Calculate edge density (texture complexity).
    
    High edge density indicates:
    - Detailed patterns (chain mesh, faceted gems)
    - Matte finish (more texture)
    
    Low edge density indicates:
    - Smooth surfaces (polished metal)
    - Minimal texture
    
    Args:
        image: Grayscale or RGB image
    
    Returns:
        Edge density score [0, 1]
    """
    # Convert to grayscale if needed
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    else:
        gray = image
    
    # Canny edge detection
    edges = cv2.Canny(gray, 50, 150)
    
    # Calculate density
    edge_density = np.sum(edges > 0) / (gray.shape[0] * gray.shape[1])
    
    return float(np.clip(edge_density, 0, 1))


def get_local_binary_patterns(image: np.ndarray, radius: int = 3, points: int = 24) -> np.ndarray:
    """Extract Local Binary Pattern (LBP) histogram for texture analysis.
    
    LBP captures local texture patterns by comparing each pixel to neighbors.
    Useful for distinguishing:
    - Polished (few unique patterns)
    - Matte (many unique patterns)
    - Woven chains (regular patterns)
    - Faceted gems (regular patterns)
    
    Args:
        image: Grayscale image
        radius: Neighborhood radius
        points: Number of neighbor points
    
    Returns:
        Normalized LBP histogram (shape 58,)
    """
    # Convert to grayscale if needed
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    else:
        gray = image
    
    # Compute LBP
    lbp = feature.local_binary_pattern(gray, points, radius, method='uniform')
    
    # Histogram of LBP patterns
    hist, _ = np.histogram(lbp, bins=points + 2, range=(0, points + 2))
    
    # Normalize
    hist = hist.astype(np.float32) / (hist.sum() + 1e-8)
    
    return hist


def get_surface_texture_descriptor(image: np.ndarray) -> np.ndarray:
    """Comprehensive surface texture descriptor for jewelry.
    
    Combines multiple texture metrics optimized for jewelry:
    - Smoothness (polished vs matte)
    - Pattern regularity (chain mesh vs random)
    - Sparkle intensity (gemstone facets)
    - Grain size (micro/macro texture)
    
    Args:
        image: RGB image
    
    Returns:
        Texture descriptor vector, shape (12,)
    """
    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    
    # 1. Edge density (texture complexity)
    edge_density = get_edge_density(image)
    
    # 2. Gradient magnitude (smoothness indicator)
    guassian_blur = cv2.GaussianBlur(gray, (3, 3), 0)
    gx = cv2.Sobel(guassian_blur, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(guassian_blur, cv2.CV_32F, 0, 1, ksize=3)
    magnitude = np.sqrt(gx**2 + gy**2)
    
    gradient_mean = np.mean(magnitude)
    gradient_std = np.std(magnitude)
    
    # 3. Local contrast (sparkle/facet indicator)
    local_contrastmap = np.zeros_like(gray)
    for i in range(2, gray.shape[0] - 2):
        for j in range(2, gray.shape[1] - 2):
            patch = gray[i-2:i+3, j-2:j+3]
            local_contrastmap[i, j] = (np.max(patch) - np.min(patch))
    
    local_contrast_mean = np.mean(local_contrastmap)
    
    # 4. Laplacian variance (focus sharpness/detail)
    laplacian = cv2.Laplacian((gray * 255).astype(np.uint8), cv2.CV_64F)
    laplacian_var = np.var(laplacian) / 1000  # Normalize
    
    # 5. Low frequency energy (pattern regularity)
    fft = np.fft.fft2(gray)
    fft_shift = np.fft.fftshift(fft)
    magnitude_spectrum = np.abs(fft_shift)
    
    # Focus on low frequencies (outer ring = regular patterns)
    h, w = magnitude_spectrum.shape
    cy, cx = h // 2, w // 2
    low_freq_radius = min(h, w) // 4
    y, x = np.ogrid[:h, :w]
    mask = (x - cx)**2 + (y - cy)**2 <= low_freq_radius**2
    
    low_freq_energy = np.sum(magnitude_spectrum[mask]) / (np.sum(magnitude_spectrum) + 1e-8)
    
    # 6. Pattern coherence (directional consistency)
    # Compute dominant orientation
    angle_hist, _ = np.histogram(
        np.arctan2(gy, gx).ravel(),
        bins=8,
        range=(-np.pi, np.pi)
    )
    pattern_coherence = np.max(angle_hist) / np.sum(angle_hist)
    
    # Compile descriptor
    descriptor = np.array([
        edge_density,          # High = detailed/matte, Low = smooth/polished
        gradient_mean,         # Surface roughness
        gradient_std,          # Texture variation
        local_contrast_mean,   # Sparkle/facet indicator
        laplacian_var,         # Detail complexity
        low_freq_energy,       # Pattern regularity
        pattern_coherence,     # Directional consistency (chains)
        np.std(gray),          # Overall brightness variation
        np.mean(np.abs(gx)),   # Horizontal edge intensity
        np.mean(np.abs(gy)),   # Vertical edge intensity
        np.max(gray) - np.min(gray),  # Dynamic range
        np.percentile(magnitude, 90) / (np.percentile(magnitude, 10) + 1e-8)  # Contrast ratio
    ], dtype=np.float32)
    
    # Normalize
    descriptor = descriptor / (np.linalg.norm(descriptor) + 1e-8)
    
    return descriptor


def get_finish_classification(image: np.ndarray) -> dict:
    """Classify jewelry finish (polished, matte, brushed, etc).
    
    Returns confidence scores for each finish type.
    
    Args:
        image: RGB image
    
    Returns:
        Dict with keys:
            - 'edge_density': Texture complexity [0, 1]
            - 'lbp_histogram': Local Binary Pattern histogram
            - 'texture_descriptor': Comprehensive texture features
            - 'likely_finishes': Top 3 finish predictions
    """
    edge_dens = get_edge_density(image)
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    lbp_hist = get_local_binary_patterns(gray)
    texture_desc = get_surface_texture_descriptor(image)
    
    # Simple heuristic classification
    if edge_dens < 0.1:
        finishes = ['polished', 'reflective', 'high_gloss']
    elif edge_dens < 0.25:
        finishes = ['satin', 'brushed', 'matte_polished']
    else:
        finishes = ['matte', 'textured', 'hammered']
    
    return {
        'edge_density': edge_dens,
        'lbp_histogram': lbp_hist,
        'texture_descriptor': texture_desc,
        'likely_finishes': finishes
    }

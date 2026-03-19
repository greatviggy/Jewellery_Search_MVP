"""Improved region extraction with better segmentation of jewelry components.

Intelligently separates:
1. Chain structure (mesh, wire gauge, knots)
2. Pendant (size, shape, complexity)
3. Gemstones (color, facet patterns)

Techniques:
- Contour detection for object boundaries
- Edge density analysis for material type
- Color clustering for gem detection
- Adaptive thresholding for segmentation
- Connected component analysis

Backward Compatible:
- Existing top/bottom split still available
- New regions added as optional metadata
- Zero weight by default in search
- Doesn't affect core functionality
"""

import cv2
import numpy as np
from scipy import ndimage


def detect_object_region(image: np.ndarray) -> tuple:
    """Detect jewelry object bounding box using edge detection and contours.
    
    Returns the main object region, excluding background/whitespace.
    
    Args:
        image: RGB image
    
    Returns:
        Tuple of (mask, bbox) where:
            - mask: Binary mask of detected object
            - bbox: (x, y, w, h) bounding box
    """
    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Bilateral filter to smooth while preserving edges
    filtered = cv2.bilateralFilter(gray, 9, 75, 75)
    
    # Edge detection
    edges = cv2.Canny(filtered, 50, 150)
    
    # Morphological operations to close gaps
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    dilated = cv2.dilate(edges, kernel, iterations=3)
    closed = cv2.morphologyEx(dilated, cv2.MORPH_CLOSE, kernel, iterations=2)
    
    # Find contours
    contours, _ = cv2.findContours(closed, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    
    # Get largest contour (main object)
    if contours:
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Create mask
        mask = np.zeros_like(gray)
        cv2.drawContours(mask, [largest_contour], 0, 255, -1)
        
        # Get bounding box
        x, y, w, h = cv2.boundingRect(largest_contour)
        
        return mask, (x, y, w, h)
    else:
        # Fallback: use entire image
        h, w = gray.shape
        mask = np.ones_like(gray) * 255
        return mask, (0, 0, w, h)


def extract_chain_region_adaptive(image: np.ndarray, object_mask: np.ndarray) -> np.ndarray:
    """Extract chain region using adaptive thresholding based on object structure.
    
    Instead of fixed top 60%, analyzes object structure to find chain-to-pendant
    transition point using edge density and texture analysis.
    
    Args:
        image: RGB image
        object_mask: Binary mask of jewelry object
    
    Returns:
        Chain region image (same size, with non-chain areas zeroed)
    """
    # Apply mask to object region
    masked_image = image.copy()
    masked_image[object_mask == 0] = 0
    
    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    gray[object_mask == 0] = 0
    
    # Calculate edge density per row
    sobelx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    sobely = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    magnitude = np.sqrt(sobelx**2 + sobely**2)
    
    # Density along y-axis
    edge_density_profile = np.sum(magnitude, axis=1)
    
    # Smooth profile
    edge_density_profile = cv2.blur(edge_density_profile.reshape(-1, 1), (5, 1)).flatten()
    
    # Find transition point (elbow in the curve)
    # Chain typically has higher variation, pendant is more concentrated
    # Look for point where density drops significantly
    h = image.shape[0]
    
    # Find transition by looking for local minimum
    # Typical jewelry: chain at top (high variation), pendant at bottom (concentrated)
    transition_point = int(h * 0.6)  # Default to 60%
    
    for i in range(h // 4, 3 * h // 4):
        # Check if this is a good transition point
        top_density = np.mean(edge_density_profile[:i])
        bottom_density = np.mean(edge_density_profile[i:])
        
        # Chain should have higher variation
        if top_density > bottom_density * 0.8 and top_density > bottom_density * 0.5:
            transition_point = i
            break
    
    # Extract chain region
    chain_region = masked_image[:transition_point, :, :].copy()
    
    return chain_region


def extract_pendant_region_adaptive(image: np.ndarray, object_mask: np.ndarray) -> np.ndarray:
    """Extract pendant region from bottom portion of jewelry.
    
    Uses edge density to find transition, then extracts pendant area.
    
    Args:
        image: RGB image
        object_mask: Binary mask of jewelry object
    
    Returns:
        Pendant region image (same size, with non-pendant areas zeroed)
    """
    masked_image = image.copy()
    masked_image[object_mask == 0] = 0
    
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    gray[object_mask == 0] = 0
    
    # Calculate edge density
    sobelx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    sobely = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    magnitude = np.sqrt(sobelx**2 + sobely**2)
    edge_density_profile = np.sum(magnitude, axis=1)
    edge_density_profile = cv2.blur(edge_density_profile.reshape(-1, 1), (5, 1)).flatten()
    
    h = image.shape[0]
    transition_point = int(h * 0.6)  # Default
    
    # Find transition
    for i in range(h // 4, 3 * h // 4):
        top_density = np.mean(edge_density_profile[:i])
        bottom_density = np.mean(edge_density_profile[i:])
        
        if top_density > bottom_density * 0.8:
            transition_point = i
            break
    
    # Extract pendant region
    pendant_region = masked_image[transition_point:, :, :].copy()
    
    return pendant_region


def detect_gemstones(image: np.ndarray) -> dict:
    """Detect potential gemstone regions using color clustering.
    
    Gemstones typically have:
    - Concentrated color (different from chain/background)
    - High local contrast (facets)
    - Regular edges (cut stones)
    
    Returns:
        Dict with gemstone information:
            - regions: List of gemstone bounding boxes
            - colors: Dominant colors of detected gems
            - count: Number of detected gemstones
            - mask: Binary mask of detected gems
    """
    # Convert to LAB for better color separation
    image_lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
    
    # Use color-based segmentation
    # Gems typically have different color from metal/chain
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    
    # Local contrast enhancement to highlight gems
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    contrast_enhanced = clahe.apply(gray)
    
    # Edge detection on enhanced image
    edges = cv2.Canny(contrast_enhanced, 100, 200)
    
    # Find contours
    contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    
    # Filter contours by size and circularity (gems are relatively round/regular)
    gem_regions = []
    gem_colors = []
    
    for contour in contours:
        area = cv2.contourArea(contour)
        
        # Skip very small or very large contours
        if area < 50 or area > image.shape[0] * image.shape[1] * 0.2:
            continue
        
        # Calculate circularity
        perimeter = cv2.arcLength(contour, True)
        if perimeter == 0:
            continue
        
        circularity = 4 * np.pi * area / (perimeter ** 2)
        
        # Gems tend to be more circular
        if circularity > 0.5:
            x, y, w, h = cv2.boundingRect(contour)
            gem_regions.append((x, y, w, h))
            
            # Get dominant color in region
            gem_patch = image[y:y+h, x:x+w, :]
            if gem_patch.size > 0:
                mean_color = np.mean(gem_patch.reshape(-1, 3), axis=0)
                gem_colors.append(mean_color)
    
    # Create mask
    mask = np.zeros((image.shape[0], image.shape[1]), dtype=np.uint8)
    for x, y, w, h in gem_regions:
        mask[y:y+h, x:x+w] = 255
    
    return {
        'regions': gem_regions,
        'colors': gem_colors,
        'count': len(gem_regions),
        'mask': mask
    }


def get_improved_regions(image: np.ndarray) -> dict:
    """Extract all improved region information (backward compatible).
    
    Returns detailed region information for jewelry. Existing code can
    still use simple top/bottom split, or use new advanced regions.
    
    Args:
        image: RGB image
    
    Returns:
        Dict with keys:
            - 'full_image': Original image
            - 'object_mask': Binary mask of jewelry object
            - 'bbox': Bounding box of object
            - 'chain_region': Extracted chain region
            - 'pendant_region': Extracted pendant region
            - 'gemstones': Gemstone detection info
            - 'chain_ratio': Calculated chain/total ratio
    """
    # Detect object
    object_mask, bbox = detect_object_region(image)
    
    # Extract regions adaptively
    chain_region = extract_chain_region_adaptive(image, object_mask)
    pendant_region = extract_pendant_region_adaptive(image, object_mask)
    
    # Detect gemstones
    gemstones = detect_gemstones(image)
    
    # Calculate regions ratio
    chain_mask = cv2.cvtColor(chain_region, cv2.COLOR_RGB2GRAY)
    pendant_mask = cv2.cvtColor(pendant_region, cv2.COLOR_RGB2GRAY)
    
    chain_pixels = np.sum(chain_mask > 0)
    pendant_pixels = np.sum(pendant_mask > 0)
    
    if chain_pixels + pendant_pixels > 0:
        chain_ratio = chain_pixels / (chain_pixels + pendant_pixels)
    else:
        chain_ratio = 0.6
    
    return {
        'full_image': image,
        'object_mask': object_mask,
        'bbox': bbox,
        'chain_region': chain_region,
        'pendant_region': pendant_region,
        'gemstones': gemstones,
        'chain_ratio': chain_ratio
    }

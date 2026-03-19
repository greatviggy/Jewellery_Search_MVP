"""Demo script showing how to use the image search system."""
import requests
import argparse
from pathlib import Path


def upload_image(api_url: str, image_path: str) -> dict:
    """Upload an image to the API."""
    with open(image_path, "rb") as f:
        response = requests.post(
            f"{api_url}/upload",
            files={"file": f}
        )
    response.raise_for_status()
    return response.json()


def search_image(api_url: str, image_path: str) -> dict:
    """Search for similar images."""
    with open(image_path, "rb") as f:
        response = requests.post(
            f"{api_url}/search",
            files={"file": f}
        )
    response.raise_for_status()
    return response.json()


def get_status(api_url: str) -> dict:
    """Get system status."""
    response = requests.get(f"{api_url}/status")
    response.raise_for_status()
    return response.json()


def list_images(api_url: str, limit: int = 10) -> dict:
    """List indexed images."""
    response = requests.get(f"{api_url}/images", params={"limit": limit})
    response.raise_for_status()
    return response.json()


def demo():
    """Run interactive demo."""
    api_url = "http://localhost:8000"
    
    print("\n" + "="*60)
    print("Jewellery Image Search - Demo")
    print("="*60)
    
    # Check status
    print("\n1. Checking system status...")
    try:
        status = get_status(api_url)
        print(f"   ✓ API is running")
        print(f"   - Indexed images: {status['total_indexed_images']}")
        print(f"   - Model: {status['model']}")
        print(f"   - Device: {status['device']}")
        print(f"   - Weights: Shape={status['weights']['shape']}, "
              f"Pendant={status['weights']['pendant']}, "
              f"Color={status['weights']['color']}")
    except Exception as e:
        print(f"   ✗ Error: {e}")
        print("   Make sure the API is running: python app.py")
        return
    
    # List images
    print("\n2. Listing indexed images...")
    try:
        images = list_images(api_url, limit=5)
        if images["images"]:
            print(f"   ✓ Found {images['total']} total images")
            print("   Sample images:")
            for img in images["images"][:3]:
                print(f"     - {img['filename']} ({img['image_id'][:8]}...)")
        else:
            print("   ⓘ No images indexed yet")
    except Exception as e:
        print(f"   ✗ Error: {e}")
    
    # Demo upload and search
    print("\n3. Demo mode (requires sample images)")
    print("   To test:")
    print("   - Upload: python demo.py --upload path/to/image.jpg")
    print("   - Search: python demo.py --search path/to/image.jpg")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Demo script for jewellery image search API"
    )
    parser.add_argument(
        "--upload",
        type=str,
        help="Upload and index an image"
    )
    parser.add_argument(
        "--search",
        type=str,
        help="Search for similar images"
    )
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000",
        help="API base URL (default: http://localhost:8000)"
    )
    
    args = parser.parse_args()
    
    if args.upload:
        if not Path(args.upload).exists():
            print(f"Error: File not found: {args.upload}")
            return
        
        print(f"Uploading {args.upload}...")
        result = upload_image(args.api_url, args.upload)
        print(f"✓ Success!")
        print(f"  Image ID: {result['image_id']}")
        print(f"  Position: {result['index_position']}")
        print(f"  Total indexed: {result['total_indexed']}")
    
    elif args.search:
        if not Path(args.search).exists():
            print(f"Error: File not found: {args.search}")
            return
        
        print(f"Searching for similar images...")
        result = search_image(args.api_url, args.search)
        
        if result["results"]:
            print(f"✓ Found {result['total_results']} similar images:\n")
            for r in result["results"]:
                print(f"  #{r['rank']} {r['filename']}")
                print(f"     Score: {r['score']}")
                print(f"     (Shape: {r['shape_score']}, "
                      f"Pendant: {r['pendant_score']}, "
                      f"Color: {r['color_score']})\n")
        else:
            print("No similar images found")
    
    else:
        # Run demo
        demo()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Tilemap Creator Script
Creates a horizontal tilemap from a list of image files.
Validates tile sizes and checks for duplicates before creating the tilemap.
Includes optional background/noise removal for sprite cleanup.
"""

import os
import sys
import hashlib
from pathlib import Path
from typing import List, Tuple, Optional
from PIL import Image
import argparse
import numpy as np

try:
    import cv2

    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False
    print(
        "Warning: OpenCV not installed. Background removal features will be disabled."
    )
    print("Install with: pip install opencv-python")


class BackgroundRemover:
    """Handles background and noise removal from sprite images."""

    def __init__(
        self,
        alpha_threshold=30,
        min_area=20,
        remove_shadows=True,
        edge_cleanup=True,
        use_morphology=True,
    ):
        """
        Initialize the background remover.

        Args:
            alpha_threshold: Minimum alpha value to keep (0-255)
            min_area: Minimum area for a region to be kept (in pixels)
            remove_shadows: Whether to remove semi-transparent shadows
            edge_cleanup: Whether to clean up edges
            use_morphology: Whether to use morphological operations for cleanup
        """
        self.alpha_threshold = alpha_threshold
        self.min_area = min_area
        self.remove_shadows = remove_shadows
        self.edge_cleanup = edge_cleanup
        self.use_morphology = use_morphology

    def remove_background(self, img: Image.Image) -> Image.Image:
        """
        Remove background noise and clean up sprite.

        Args:
            img: Input PIL Image

        Returns:
            Cleaned PIL Image with transparent background
        """
        if not OPENCV_AVAILABLE:
            print("Warning: OpenCV not available, skipping background removal")
            return img

        # Ensure image has alpha channel
        if img.mode != "RGBA":
            img = img.convert("RGBA")

        # Convert to numpy array
        img_array = np.array(img)
        height, width = img_array.shape[:2]

        # Extract alpha channel
        if img_array.shape[2] == 4:
            alpha = img_array[:, :, 3]
        else:
            # Create alpha channel if it doesn't exist
            alpha = np.ones((height, width), dtype=np.uint8) * 255

        # Step 1: Remove low-alpha pixels (noise and shadows)
        if self.remove_shadows:
            mask = alpha > self.alpha_threshold
            alpha = alpha * mask

        # Step 2: Find contours to identify main subject
        contour_mask = self.find_main_subject(alpha)

        # Step 3: Clean up edges if requested
        if self.edge_cleanup:
            contour_mask = self.clean_edges(contour_mask)

        # Step 4: Apply morphological operations to smooth
        if self.use_morphology:
            contour_mask = self.apply_morphology(contour_mask)

        # Step 5: Combine original alpha with cleaned mask
        final_alpha = cv2.bitwise_and(alpha, alpha, mask=contour_mask)

        # Step 6: Anti-alias edges for smoother appearance
        final_alpha = self.smooth_edges(final_alpha, contour_mask)

        # Create output image
        result = img_array.copy()
        result[:, :, 3] = final_alpha

        # Convert back to PIL Image
        return Image.fromarray(result, mode="RGBA")

    def find_main_subject(self, alpha: np.ndarray) -> np.ndarray:
        """
        Find the main subject using contour detection.

        Args:
            alpha: Alpha channel array

        Returns:
            Binary mask of the main subject
        """
        # Create binary mask from alpha
        _, binary = cv2.threshold(alpha, self.alpha_threshold, 255, cv2.THRESH_BINARY)

        # Find contours
        contours, _ = cv2.findContours(
            binary.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        # Filter contours by area
        valid_contours = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area >= self.min_area:
                valid_contours.append(contour)

        # Create mask from valid contours
        mask = np.zeros(alpha.shape, dtype=np.uint8)
        if valid_contours:
            cv2.drawContours(mask, valid_contours, -1, 255, -1)

        return mask

    def clean_edges(self, mask: np.ndarray) -> np.ndarray:
        """
        Clean up edges using edge detection and refinement.

        Args:
            mask: Binary mask

        Returns:
            Cleaned mask
        """
        # Apply Gaussian blur to smooth before edge detection
        blurred = cv2.GaussianBlur(mask, (3, 3), 0)

        # Find edges using Canny
        edges = cv2.Canny(blurred, 50, 150)

        # Dilate edges slightly to ensure connection
        kernel = np.ones((2, 2), np.uint8)
        edges_dilated = cv2.dilate(edges, kernel, iterations=1)

        # Fill interior regions
        filled = mask.copy()
        h, w = mask.shape[:2]
        flood_fill_mask = np.zeros((h + 2, w + 2), np.uint8)

        # Find internal points and flood fill
        for y in range(0, h, 10):
            for x in range(0, w, 10):
                if filled[y, x] == 255:
                    cv2.floodFill(filled, flood_fill_mask, (x, y), 255)

        return filled

    def apply_morphology(self, mask: np.ndarray) -> np.ndarray:
        """
        Apply morphological operations to clean up the mask.

        Args:
            mask: Binary mask

        Returns:
            Processed mask
        """
        # Remove small noise with opening
        kernel_small = np.ones((2, 2), np.uint8)
        opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel_small)

        # Close small gaps
        kernel_medium = np.ones((3, 3), np.uint8)
        closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel_medium)

        # Final smoothing
        kernel_smooth = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        smoothed = cv2.morphologyEx(closed, cv2.MORPH_CLOSE, kernel_smooth)

        return smoothed

    def smooth_edges(self, alpha: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Smooth edges for anti-aliasing effect.

        Args:
            alpha: Original alpha channel
            mask: Binary mask

        Returns:
            Smoothed alpha channel
        """
        # Find edge pixels
        kernel = np.ones((3, 3), np.uint8)
        dilated = cv2.dilate(mask, kernel, iterations=1)
        eroded = cv2.erode(mask, kernel, iterations=1)
        edge_mask = dilated - eroded

        # Apply Gaussian blur to edge region only
        blurred_alpha = cv2.GaussianBlur(alpha, (3, 3), 1)

        # Combine: use original alpha inside, blurred at edges
        result = np.where(edge_mask > 0, blurred_alpha, alpha)

        # Ensure we don't have values outside mask
        result = np.where(mask > 0, result, 0)

        return result.astype(np.uint8)


class TilemapCreator:
    def __init__(
        self,
        input_file: str,
        output_file: str = "tilemap.png",
        remove_background: bool = False,
        alpha_threshold: int = 30,
        min_area: int = 20,
        remove_shadows: bool = True,
    ):
        """
        Initialize the TilemapCreator.

        Args:
            input_file: Path to text file containing image paths (one per line)
            output_file: Path for the output tilemap image
            remove_background: Whether to apply background/noise removal
            alpha_threshold: Minimum alpha value to keep (0-255)
            min_area: Minimum area for a region to be kept (in pixels)
            remove_shadows: Whether to remove semi-transparent shadows
        """
        self.input_file = input_file
        self.output_file = output_file
        self.tile_paths = []
        self.tiles = []
        self.tile_size = None
        self.duplicates = []

        # Background removal settings
        self.remove_background = remove_background
        self.background_remover = None
        if remove_background and OPENCV_AVAILABLE:
            self.background_remover = BackgroundRemover(
                alpha_threshold=alpha_threshold,
                min_area=min_area,
                remove_shadows=remove_shadows,
            )
            print(f"Background removal enabled (alpha threshold: {alpha_threshold})")
        elif remove_background and not OPENCV_AVAILABLE:
            print("Warning: Background removal requested but OpenCV not available")
            self.remove_background = False

    def read_image_list(self) -> List[str]:
        """Read the text file and get list of image paths."""
        if not os.path.exists(self.input_file):
            raise FileNotFoundError(f"Input file not found: {self.input_file}")

        with open(self.input_file, "r") as f:
            # Read lines and strip whitespace/newlines
            paths = [line.strip() for line in f if line.strip()]

        if not paths:
            raise ValueError("No image paths found in the input file")

        print(f"Found {len(paths)} image paths in the input file")
        return paths

    def get_image_hash(self, image: Image.Image) -> str:
        """Generate a hash for an image to detect duplicates."""
        # Convert image to bytes and create hash
        img_bytes = image.tobytes()
        return hashlib.md5(img_bytes).hexdigest()

    def load_and_validate_tiles(
        self, paths: List[str]
    ) -> Tuple[List[Image.Image], Tuple[int, int]]:
        """
        Load all images and validate they are the same size.
        Also check for duplicates and optionally remove backgrounds.

        Returns:
            Tuple of (list of valid tile images, tile size)
        """
        valid_tiles = []
        tile_hashes = {}
        first_size = None

        for idx, path in enumerate(paths):
            # Check if file exists
            if not os.path.exists(path):
                print(f"Warning: File not found: {path}")
                continue

            try:
                # Load the image
                img = Image.open(path)

                # Keep the original mode if it has alpha, otherwise convert to RGBA
                if img.mode not in ("RGBA", "LA", "PA"):
                    if img.mode == "P" and "transparency" in img.info:
                        # Palette image with transparency
                        img = img.convert("RGBA")
                    elif img.mode in ("L", "RGB", "P"):
                        # Convert to RGBA for consistency
                        img = img.convert("RGBA")
                    else:
                        # For any other mode, try to convert to RGBA
                        img = img.convert("RGBA")

                # Apply background removal if enabled
                if self.remove_background and self.background_remover:
                    print(f"  Removing background from: {os.path.basename(path)}")
                    img = self.background_remover.remove_background(img)

                # Get image size
                img_size = img.size

                # Check if this is the first tile or if size matches
                if first_size is None:
                    first_size = img_size
                    print(f"Tile size set to: {first_size[0]}x{first_size[1]} pixels")
                elif img_size != first_size:
                    print(
                        f"Error: Image '{path}' has size {img_size}, expected {first_size}"
                    )
                    print("All tiles must be the same size!")
                    continue

                # Check for duplicates using image hash
                img_hash = self.get_image_hash(img)
                if img_hash in tile_hashes:
                    original_path = tile_hashes[img_hash]
                    print(
                        f"Warning: Duplicate found - '{path}' is identical to '{original_path}'"
                    )
                    self.duplicates.append((path, original_path))
                    # Still add the duplicate (user might want it in the tilemap)

                tile_hashes[img_hash] = path
                valid_tiles.append(img)
                self.tile_paths.append(path)

                mode_str = f" (mode: {img.mode})" if img.mode else ""
                cleaned_str = (
                    " [cleaned]"
                    if self.remove_background and self.background_remover
                    else ""
                )
                print(
                    f"Loaded tile {idx + 1}: {os.path.basename(path)}{mode_str}{cleaned_str}"
                )

            except Exception as e:
                print(f"Error loading image '{path}': {e}")
                continue

        if not valid_tiles:
            raise ValueError("No valid tiles were loaded")

        return valid_tiles, first_size

    def create_tilemap(
        self, tiles: List[Image.Image], tile_size: Tuple[int, int]
    ) -> Image.Image:
        """
        Create a horizontal tilemap from the tiles with transparent background.

        Args:
            tiles: List of tile images
            tile_size: Size of each tile (width, height)

        Returns:
            The combined tilemap image with transparency preserved
        """
        num_tiles = len(tiles)
        tile_width, tile_height = tile_size

        # Calculate tilemap dimensions
        tilemap_width = tile_width * num_tiles
        tilemap_height = tile_height

        print(f"\nCreating tilemap: {tilemap_width}x{tilemap_height} pixels")
        print(f"Number of tiles: {num_tiles}")

        # Always use RGBA mode to preserve transparency
        tilemap = Image.new("RGBA", (tilemap_width, tilemap_height), (0, 0, 0, 0))
        print("Created tilemap with transparent background")

        # Paste each tile in sequence
        for idx, tile in enumerate(tiles):
            x_position = idx * tile_width

            # Convert tile to RGBA if needed to preserve transparency
            if tile.mode != "RGBA":
                if tile.mode == "RGB":
                    # Convert RGB to RGBA with full opacity
                    tile = tile.convert("RGBA")
                elif tile.mode in ("L", "P"):
                    # For grayscale or palette images, convert to RGBA
                    tile = tile.convert("RGBA")
                elif tile.mode == "LA":
                    # L with alpha - convert to RGBA
                    tile = tile.convert("RGBA")

            # Paste with alpha channel as mask to preserve transparency
            tilemap.paste(tile, (x_position, 0), tile)
            print(f"Placed tile {idx + 1} at position ({x_position}, 0)")

        return tilemap

    def save_tilemap(self, tilemap: Image.Image):
        """Save the tilemap to file, preserving transparency for PNG format."""

        # Ensure output directory exists
        output_dir = os.path.dirname(os.path.abspath(self.output_file))
        if output_dir and not os.path.exists(output_dir):
            try:
                os.makedirs(output_dir, exist_ok=True)
                print(f"Created output directory: {output_dir}")
            except Exception as e:
                print(f"Error creating output directory '{output_dir}': {e}")
                raise

        # Determine format from extension
        output_format = "PNG"
        save_params = {}

        if self.output_file.lower().endswith((".jpg", ".jpeg")):
            output_format = "JPEG"
            # Convert RGBA to RGB for JPEG (JPEG doesn't support transparency)
            if tilemap.mode == "RGBA":
                # Create a white background
                print(
                    "Note: JPEG format doesn't support transparency. Converting to RGB with white background."
                )
                background = Image.new("RGB", tilemap.size, (255, 255, 255))
                background.paste(tilemap, mask=tilemap.split()[3])
                tilemap = background
        else:
            # For PNG, ensure we're saving with transparency
            if tilemap.mode == "RGBA":
                print("Saving with transparency preserved (RGBA mode)")
            save_params["compress_level"] = 6

        tilemap.save(self.output_file, format=output_format, **save_params)
        print(f"\nTilemap saved to: {self.output_file}")
        print(f"Format: {output_format}")
        print(f"Final size: {tilemap.size[0]}x{tilemap.size[1]} pixels")
        if output_format == "PNG" and tilemap.mode == "RGBA":
            print("Transparency: ✓ Preserved")

    def run(self):
        """Execute the tilemap creation process."""
        print("=" * 50)
        print("TILEMAP CREATOR")
        print("=" * 50)

        try:
            # Step 1: Read image list
            print("\nStep 1: Reading image list...")
            paths = self.read_image_list()

            # Step 2: Load and validate tiles
            print("\nStep 2: Loading and validating tiles...")
            self.tiles, self.tile_size = self.load_and_validate_tiles(paths)

            # Report duplicates if any
            if self.duplicates:
                print(f"\nNote: Found {len(self.duplicates)} duplicate image(s)")

            # Step 3: Create tilemap
            print("\nStep 3: Creating tilemap...")
            tilemap = self.create_tilemap(self.tiles, self.tile_size)

            # Step 4: Save tilemap
            print("\nStep 4: Saving tilemap...")
            self.save_tilemap(tilemap)

            # Summary
            print("\n" + "=" * 50)
            print("SUMMARY")
            print("=" * 50)
            print(f"✓ Successfully processed {len(self.tiles)} tiles")
            print(f"✓ Tile size: {self.tile_size[0]}x{self.tile_size[1]} pixels")
            print(
                f"✓ Tilemap size: {self.tile_size[0] * len(self.tiles)}x{self.tile_size[1]} pixels"
            )
            if self.remove_background and self.background_remover:
                print(f"✓ Background removal: Applied")
            if self.duplicates:
                print(
                    f"⚠ {len(self.duplicates)} duplicate(s) found (included in tilemap)"
                )
            print(f"✓ Output saved to: {self.output_file}")

        except Exception as e:
            print(f"\nError: {e}")
            sys.exit(1)


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description="Create a horizontal tilemap from a list of image tiles with optional background removal.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example usage:
  python tilemap_creator.py tiles.txt output_tilemap.png
  python tilemap_creator.py tiles.txt output_tilemap.jpg
  
With background removal:
  python tilemap_creator.py tiles.txt output.png --remove-background
  python tilemap_creator.py tiles.txt output.png --remove-background --alpha-threshold 50
  python tilemap_creator.py tiles.txt output.png --remove-background --no-remove-shadows
  
Input file format (tiles.txt):
  /path/to/tile1.png
  /path/to/tile2.png
  /path/to/tile3.png
  ...
        """,
    )

    parser.add_argument(
        "input_file", help="Path to text file containing image paths (one per line)"
    )

    parser.add_argument(
        "output_file",
        nargs="?",
        default="tilemap.png",
        help="Path for output tilemap image (default: tilemap.png)",
    )

    # Background removal arguments
    parser.add_argument(
        "--remove-background",
        "-r",
        action="store_true",
        help="Enable background and noise removal for sprites",
    )

    parser.add_argument(
        "--alpha-threshold",
        "-a",
        type=int,
        default=30,
        help="Minimum alpha value to keep (0-255, default: 30)",
    )

    parser.add_argument(
        "--min-area",
        "-m",
        type=int,
        default=20,
        help="Minimum area for a region to be kept in pixels (default: 20)",
    )

    parser.add_argument(
        "--no-remove-shadows",
        action="store_true",
        help="Disable shadow removal (keep semi-transparent areas)",
    )

    args = parser.parse_args()

    # Validate alpha threshold
    if args.alpha_threshold < 0 or args.alpha_threshold > 255:
        print(
            f"Error: alpha-threshold must be between 0 and 255 (got {args.alpha_threshold})"
        )
        sys.exit(1)

    # Create and run the tilemap creator
    creator = TilemapCreator(
        args.input_file,
        args.output_file,
        remove_background=args.remove_background,
        alpha_threshold=args.alpha_threshold,
        min_area=args.min_area,
        remove_shadows=not args.no_remove_shadows,
    )
    creator.run()


if __name__ == "__main__":
    main()

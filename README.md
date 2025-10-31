# Tilemap Creator Script

A Python script that creates horizontal tilemaps from a list of image tiles. The script validates tile sizes, detects duplicates, combines tiles into a single tilemap image **with full transparency support**, and includes **advanced background/noise removal** for sprite cleanup.

## Features

- **Background/Noise Removal**: Advanced segmentation to clean sprites
- **Transparency Preservation**: Maintains transparent backgrounds and alpha channels
- **Shadow Removal**: Optionally removes semi-transparent shadows
- **Artifact Cleanup**: Removes noise, artifacts, and unwanted pixels
- **Size Validation**: Ensures all tiles are the same size
- **Duplicate Detection**: Identifies duplicate images using MD5 hashing
- **Format Support**: Works with PNG (with transparency) and JPEG/JPG images
- **Error Handling**: Gracefully handles missing files and invalid images
- **Detailed Logging**: Provides step-by-step progress updates

## Requirements

- Python 3.6+
- Pillow (PIL) library
- OpenCV (optional, for background removal)
- NumPy (installed with OpenCV)

Install requirements:
```bash
# Basic requirements
pip install Pillow

# For background removal features
pip install opencv-python numpy
```

## Usage

### Basic Usage

```bash
python tilemap_creator.py <input_file> [output_file]
```

- `input_file`: Text file containing paths to tile images (one per line)
- `output_file`: Output tilemap image path (default: tilemap.png)

### Background Removal Usage

```bash
# Enable background removal with default settings
python tilemap_creator.py tiles.txt output.png --remove-background

# Customize alpha threshold (0-255, higher = more aggressive)
python tilemap_creator.py tiles.txt output.png --remove-background --alpha-threshold 50

# Keep shadows (don't remove semi-transparent areas)
python tilemap_creator.py tiles.txt output.png --remove-background --no-remove-shadows

# Adjust minimum area for regions to keep (in pixels)
python tilemap_creator.py tiles.txt output.png --remove-background --min-area 30

# Combine multiple options
python tilemap_creator.py tiles.txt output.png -r -a 40 -m 25
```

### Examples

```bash
# Create tilemap without any cleanup
python tilemap_creator.py sprites.txt tilemap.png

# Clean sprites with moderate settings
python tilemap_creator.py sprites.txt tilemap_clean.png --remove-background

# Aggressive cleanup for very noisy sprites
python tilemap_creator.py sprites.txt tilemap_very_clean.png -r -a 60 -m 50

# Keep shadows and subtle effects
python tilemap_creator.py sprites.txt tilemap_shadows.png -r --no-remove-shadows
```

### Input File Format

Create a text file with one image path per line:

```
path/to/sprite1.png
path/to/sprite2.png
path/to/sprite3.png
```

## Background Removal Features

The script includes an advanced background removal system that uses computer vision techniques to clean up sprites:

### How It Works

1. **Alpha Threshold Filtering**: Removes pixels below a certain transparency level
2. **Contour Detection**: Identifies the main subject using edge detection
3. **Area Filtering**: Removes small noise regions based on minimum area
4. **Morphological Operations**: Smooths edges and fills gaps
5. **Edge Refinement**: Anti-aliases edges for professional appearance

### Parameters

- `--remove-background (-r)`: Enable background removal
- `--alpha-threshold (-a)`: Minimum alpha value to keep (0-255, default: 30)
  - Lower values (10-30): Keep more subtle details
  - Medium values (30-50): Balanced cleanup
  - Higher values (50-100): Aggressive removal
- `--min-area (-m)`: Minimum pixel area for regions (default: 20)
  - Smaller values: Keep tiny details
  - Larger values: Remove more noise
- `--no-remove-shadows`: Keep semi-transparent shadows and effects

### Use Cases

**Cleaning Game Assets:**
- Remove extraction artifacts from ripped sprites
- Clean up anti-aliasing halos
- Remove background noise from scanned artwork

**Shadow Management:**
- Remove unwanted drop shadows with default settings
- Keep stylistic shadows with `--no-remove-shadows`
- Fine-tune with alpha threshold

**Sprite Sheet Preparation:**
- Clean sprites before atlas packing
- Ensure consistent transparency
- Remove scanning artifacts

## Transparency Support

The script fully supports transparency:

- **Transparent Backgrounds**: Output tilemap has transparent background
- **Alpha Channel Preservation**: Individual tile transparency is maintained
- **PNG Format**: Best format for preserving transparency
- **JPEG Conversion**: When saving as JPEG, transparency converts to white

### Transparency Features:
- Tiles with transparent backgrounds remain transparent
- Partial transparency (alpha values) are preserved
- Tiles with transparent holes or gradients work correctly
- Background removal enhances transparency quality

## Output

The script creates a horizontal tilemap where:
- First tile in the list becomes the leftmost tile
- Each subsequent tile is placed to the right
- All tiles are aligned horizontally in a single row
- Background is transparent (for PNG format)
- Sprites are optionally cleaned of noise and artifacts

### Example Output Structure

If you have 4 tiles of 32x32 pixels each, the output will be:
- Tilemap dimensions: 128x32 pixels
- Layout: [Tile1][Tile2][Tile3][Tile4]
- Background: Transparent
- Sprites: Optionally cleaned

## Advanced Features

### Segmentation Technology

The background removal uses multiple techniques:
- **Edge Detection**: Canny edge detection for outline preservation
- **Contour Analysis**: OpenCV contours for subject identification
- **Morphological Processing**: Opening/closing for noise reduction
- **Gaussian Smoothing**: Anti-aliasing for professional edges

### Batch Processing

Process multiple sprite sheets efficiently:
```bash
# Create lists for different sprite types
echo "characters/*.png" > characters.txt
echo "items/*.png" > items.txt

# Process with different settings
python tilemap_creator.py characters.txt characters_clean.png -r -a 35
python tilemap_creator.py items.txt items_clean.png -r -a 45 --no-remove-shadows
```

## Error Handling

The script handles various error conditions:

- **Missing Files**: Skips and warns about non-existent files
- **Size Mismatch**: Excludes tiles that don't match expected size
- **Duplicates**: Warns about duplicates but includes them
- **Invalid Images**: Skips corrupted or unreadable images
- **Missing OpenCV**: Falls back to basic mode if OpenCV unavailable

## Sample Test Files

The repository includes sample files for testing:

- `tiles_list.txt`: List of valid tiles
- `transparent_tiles_list.txt`: List of tiles with transparency
- `dirty_sprites_list.txt`: List of sprites with noise and shadows
- `sample_tiles/`: Directory with regular tile images
- `sample_tiles_transparent/`: Directory with transparent tiles
- `sample_sprites_noisy/`: Directory with noisy sprites for testing

To test background removal:
```bash
# Test with noisy sprites
python tilemap_creator.py dirty_sprites_list.txt cleaned.png --remove-background

# Compare with original
python tilemap_creator.py dirty_sprites_list.txt original.png
```

## Image Mode Support

The script handles various image modes:
- **RGBA**: Full support with transparency
- **RGB**: Converted to RGBA for consistency
- **L** (Grayscale): Converted to RGBA
- **P** (Palette): Converted to RGBA, preserves transparency
- **LA** (Grayscale with Alpha): Converted to RGBA

## Performance Tips

- **Alpha Threshold**: Start with default (30) and adjust based on results
- **Min Area**: Increase for faster processing of large sprite sheets
- **Shadow Removal**: Disable for artistic sprites with intentional shadows
- **Batch Processing**: Process similar sprites together with same settings

## Troubleshooting

### "No valid tiles were loaded"
- Check that image paths in input file are correct
- Ensure image files exist and are readable
- Verify all images are valid PNG or JPEG files

### "All tiles must be the same size!"
- Ensure all tile images have identical dimensions
- The first valid image sets the expected size

### Background removal not working
- Install OpenCV: `pip install opencv-python`
- Check console for OpenCV availability message
- Adjust alpha threshold for your specific sprites

### Too much removed from sprites
- Lower the alpha threshold (try 20-30)
- Use `--no-remove-shadows` to keep subtle effects
- Reduce min-area parameter

### Not enough noise removed
- Increase alpha threshold (try 50-70)
- Increase min-area to remove small artifacts
- Ensure shadows removal is enabled (default)

### Transparency not showing
- Save as PNG format (not JPEG)
- Check that your image viewer supports transparency
- Verify source tiles have alpha channels

## Command Line Options

```
positional arguments:
  input_file            Path to text file containing image paths
  output_file           Path for output tilemap image (default: tilemap.png)

optional arguments:
  -h, --help           Show help message and exit
  -r, --remove-background
                       Enable background and noise removal
  -a, --alpha-threshold THRESHOLD
                       Minimum alpha value to keep (0-255, default: 30)
  -m, --min-area AREA  Minimum area for regions in pixels (default: 20)
  --no-remove-shadows  Keep semi-transparent shadows
```

## License

This script is provided as-is for sprite sheet and tilemap creation.

## Contributing

Suggestions for improvements:
- Additional segmentation algorithms
- Machine learning-based sprite detection
- Automatic shadow/highlight separation
- Multi-row tilemap layouts
- Sprite packing optimization

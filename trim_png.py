import sys
from PIL import Image

def trim_transparency(img_path, out_path):
    img = Image.open(img_path).convert("RGBA")
    # Get the alpha band
    alpha = img.split()[-1]
    # Get bounding box of non-zero alpha
    bbox = alpha.getbbox()
    if bbox:
        # Crop the image to the bounding box
        img_cropped = img.crop(bbox)
        img_cropped.save(out_path)
        print("Trimmed image successfully.")
    else:
        print("Image is entirely transparent.")

trim_transparency("./vox-show/static/octointel_mascot_nobg.png", "./vox-show/static/octointel_mascot_nobg.png")

from PIL import Image

def remove_white(img_path, out_path):
    img = Image.open(img_path).convert("RGBA")
    data = img.getdata()
    new_data = []

    for item in data:
        r, g, b, a = item
        
        # Determine how white the pixel is
        intensity = (r + g + b) / 3.0
        
        # The background is white (255), so distance to white is (255 - intensity)
        dist = 255 - intensity
        
        if dist < 5:
            # It's basically white -> fully transparent
            new_data.append((255, 255, 255, 0))
        else:
            # Scale the alpha so pure red (intensity ~100) becomes alpha 255
            # We scale by multiplying the distance so that edge pixels smoothly fade out
            alpha = min(255, int(dist * 1.6))
            new_data.append((232, 25, 44, alpha))
            
    img.putdata(new_data)
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    img.save(out_path, "PNG")

remove_white("/home/billionaire/.gemini/antigravity/brain/40928777-890e-47f6-bb71-dfd95f0388c7/octointel_vector_red_1776853255701.png", "./vox-show/static/octointel_mascot_nobg.png")

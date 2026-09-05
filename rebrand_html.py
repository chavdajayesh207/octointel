import re

def rebrand_html(path):
    with open(path, 'r') as f:
        content = f.read()

    # Case-insensitive but structured replacements
    replacements = [
        # UI / Branding
        (r'VOX SHOW', 'OctoIntel'),
        (r'VOX NEWS', 'Octo News'),
        (r'VoxIntel', 'OctoIntel'),
        (r'Vox Intelligence', 'Octo Intelligence'),
        (r'VoxLive', 'OctoLive'),
        (r'VOX', 'OCTO'),
        
        # CSS Variables & Classes
        (r'vox-red', 'octo-red'),
        (r'vox-score', 'octo-score'),
        (r'logo-vox', 'logo-octo'),
        
        # JS Logic / JSON Keys
        (r'vox_score', 'octo_score'),
        (r'voxintel_', 'octointel_'),
        (r'vox_user', 'octo_user'),
        (r'vox_', 'octo_'),
    ]

    for pattern, replacement in replacements:
        content = re.sub(pattern, replacement, content, flags=re.IGNORECASE)

    # Specific lower-case CSS cleanup if any missed (caution)
    content = content.replace('var(--vox-', 'var(--octo-')
    
    with open(path, 'w') as f:
        f.write(content)
    print("HTML Rebranding Complete.")

rebrand_html('index.html')

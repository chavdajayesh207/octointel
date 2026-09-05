import os
import re

def rebrand_backend(root_dir):
    replacements = [
        (r'Vox Intelligence Engine', 'Octo Intelligence Engine'),
        (r'Vox Show', 'OctoIntel'),
        (r'VOX SHOW', 'OCTOINTEL'),
        (r'VoxNews', 'OctoNews'),
        (r'VOX NEWS', 'OCTO NEWS'),
        (r'vox_score', 'octo_score'),
        (r'VOX Score', 'Octo Score'),
        (r'calculating_vox_score', 'calculating_octo_score'),
        (r'calculate_vox_score', 'calculate_octo_score'),
        (r'DB_NAME = "vox_intelligence"', 'DB_NAME = "octo_intelligence"'),
        (r'vox.db', 'octointel.db'),
        (r'voxintel_', 'octointel_'),
        (r'voxliveintelligence@gmail.com', 'octointel@gmail.com'),
        (r'V\.I\.E\.', 'O.I.E.'),
    ]

    for root, dirs, files in os.walk(root_dir):
        if 'venv' in root or '__pycache__' in root:
            continue
        for file in files:
            if file.endswith('.py') or file.endswith('.md'):
                path = os.path.join(root, file)
                with open(path, 'r') as f:
                    content = f.read()
                
                original = content
                for pattern, replacement in replacements:
                    content = re.sub(pattern, replacement, content, flags=re.IGNORECASE)
                
                if content != original:
                    with open(path, 'w') as f:
                        f.write(content)
                    print(f"Rebranded: {path}")

rebrand_backend('vox-show')

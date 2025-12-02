#!/usr/bin/env python3
"""
Script pour mettre à jour automatiquement le hash dans le fichier INO
"""
import hashlib
import re
import os
import sys

def update_ino_hash(ino_file="ota_secure.ino"):
    if not os.path.exists(ino_file):
        print(f"❌ Fichier non trouvé: {ino_file}")
        return None
    
    print(f"📖 Lecture du fichier: {ino_file}")
    
    with open(ino_file, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
    
    content_normalized = content.replace('\r\n', '\n').replace('\r', '\n')
    hash_value = hashlib.sha256(content_normalized.encode('utf-8')).hexdigest()
    
    print(f"🔐 Hash calculé: {hash_value[:16]}...")
    
    patterns = [
        r'const char\* CURRENT_CODE_HASH = ".*";',
        r'const char\*\s*CURRENT_CODE_HASH\s*=\s*".*"\s*;'
    ]
    
    replacement = f'const char* CURRENT_CODE_HASH = "{hash_value}";'
    
    new_content = content
    updated = False
    
    for pattern in patterns:
        if re.search(pattern, content, re.MULTILINE):
            new_content = re.sub(pattern, replacement, content, flags=re.MULTILINE)
            updated = True
            break
    
    if not updated:
        pattern_general = r'(CURRENT_CODE_HASH\s*=\s*")[^"]+(";)'
        if re.search(pattern_general, content):
            new_content = re.sub(pattern_general, r'\1' + hash_value + r'\2', content)
            updated = True
    
    if not updated:
        print("⚠️  Ligne CURRENT_CODE_HASH non trouvée")
        return hash_value
    
    with open(ino_file, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print(f"✅ Fichier mis à jour: {ino_file}")
    
    with open(ino_file, 'r', encoding='utf-8') as f:
        if hash_value in f.read():
            print("✅ Hash correctement inséré")
    
    return hash_value

if __name__ == "__main__":
    print("=" * 60)
    print("🔄 MISE À JOUR DU HASH SHA256")
    print("=" * 60)
    
    ino_file = "ota_secure.ino"
    if len(sys.argv) > 1:
        ino_file = sys.argv[1]
    
    hash_value = update_ino_hash(ino_file)
    
    if hash_value:
        print("\n✅ Hash mis à jour avec succès!")
        print(f"🔐 Hash complet: {hash_value}")
        print(f"📋 Hash court: {hash_value[:16]}...")
    else:
        print("❌ Échec de la mise à jour du hash")
    
    print("=" * 60)
#!/usr/bin/env python3
"""
Script pour compiler automatiquement et préparer la mise à jour OTA
"""
import os
import sys
import subprocess
import shutil
import json
from datetime import datetime
from update_hash import update_ino_hash

# Configuration
GITHUB_USER = "khaoullaaa"
GITHUB_REPO = "esp8266_ota_system"
GITHUB_TOKEN = ""
GITHUB_BRANCH = "main"

# Chemins
INO_FILE = "ota_secure.ino"
FIRMWARE_SOURCE = ".pio/build/esp8266/firmware.bin"
FIRMWARE_DEST = "firmware.bin"

def run_command(command, description):
    print(f"\n🔧 {description}")
    print(f"   Commande: {command}")
    
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        if result.returncode == 0:
            print(f"✅ {description} réussie")
            return True
        else:
            print(f"❌ {description} échouée")
            print(f"   Erreur: {result.stderr[:500]}")
            return False
    
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False

def check_platformio():
    print("🔍 Vérification PlatformIO...")
    
    try:
        result = subprocess.run(
            "platformio --version",
            shell=True,
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            print(f"✅ PlatformIO trouvé: {result.stdout.strip()}")
            return True
        else:
            print("❌ PlatformIO non trouvé")
            return False
    
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

def compile_firmware():
    print("\n" + "=" * 60)
    print("🔨 COMPILATION DU FIRMWARE")
    print("=" * 60)
    
    if not run_command("platformio run --target clean", "Nettoyage"):
        print("⚠️  Nettoyage échoué, continuation...")
    
    if not run_command("platformio run", "Compilation"):
        return False
    
    if not os.path.exists(FIRMWARE_SOURCE):
        print(f"❌ Firmware non généré: {FIRMWARE_SOURCE}")
        return False
    
    try:
        shutil.copy2(FIRMWARE_SOURCE, FIRMWARE_DEST)
        firmware_size = os.path.getsize(FIRMWARE_DEST)
        print(f"✅ Firmware copié: {FIRMWARE_DEST} ({firmware_size} bytes)")
        return True
    except Exception as e:
        print(f"❌ Erreur copie firmware: {e}")
        return False

def update_code_hash():
    print("\n" + "=" * 60)
    print("🔐 MISE À JOUR DU HASH")
    print("=" * 60)
    
    hash_value = update_ino_hash(INO_FILE)
    
    if hash_value:
        print("\n🔄 Recompilation avec nouveau hash...")
        return compile_firmware()
    
    return False

def upload_to_github():
    print("\n" + "=" * 60)
    print("📤 UPLOAD VERS GITHUB")
    print("=" * 60)
    
    if not os.path.exists(".git"):
        print("ℹ️  Dépôt git non initialisé")
        print("   Initialisez avec: git init")
        return False
    
    try:
        subprocess.run("git add .", shell=True, check=True)
        
        commit_message = f"OTA Update {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        subprocess.run(f'git commit -m "{commit_message}"', shell=True, check=True)
        
        subprocess.run("git push origin main", shell=True, check=True)
        
        print("✅ Push vers GitHub réussi")
        return True
    
    except subprocess.CalledProcessError as e:
        print(f"❌ Erreur git: {e}")
        return False
    except Exception as e:
        print(f"❌ Erreur upload: {e}")
        return False

def create_release_info():
    print("\n📝 Création des informations de release...")
    
    if os.path.exists(INO_FILE):
        with open(INO_FILE, 'r', encoding='utf-8') as f:
            content = f.read()
            import re
            match = re.search(r'CURRENT_CODE_HASH\s*=\s*"([^"]+)"', content)
            if match:
                current_hash = match.group(1)
            else:
                current_hash = "unknown"
    else:
        current_hash = "unknown"
    
    firmware_size = os.path.getsize(FIRMWARE_DEST) if os.path.exists(FIRMWARE_DEST) else 0
    
    release_info = {
        "version": datetime.now().strftime("%Y.%m.%d.%H%M"),
        "build_date": datetime.now().isoformat(),
        "code_hash": current_hash,
        "firmware_size": firmware_size
    }
    
    with open("release_info.json", "w", encoding='utf-8') as f:
        json.dump(release_info, f, indent=2)
    
    print(f"✅ Release info: {release_info['version']}")
    return release_info

def main():
    print("=" * 60)
    print("🚀 SYSTÈME DE BUILD OTA AUTOMATIQUE")
    print("=" * 60)
    
    if not check_platformio():
        print("❌ PlatformIO requis pour la compilation")
        sys.exit(1)
    
    if not os.path.exists(INO_FILE):
        print(f"❌ Fichier INO non trouvé: {INO_FILE}")
        sys.exit(1)
    
    print("\n📋 MENU DES OPTIONS:")
    print("1. 🔨 Compiler seulement")
    print("2. 🔐 Mettre à jour hash + compiler")
    print("3. 📤 Compiler + upload GitHub")
    print("4. 🔄 Tout faire (hash + compile + upload)")
    print("5. 🚪 Quitter")
    
    try:
        choice = input("\n👉 Votre choix (1-5): ").strip()
        
        if choice == "1":
            success = compile_firmware()
            if success:
                create_release_info()
        
        elif choice == "2":
            success = update_code_hash()
            if success:
                create_release_info()
        
        elif choice == "3":
            if compile_firmware():
                create_release_info()
                upload_to_github()
        
        elif choice == "4":
            if update_code_hash():
                create_release_info()
                upload_to_github()
        
        elif choice == "5":
            print("👋 Au revoir!")
            sys.exit(0)
        
        else:
            print("❌ Choix invalide")
            sys.exit(1)
    
    except KeyboardInterrupt:
        print("\n\n⏹️  Interrompu par l'utilisateur")
        sys.exit(0)
    
    except Exception as e:
        print(f"❌ Erreur: {e}")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("✅ PROCESSUS TERMINÉ")
    print("=" * 60)

if __name__ == "__main__":
    main()
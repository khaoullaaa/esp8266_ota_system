#!/usr/bin/env python3
"""
Serveur OTA avec synchronisation GitHub
"""
import requests
from flask import Flask, send_file, jsonify, request, render_template_string
import hashlib
import os
import datetime
import base64

app = Flask(__name__)

# ========== CONFIGURATION ==========
SERVER_IP = "192.168.1.84"
SERVER_PORT = 8000
SECRET_KEY = "MaCleSecreteOTA123!"
FIRMWARE_FILE = "firmware.bin"
CODE_FILE = "ota_secure.ino"

# ========== CONFIGURATION GITHUB ==========
GITHUB_USER = "khaoullaaa"
GITHUB_REPO = "esp8266_ota_system"
GITHUB_BRANCH = "main"
GITHUB_TOKEN = ""

# ========== FONCTIONS UTILITAIRES ==========
def calculate_hash(file_path):
    if not os.path.exists(file_path):
        return None
    
    hasher = hashlib.sha256()
    if file_path.endswith('.bin'):
        with open(file_path, 'rb') as f:
            while chunk := f.read(4096):
                hasher.update(chunk)
    else:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            content = content.replace('\r\n', '\n').replace('\r', '\n').strip()
            hasher.update(content.encode('utf-8'))
    
    return hasher.hexdigest()

def get_code_hash():
    return calculate_hash(CODE_FILE)

def get_firmware_hash():
    return calculate_hash(FIRMWARE_FILE)

# ========== FONCTIONS GITHUB ==========
def check_github_updates():
    try:
        print(f"🔍 Vérification GitHub: {GITHUB_USER}/{GITHUB_REPO}")
        
        code_url = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/contents/{CODE_FILE}"
        
        headers = {
            "User-Agent": "OTA-Server",
            "Accept": "application/vnd.github.v3+json"
        }
        
        if GITHUB_TOKEN and GITHUB_TOKEN.strip():
            headers["Authorization"] = f"token {GITHUB_TOKEN}"
        
        response = requests.get(code_url, headers=headers, params={"ref": GITHUB_BRANCH}, timeout=10)
        
        if response.status_code != 200:
            return {
                'has_update': False,
                'error': f"Erreur GitHub: {response.status_code}",
                'github_hash': None,
                'local_hash': None
            }
        
        data = response.json()
        
        if 'content' not in data or 'encoding' not in data:
            return {
                'has_update': False,
                'error': "Format de réponse GitHub invalide",
                'github_hash': None,
                'local_hash': None
            }
        
        if data['encoding'] != 'base64':
            return {
                'has_update': False,
                'error': f"Encodage non supporté: {data['encoding']}",
                'github_hash': None,
                'local_hash': None
            }
        
        github_content = base64.b64decode(data['content']).decode('utf-8')
        github_hash = hashlib.sha256(github_content.encode('utf-8')).hexdigest()
        
        local_hash = get_code_hash()
        
        if local_hash is None:
            return {
                'has_update': True,
                'github_hash': github_hash,
                'local_hash': None,
                'message': 'Fichier local non trouvé'
            }
        
        has_update = github_hash != local_hash
        
        return {
            'has_update': has_update,
            'github_hash': github_hash,
            'local_hash': local_hash,
            'message': 'Mise à jour disponible' if has_update else 'Déjà à jour'
        }
    
    except requests.exceptions.RequestException as e:
        return {
            'has_update': False,
            'error': f"Erreur connexion: {str(e)}",
            'github_hash': None,
            'local_hash': None
        }
    except Exception as e:
        return {
            'has_update': False,
            'error': f"Erreur inattendue: {str(e)}",
            'github_hash': None,
            'local_hash': None
        }

def download_from_github(file_path, github_path):
    try:
        url = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}/{github_path}"
        
        print(f"📥 Téléchargement: {url}")
        response = requests.get(url, timeout=15)
        
        if response.status_code == 200:
            mode = 'wb' if file_path.endswith('.bin') else 'w'
            
            if mode == 'wb':
                with open(file_path, 'wb') as f:
                    f.write(response.content)
            else:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(response.text)
            
            print(f"✅ Téléchargé: {file_path}")
            return True
        else:
            print(f"❌ Erreur téléchargement: {response.status_code}")
            return False
    
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

def sync_with_github():
    print("🔄 Synchronisation avec GitHub...")
    
    files_to_sync = [
        (CODE_FILE, CODE_FILE),
        (FIRMWARE_FILE, FIRMWARE_FILE)
    ]
    
    success_count = 0
    
    for local_file, github_file in files_to_sync:
        if download_from_github(local_file, github_file):
            success_count += 1
    
    return success_count == len(files_to_sync)

# ========== ROUTES FLASK ==========
@app.route('/check_code')
def check_code():
    client_hash = request.args.get('hash', '')
    server_hash = get_code_hash()
    
    if server_hash is None:
        return jsonify({
            'error': 'Code non trouvé sur le serveur',
            'timestamp': datetime.datetime.now().isoformat()
        }), 404
    
    code_changed = client_hash != server_hash
    
    response = {
        'code_changed': code_changed,
        'server_hash': server_hash,
        'message': 'MISE À JOUR DISPONIBLE' if code_changed else 'DÉJÀ À JOUR',
        'timestamp': datetime.datetime.now().isoformat()
    }
    
    print(f"🔍 Vérification code: Client={client_hash[:16] if client_hash else 'none'}..., Changé={code_changed}")
    return jsonify(response)

@app.route('/latest.json')
def latest():
    code_hash = get_code_hash()
    firmware_hash = get_firmware_hash()
    
    if code_hash is None:
        return jsonify({'error': 'Code non trouvé'}), 404
    
    if firmware_hash is None:
        return jsonify({'error': 'Firmware non trouvé'}), 404
    
    signature = hashlib.sha256((code_hash + SECRET_KEY).encode()).hexdigest()
    
    response = {
        'code_hash': code_hash,
        'firmware_hash': firmware_hash,
        'url': f'http://{SERVER_IP}:{SERVER_PORT}/firmware.bin',
        'signature': signature,
        'size': os.path.getsize(FIRMWARE_FILE) if os.path.exists(FIRMWARE_FILE) else 0,
        'timestamp': datetime.datetime.now().isoformat()
    }
    
    print(f"📄 latest.json envoyé: hash={code_hash[:16]}...")
    return jsonify(response)

@app.route('/firmware.bin')
def firmware():
    if os.path.exists(FIRMWARE_FILE):
        print(f"📥 Envoi firmware: {FIRMWARE_FILE} ({os.path.getsize(FIRMWARE_FILE)} bytes)")
        return send_file(FIRMWARE_FILE, as_attachment=True, download_name='firmware.bin')
    return jsonify({'error': 'Firmware non trouvé'}), 404

@app.route('/sync_github', methods=['POST', 'GET'])
def sync_github_route():
    print("🔄 Synchronisation GitHub demandée...")
    
    if sync_with_github():
        return jsonify({
            'success': True,
            'message': 'Synchronisation réussie avec GitHub',
            'code_hash': get_code_hash(),
            'firmware_hash': get_firmware_hash(),
            'timestamp': datetime.datetime.now().isoformat()
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Échec synchronisation GitHub',
            'timestamp': datetime.datetime.now().isoformat()
        }), 500

@app.route('/check_github')
def check_github():
    result = check_github_updates()
    return jsonify({
        **result,
        'timestamp': datetime.datetime.now().isoformat(),
        'config': {
            'user': GITHUB_USER,
            'repo': GITHUB_REPO,
            'branch': GITHUB_BRANCH
        }
    })

@app.route('/')
def index():
    code_hash = get_code_hash()
    firmware_hash = get_firmware_hash()
    
    html_template = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>OTA Server - {{ ip }}:{{ port }}</title>
        <meta charset="utf-8">
        <style>
            body { font-family: Arial; padding: 20px; }
            .container { max-width: 800px; margin: 0 auto; }
            header { background: #667eea; color: white; padding: 20px; border-radius: 10px 10px 0 0; }
            .card { background: #f8f9fa; padding: 20px; margin: 20px 0; border-radius: 5px; }
            .hash { font-family: monospace; background: #e9ecef; padding: 10px; border-radius: 5px; }
            .btn { background: #667eea; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; }
            .btn:hover { background: #5a67d8; }
        </style>
        <script>
            function syncWithGitHub() {
                const btn = document.getElementById('sync-btn');
                btn.innerHTML = 'Synchronisation...';
                btn.disabled = true;
                
                fetch('/sync_github', { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            alert('✅ Synchronisation réussie!');
                            location.reload();
                        } else {
                            alert('❌ Erreur: ' + data.message);
                        }
                    })
                    .finally(() => {
                        btn.innerHTML = '🔄 Synchroniser avec GitHub';
                        btn.disabled = false;
                    });
            }
        </script>
    </head>
    <body>
        <div class="container">
            <header>
                <h1>🚀 Serveur OTA ESP8266</h1>
                <h2>{{ ip }}:{{ port }}</h2>
            </header>
            
            <div class="card">
                <h3>📊 État du système</h3>
                <p><strong>Serveur:</strong> ✅ Opérationnel</p>
                <button onclick="syncWithGitHub()" class="btn" id="sync-btn">
                    🔄 Synchroniser avec GitHub
                </button>
            </div>
            
            <div class="card">
                <h3>🔑 Hash du code</h3>
                <div class="hash">{{ code_hash if code_hash else 'Non disponible' }}</div>
            </div>
            
            <div class="card">
                <h3>🔑 Hash du firmware</h3>
                <div class="hash">{{ firmware_hash if firmware_hash else 'Non disponible' }}</div>
            </div>
            
            <div class="card">
                <h3>🔗 URLs de l'API</h3>
                <ul>
                    <li><a href="/check_code?hash=VOTRE_HASH">/check_code?hash=VOTRE_HASH</a></li>
                    <li><a href="/latest.json">/latest.json</a></li>
                    <li><a href="/firmware.bin">/firmware.bin</a></li>
                    <li><a href="/check_github">/check_github</a></li>
                </ul>
            </div>
        </div>
    </body>
    </html>
    '''
    
    return render_template_string(
        html_template,
        ip=SERVER_IP,
        port=SERVER_PORT,
        code_hash=code_hash,
        firmware_hash=firmware_hash
    )

# ========== DÉMARRAGE ==========
if __name__ == '__main__':
    print("=" * 60)
    print("🚀 SERVEUR OTA AVEC GITHUB")
    print("=" * 60)
    print(f"📍 Adresse: http://{SERVER_IP}:{SERVER_PORT}")
    print(f"🌐 GitHub: {GITHUB_USER}/{GITHUB_REPO}")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=SERVER_PORT, debug=False)
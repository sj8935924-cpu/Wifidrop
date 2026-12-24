import io
import os
import socket
import zipfile
from functools import wraps
from flask import Flask, request, render_template_string, send_from_directory, send_file, redirect, url_for, session

app = Flask(__name__)
app.secret_key = os.urandom(24)
env_file = os.path.join(os.path.dirname(__file__), '.env')
if os.path.exists(env_file):
    with open(env_file) as ef:
        for line in ef:
                os.environ['WIFIDROP_PIN'] = line.strip().split('=', 1)[1].strip('"\'')
                os.environ['WIFIDROP_PIN'] = line.strip().split('=', 1)[1].strip('"\'')
PIN = os.environ.get('WIFIDROP_PIN', '1234')

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
NOTE_FILE = os.path.join(os.path.dirname(__file__), 'notes.txt')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.bmp'}
VIDEO_EXTS = {'.mp4', '.webm', '.mov', '.mkv', '.ogg'}
AUDIO_EXTS = {'.mp3', '.wav', '.m4a', '.aac', '.flac', '.opus'}

LOGIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="icon" href="data:image/svg+xml,<svg xmlns=%27http://w3.org viewBox=%270 0 100 100%27><rect width=%27100%27 height=%27100%27 rx=%2720%27 fill=%27%232ea043%27/><text y=%27.9em%27 font-size=%2775%27 x=%2712%27>📡</text></svg>">
    <title>Login - Termux Wi-Fi Drop</title>
    <style>
        body { font-family: sans-serif; max-width: 350px; margin: 80px auto; padding: 0 15px; background: #121212; color: #eee; text-align: center; }
        input { width: 100%; padding: 12px; font-size: 18px; text-align: center; background: #1e1e1e; color: #fff; border: 1px solid #333; border-radius: 4px; box-sizing: border-box; }
        button { width: 100%; background: #2ea043; color: white; border: none; padding: 12px; margin-top: 12px; font-size: 16px; cursor: pointer; border-radius: 4px; }
        .err { color: #f85149; margin-bottom: 10px; }
    </style>
</head>
<body>
    <h2>Enter PIN</h2>
    {% if error %}<div class="err">{{ error }}</div>{% endif %}
    <form method="POST">
        <input type="password" name="pin" inputmode="numeric" placeholder="••••" autofocus required>
        <button type="submit">Unlock</button>
    </form>
</body>
</html>
"""

MAIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="icon" href="data:image/svg+xml,<svg xmlns=%27http://w3.org viewBox=%270 0 100 100%27><rect width=%27100%27 height=%27100%27 rx=%2720%27 fill=%27%232ea043%27/><text y=%27.9em%27 font-size=%2775%27 x=%2712%27>📡</text></svg>">
    <title>Termux Wi-Fi Drop</title>
    <style>
        body { font-family: sans-serif; max-width: 600px; margin: 20px auto; padding: 0 15px; background: #121212; color: #eee; }
        .header { display: flex; justify-content: space-between; align-items: center; }
        textarea { width: 100%; height: 110px; background: #1e1e1e; color: #fff; border: 1px solid #333; padding: 8px; box-sizing: border-box; border-radius: 4px; }
        button { background: #2ea043; color: white; border: none; padding: 8px 14px; margin-top: 8px; cursor: pointer; border-radius: 4px; font-size: 14px; }
        .btn-sec { background: #30363d; margin-left: 6px; }
        .btn-del { background: #da3633; padding: 4px 10px; margin: 0; font-size: 13px; }
        .dropzone { border: 2px dashed #333; border-radius: 6px; padding: 18px; text-align: center; background: #181818; transition: border-color 0.2s; }
        .dropzone.dragover { border-color: #2ea043; background: #1c261e; }
        .files-header { display: flex; justify-content: space-between; align-items: center; margin-top: 22px; }
        .file-info { display: flex; flex-direction: column; overflow: hidden; }
        .file-meta { font-size: 12px; color: #8b949e; margin-top: 2px; }
        a { color: #58a6ff; text-decoration: none; word-break: break-all; }
        ul { list-style: none; padding: 0; }
        .preview-media { max-width: 100%; max-height: 300px; border-radius: 6px; margin-top: 8px; background: #000; }
        .preview-audio { width: 100%; margin-top: 8px; height: 38px; }
        .progress-wrap { display: none; margin-top: 10px; background: #1e1e1e; border-radius: 6px; overflow: hidden; border: 1px solid #333; }
        .progress-bar { height: 22px; width: 0%; background: #2ea043; color: #fff; font-size: 12px; font-weight: bold; line-height: 22px; text-align: center; transition: width 0.1s; }
        li { display: flex; flex-direction: column; align-items: center; padding: 10px 0; border-bottom: 1px solid #222; gap: 10px; }
    </style>
</head>
<body>
    <div class="header">
        <h2>Termux Wi-Fi Drop</h2>
        <a href="/logout" style="color: #8b949e; font-size: 14px;">Lock</a>
    </div>

    <form method="POST" action="/note">
        <textarea id="noteBox" name="note" placeholder="Paste shared text or links here...">{{ note }}</textarea><br>
        <button type="submit">Save Note</button>
        <button type="button" class="btn-sec" onclick="copyNote()">Copy Text</button>
    </form>

    <hr style="border-color:#333; margin: 20px 0;">

    <form id="uploadForm" method="POST" action="/upload" enctype="multipart/form-data">
        <div id="dropzone" class="dropzone">
            <p style="margin: 0 0 10px 0; color: #8b949e;">Drag & drop files here or pick multiple files</p>
            <input id="fileInput" type="file" name="files" multiple required>
        </div>
        <button type="submit" id="uploadBtn">Upload Selected</button>
        <div id="progressWrap" class="progress-wrap">
            <div id="progressBar" class="progress-bar">0%</div>
        </div>
    </form>

    <div class="files-header">
        <h3 style="margin: 0;">Stored Files ({{ files|length }})</h3>
        {% if files %}
        <div>
            <a href="/download-all"><button type="button" class="btn-sec" style="margin:0;">Download ZIP</button></a>
            <form method="POST" action="/clear-all" style="display:inline;" onsubmit="return confirm('Delete all uploaded files?');">
                <button type="submit" class="btn-del" style="padding: 8px 10px; margin-left: 4px;">Clear All</button>
            </form>
        </div>
        {% endif %}
    </div>

    <ul>
        {% for f in files %}
        <li>
            <div style="display:flex; justify-content:space-between; align-items:center; width:100%;">
                <div class="file-info">
                    <a href="/preview/{{ f.name }}" target="_blank">{{ f.name }}</a>
                    <span class="file-meta">{{ f.size }}</span>
                </div>
                <div style="display:flex; gap:6px;">
                    <a href="/files/{{ f.name }}"><button type="button" style="padding:4px 10px; margin:0; font-size:13px;">Download</button></a>
                    <form method="POST" action="/delete/{{ f.name }}" style="margin:0;">
                        <button type="submit" class="btn-del">Delete</button>
                    </form>
                </div>
            </div>
            {% if f.kind == 'image' %}<img src="/preview/{{ f.name }}" class="preview-media" loading="lazy">{% endif %}
            {% if f.kind == 'video' %}<video src="/preview/{{ f.name }}" controls preload="metadata" class="preview-media"></video>{% endif %}
            {% if f.kind == 'audio' %}<audio src="/preview/{{ f.name }}" controls preload="metadata" class="preview-audio"></audio>{% endif %}
        </li>
        {% else %}
        <li style="color:#8b949e;">No files uploaded yet.</li>
        {% endfor %}
    </ul>

    <script>
        function copyNote() {
            const box = document.getElementById('noteBox');
            box.select();
            navigator.clipboard.writeText(box.value);
            alert('Copied to clipboard!');
        }

        const dz = document.getElementById('dropzone');
        const fi = document.getElementById('fileInput');
        dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('dragover'); });
        dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
        function uploadWithProgress() {
            if (!fi.files.length) return;
            const formData = new FormData();
            for (const file of fi.files) formData.append('files', file);
            const wrap = document.getElementById('progressWrap');
            const bar = document.getElementById('progressBar');
            const btn = document.getElementById('uploadBtn');
            wrap.style.display = 'block';
            btn.disabled = true;
            btn.textContent = 'Uploading...';

            const xhr = new XMLHttpRequest();
            xhr.open('POST', '/upload', true);
            xhr.upload.onprogress = e => {
                if (e.lengthComputable) {
                    const pct = Math.round((e.loaded / e.total) * 100);
                    bar.style.width = pct + '%';
                    bar.textContent = pct + '%';
                }
            };
            xhr.onload = () => location.reload();
            xhr.onerror = () => { alert('Upload failed'); btn.disabled = false; btn.textContent = 'Upload Selected'; };
            xhr.send(formData);
        }

        document.getElementById('uploadForm').addEventListener('submit', e => {
            e.preventDefault();
            uploadWithProgress();
        });

        dz.addEventListener('drop', e => {
            e.preventDefault();
            dz.classList.remove('dragover');
            if (e.dataTransfer.files.length) {
                fi.files = e.dataTransfer.files;
                uploadWithProgress();
            }
        });
    </script>
</body>
</html>
"""

def format_size(size_bytes):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}" if unit != 'B' else f"{size_bytes} B"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('auth'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form.get('pin') == PIN:
            session['auth'] = True
            return redirect(url_for('index'))
        error = "Incorrect PIN"
    return render_template_string(LOGIN_HTML, error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    note = open(NOTE_FILE).read() if os.path.exists(NOTE_FILE) else ""
    file_list = []
    for name in sorted(os.listdir(UPLOAD_FOLDER)):
        full_path = os.path.join(UPLOAD_FOLDER, name)
        if os.path.isfile(full_path):
            file_list.append({
                'name': name,
                'size': format_size(os.path.getsize(full_path)), 'kind': ('image' if os.path.splitext(name)[1].lower() in IMAGE_EXTS else ('video' if os.path.splitext(name)[1].lower() in VIDEO_EXTS else ('audio' if os.path.splitext(name)[1].lower() in AUDIO_EXTS else 'other')))
            })
    return render_template_string(MAIN_HTML, note=note, files=file_list)

@app.route('/note', methods=['POST'])
@login_required
def save_note():
    with open(NOTE_FILE, 'w') as f:
        f.write(request.form.get('note', ''))
    return redirect(url_for('index'))

@app.route('/upload', methods=['POST'])
@login_required
def upload_file():
    for file in request.files.getlist('files'):
        if file and file.filename:
            file.save(os.path.join(UPLOAD_FOLDER, os.path.basename(file.filename)))
    return redirect(url_for('index'))

@app.route('/download-all')
@login_required
def download_all():
    memory_file = io.BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        for name in os.listdir(UPLOAD_FOLDER):
            full_path = os.path.join(UPLOAD_FOLDER, name)
            if os.path.isfile(full_path):
                zf.write(full_path, arcname=name)
    memory_file.seek(0)
    return send_file(memory_file, download_name='wifidrop-files.zip', as_attachment=True)

@app.route('/clear-all', methods=['POST'])
@login_required
def clear_all():
    for name in os.listdir(UPLOAD_FOLDER):
        full_path = os.path.join(UPLOAD_FOLDER, name)
        if os.path.isfile(full_path):
            os.remove(full_path)
    return redirect(url_for('index'))

@app.route('/delete/<path:filename>', methods=['POST'])
@login_required
def delete_file(filename):
    target = os.path.join(UPLOAD_FOLDER, os.path.basename(filename))
    if os.path.exists(target):
        os.remove(target)
    return redirect(url_for('index'))

@app.route('/preview/<path:filename>')
@login_required
def preview_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=False)

@app.route('/files/<path:filename>')
@login_required
def download_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)

if __name__ == '__main__':
    local_ip = get_local_ip()
    url = f"http://{local_ip}:8000"
    print(f"\n[*] Termux Wi-Fi Drop running at: {url}  (PIN: {PIN})\n")
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.print_ascii(invert=True)
    except ImportError:
        pass
    app.run(host='0.0.0.0', port=8000)

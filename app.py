import os
from functools import wraps
from flask import Flask, request, render_template_string, send_from_directory, redirect, url_for, session

app = Flask(__name__)
app.secret_key = os.urandom(24)
PIN = "1234"

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
NOTE_FILE = os.path.join(os.path.dirname(__file__), 'notes.txt')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

LOGIN_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://w3.org' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📡</text></svg>">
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
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://w3.org' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📡</text></svg>">
    <title>Termux Wi-Fi Drop</title>
    <style>
        body { font-family: sans-serif; max-width: 650px; margin: 20px auto; padding: 0 15px; background: #121212; color: #eee; }
        .header { display: flex; justify-content: space-between; align-items: center; }
        textarea { width: 100%; height: 110px; background: #1e1e1e; color: #fff; border: 1px solid #333; padding: 8px; box-sizing: border-box; border-radius: 4px; }
        button { background: #2ea043; color: white; border: none; padding: 8px 14px; margin-top: 8px; cursor: pointer; border-radius: 4px; }
        .btn-sec { background: #30363d; margin-left: 6px; }
        .btn-del { background: #da3633; padding: 4px 10px; margin: 0; font-size: 13px; }
        a { color: #58a6ff; text-decoration: none; word-break: break-all; }
        ul { list-style: none; padding: 0; }
        li { padding: 12px 0; border-bottom: 1px solid #222; }
        .row { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
        video, audio, img { width: 100%; max-height: 300px; margin-top: 10px; border-radius: 6px; background: #000; }
        progress { width: 100%; height: 14px; margin-top: 10px; display: none; }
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
        <input type="file" id="fileInput" name="file" required><br>
        <button type="submit">Upload File</button>
        <progress id="progBar" value="0" max="100"></progress>
    </form>

    <h3>Stored Files</h3>
    <ul>
        {% for f in files %}
            {% set ext = f.rsplit('.', 1)[-1].lower() if '.' in f else '' %}
            <li>
                <div class="row">
                    <a href="/files/{{ f }}">{{ f }}</a>
                    <form method="POST" action="/delete/{{ f }}" style="margin:0;">
                        <button type="submit" class="btn-del">Delete</button>
                    </form>
                </div>
                {% if ext in ['mp4', 'webm', 'mov'] %}
                    <video controls preload="metadata" src="/preview/{{ f }}"></video>
                {% elif ext in ['mp3', 'wav', 'ogg', 'm4a'] %}
                    <audio controls preload="metadata" src="/preview/{{ f }}"></audio>
                {% elif ext in ['png', 'jpg', 'jpeg', 'gif', 'webp'] %}
                    <img src="/preview/{{ f }}" alt="{{ f }}">
                {% endif %}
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
        document.getElementById('uploadForm').onsubmit = function(e) {
            e.preventDefault();
            const file = document.getElementById('fileInput').files[0];
            if (!file) return;
            const bar = document.getElementById('progBar');
            bar.style.display = 'block';
            const xhr = new XMLHttpRequest();
            xhr.upload.onprogress = function(ev) {
                if (ev.lengthComputable) bar.value = (ev.loaded / ev.total) * 100;
            };
            xhr.onload = function() { window.location.reload(); };
            const fd = new FormData();
            fd.append('file', file);
            xhr.open('POST', '/upload');
            xhr.send(fd);
        };
    </script>
</body>
</html>
"""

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
    files = sorted(os.listdir(UPLOAD_FOLDER))
    return render_template_string(MAIN_HTML, note=note, files=files)

@app.route('/note', methods=['POST'])
@login_required
def save_note():
    with open(NOTE_FILE, 'w') as f:
        f.write(request.form.get('note', ''))
    return redirect(url_for('index'))

@app.route('/upload', methods=['POST'])
@login_required
def upload_file():
    file = request.files.get('file')
    if file and file.filename:
        file.save(os.path.join(UPLOAD_FOLDER, os.path.basename(file.filename)))
    return ('', 204)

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
    app.run(host='0.0.0.0', port=8000)

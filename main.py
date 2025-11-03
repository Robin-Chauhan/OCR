from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
from flask_sqlalchemy import SQLAlchemy
import os
from datetime import datetime
import base64
import requests
import json

UPLOAD_FOLDER = r'D:\uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:postgres@localhost:5432/pic_bot'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

db = SQLAlchemy(app)

class uploads(db.Model):
    __tablename__ = "uploads"
    id = db.Column(db.Integer, autoincrement=True, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)
    filepath = db.Column(db.String(500), nullable=False)
    descriptin = db.Column(db.String(500))  # keep typo as you instructed
    uploadtime = db.Column(db.DateTime)

with app.app_context():
    db.create_all()

# Ensure upload folder exists
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def encode_image(image_path):
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

@app.route('/submit', methods=['POST'])
def submit():
    if 'file' not in request.files:
        return jsonify({'message': 'No file part in the request'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'message': 'No file selected'}), 400

    if file and allowed_file(file.filename):
        try:
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            uploadtime = datetime.utcnow()
            upload = uploads(filename=filename, filepath=filepath, uploadtime=uploadtime)
            db.session.add(upload)
            db.session.commit()

            # Encode image and prepare payload
            image_base64 = encode_image(filepath)

            payload = {
                "model": "llava",
                "prompt": "You are an intelligent document understanding assistant. You specialize in extracting key personal information from identity documents or similar forms. You are accurate, concise, and format your output in a structured way. ",
                "images": [image_base64],
                "stream": True
            }

            response = requests.post("http://localhost:11434/api/generate", json=payload, stream=True)

            if response.status_code != 200:
                print("LLaVA API error:", response.text)
                return jsonify({'message': 'Failed to generate image description'}), 500

            caption = ""
            for line in response.iter_lines():
                if line:
                    decoded = line.decode("utf-8")
                    print("Streamed line:", decoded)
                    try:
                        json_line = json.loads(decoded)
                        caption += json_line.get("response", "")
                    except Exception as e:
                        print("Error decoding streamed JSON:", e)

            caption = caption.strip()
            print("Final caption:", caption)

            # Save in the descriptin column (as per your schema)
            upload.descriptin = caption
            db.session.commit()

            return jsonify({
                'message': f'File \"{filename}\" uploaded and analyzed successfully.',
                'caption': caption
            }), 200

        except Exception as e:
            print("Exception:", e)
            return jsonify({'message': f'File upload failed: {str(e)}'}), 500

    return jsonify({'message': 'File type not allowed'}), 400

@app.route('/')
def index():
    return render_template('index.html')

if __name__ == "__main__":
    app.run(debug=True)

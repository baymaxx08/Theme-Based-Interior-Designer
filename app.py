from flask import Flask, render_template, request, redirect, url_for, session, send_file, jsonify, flash
from PIL import Image
import numpy as np
import io
import os
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
import base64

try:
    import torch
except ImportError:
    torch = None

try:
    from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
except ImportError:
    SegformerForSemanticSegmentation = None
    SegformerImageProcessor = None

try:
    import cv2
except ImportError:
    cv2 = None

try:
    from diffusers import StableDiffusionPipeline
except ImportError:
    StableDiffusionPipeline = None

try:
    from torchvision import transforms
except ImportError:
    transforms = None


# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-change-me')
os.makedirs(app.instance_path, exist_ok=True)

# Setup device
device = "cpu"
dtype = None
if torch is not None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

# Lazy-load the heavy Stable Diffusion pipeline only when the image endpoint is used.
# This keeps the Flask app responsive even on machines without the model cached yet.
pipe = None

def load_stable_diffusion_pipeline():
    global pipe
    if pipe is not None:
        return pipe
    if StableDiffusionPipeline is None or torch is None:
        print("Stable Diffusion dependencies are not installed; image generation is disabled.")
        return None

    try:
        pipe = StableDiffusionPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5",
            torch_dtype=dtype
        )
        pipe.to(device)
        pipe.safety_checker = lambda images, **kwargs: (images, [False] * len(images))
        return pipe
    except Exception as e:
        print(f"Error loading Stable Diffusion pipeline: {e}")
        return None

# Wall color options
color_options = {
    "Charcoal": (54, 69, 79), "Navy Blue": (0, 0, 128), "Forest Green": (34, 139, 34),
    "Maroon": (128, 0, 0), "Deep Purple": (48, 25, 52), "Dark Slate Gray": (47, 79, 79),
    "Indigo": (75, 0, 130), "Dark Olive Green": (85, 107, 47), "Chocolate": (123, 63, 0),
    "Saddle Brown": (139, 69, 19), "Crimson": (220, 20, 60), "Teal": (0, 128, 128),
    "Midnight Blue": (25, 25, 112), "Dark Cyan": (0, 139, 139), "Dark Magenta": (139, 0, 139),
}

# Load Segformer model once
model_dir = "./segformer_model"
if SegformerImageProcessor is not None and SegformerForSemanticSegmentation is not None:
    try:
        processor = SegformerImageProcessor.from_pretrained(model_dir, local_files_only=True)
        model = SegformerForSemanticSegmentation.from_pretrained(model_dir, local_files_only=True)
    except Exception as e:
        print(f"Error loading Segformer model: {e}")
        processor, model = None, None
else:
    print("Transformers dependencies are not installed; wall painting and height prediction are disabled.")
    processor, model = None, None

# Configure database
database_path = os.path.join(app.instance_path, 'users.db').replace('\\', '/')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{database_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# User model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

with app.app_context():
    db.create_all()

# Routes
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session['username'] = email
            return redirect(url_for('selectroom'))
        else:
            flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')

        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('register.html')

        hashed_password = generate_password_hash(password)
        new_user = User(email=email, password=hashed_password)
        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    return render_template('register.html')

@app.route('/selectroom', methods=['GET', 'POST'])
def selectroom():
    if request.method == 'POST':
        room_type = request.form['room_type']
        return redirect(url_for('designer', room_type=room_type))
    return render_template('selectroom.html')

@app.route('/designer')
def designer():
    room_type = request.args.get('room_type', 'Hall')
    return render_template('index.html', room_type=room_type)

@app.route('/text_to_image')
def text_to_image():
    return render_template('text_to_image.html')

@app.route('/generate_stable_diffusion_image', methods=['POST'])
def generate_stable_diffusion_image():
    global pipe
    pipe = load_stable_diffusion_pipeline()
    if pipe is None:
        return jsonify({'error': 'Stable Diffusion model could not be loaded. The model may still be downloading or the environment is missing dependencies.'}), 500

    prompt = request.form.get('prompt')
    if not prompt:
        return jsonify({'error': 'No text prompt provided'}), 400

    try:
        if device == "cuda":
            with torch.autocast('cuda'):
                result = pipe(prompt, guidance_scale=7.5, num_inference_steps=25)
        else:
            with torch.no_grad():
                result = pipe(prompt, guidance_scale=7.5, num_inference_steps=25)

        image = result.images[0].resize((512, 512))

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()

        return jsonify({'image': img_str})

    except Exception as e:
        return jsonify({'error': f'Error generating image: {e}'}), 500

@app.route('/paint_wall', methods=['POST'])
def paint_wall():
    if 'image' not in request.files:
        return jsonify({'error': 'No image uploaded'}), 400

    image_file = request.files['image']
    color_name = request.form.get('color')
    if not color_name:
        return jsonify({'error': 'No color selected'}), 400

    painted = paint_wall_on_image(image_file, color_name)
    if painted:
        return send_file(io.BytesIO(painted), mimetype='image/png')
    return jsonify({'error': 'Painting wall failed'}), 500

@app.route('/predict_height', methods=['POST'])
def predict_height():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    try:
        img = Image.open(file.stream)

        # 🔥 Here you should run your **real ML model** to predict height.
        # Right now, we'll use a simple fake estimator based on image size:
        width, height = img.size
        estimated_height = 2.7 + (height / 1000.0)  # very simple fake logic

        return jsonify({'height': round(estimated_height, 2)})

    except Exception as e:
        print('Error predicting height:', e)
        return jsonify({'error': 'Failed to predict height'}), 500


def paint_wall_on_image(image_file, color_name):
    try:
        image = Image.open(image_file).convert("RGB")
        if not processor or not model:
            raise Exception("Segformer model not loaded.")

        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            outputs = model(**inputs)

        logits = outputs.logits
        preds = torch.argmax(logits, dim=1).squeeze(0).cpu().numpy()

        original_width, original_height = image.size
        segmentation = np.array(Image.fromarray(preds.astype(np.uint8)).resize(
            (original_width, original_height), resample=Image.NEAREST))

        wall_class = 0
        wall_mask = segmentation == wall_class

        img_array = np.array(image)
        wall_mask = cv2.resize(wall_mask.astype(np.uint8), (img_array.shape[1], img_array.shape[0]), interpolation=cv2.INTER_NEAREST) == 1

        if color_name in color_options:
            new_color = np.array(color_options[color_name])
            alpha = 0.4
            for c in range(3):
                img_array[wall_mask, c] = (1 - alpha) * img_array[wall_mask, c] + alpha * new_color[c]

            blurred = cv2.GaussianBlur(img_array, (5, 5), 0)
            img_array[wall_mask] = blurred[wall_mask]

            output_image = Image.fromarray(img_array)
            img_bytes = io.BytesIO()
            output_image.save(img_bytes, format='PNG')
            return img_bytes.getvalue()

    except Exception as e:
        print(f"Error painting wall: {e}")
        return None
def predict_room_height(processor, model, image, room_length, room_width):
    try:
        if not processor or not model:
            raise Exception("Segformer model not loaded.")

        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            outputs = model(**inputs)
        logits = outputs.logits
        preds = torch.argmax(logits, dim=1).squeeze(0).cpu().numpy()
        original_width, original_height = image.size
        segmentation = np.array(Image.fromarray(preds.astype(np.uint8)).resize(
            (original_width, original_height), resample=Image.NEAREST))

        wall_class = 0  # Adjust if your wall class is different
        floor_class = 5 # Example floor class - adjust based on your model

        wall_pixels = np.where(segmentation == wall_class)
        floor_pixels = np.where(segmentation == floor_class)

        if len(wall_pixels[0]) == 0:
            raise Exception("No wall pixels found.")

        if len(floor_pixels[0]) == 0:
            print("Warning: No floor pixels found, using fallback.")
            min_wall_y = np.min(wall_pixels[0])
            max_wall_y = np.max(wall_pixels[0])
            pixel_wall_height = max_wall_y - min_wall_y
            estimated_room_height_m = (pixel_wall_height / image.height) * ((room_length + room_width) / 2)
            return round(max(2.3, min(estimated_room_height_m, 4.0)), 2)

        max_floor_y = np.max(floor_pixels[0])
        min_wall_y_above_floor = np.min(wall_pixels[0][wall_pixels[0] <= max_floor_y]) if np.any(wall_pixels[0] <= max_floor_y) else 0
        max_wall_y = np.max(wall_pixels[0])

        # Consider the vertical span of the wall from the top of the floor upwards
        pixel_height_from_floor = max_wall_y - max_floor_y # Or max_wall_y - min_wall_y_above_floor

        estimated_room_height_m = (pixel_height_from_floor / image.height) * ((room_length + room_width) / 2) # Still using a rough scale

        return round(max(2.3, min(estimated_room_height_m, 4.0)), 2)

    except Exception as e:
        print(f"Error predicting height: {e}")
        return 2.8 # fallback


if __name__ == '__main__':
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host=host, port=port, debug=debug)

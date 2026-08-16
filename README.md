# AI2 Interior Designer

A Flask-based interior design demo that combines user authentication, a room-layout designer, wall recoloring using computer vision, and AI image generation. The project is a local prototype for experimenting with room planning and home styling ideas in a browser.

## Project Summary

This application is a single-service web app built in Python with Flask. It serves HTML pages, handles user accounts in SQLite, and uses a mix of browser-side JavaScript plus backend ML features:

- User login/register workflow
- Room selection by type
- Canvas-based room designer with a draggable sofa placement UI
- Wall painting through segmentation + color blending
- Text-to-image generation via Stable Diffusion
- Furniture suggestions based on room area and size heuristics

The app is meant as a prototype/demo, not an enterprise-grade interior design platform.

---

## Architecture Overview

The application is a classic Flask MVC-style app, but with a lightweight “server + templates + JS + ML utilities” structure:

1. Python server (`app.py`) creates the Flask app and registers all routes.
2. Templates in `templates/` render the HTML pages for login, registration, room selection, designer UI, and the AI image generator.
3. Frontend logic in `static/script.js` handles the interactive room editor and furniture manipulation.
4. Image processing and AI inference are handled in Python using Pillow, NumPy, OpenCV, Hugging Face Transformers, and Diffusers.
5. User credentials are stored in SQLite using Flask-SQLAlchemy.
6. The app uses the local filesystem for static images and model weights.

The architecture is intentionally simple: all logic lives in one Flask entry file for rapid prototyping.

---

## Technology Stack

### Backend
- Python 3.12
- Flask
- Flask-SQLAlchemy
- SQLite
- Werkzeug security utilities

### Frontend
- HTML templates via Jinja2
- CSS for styling and layout
- JavaScript for canvas interactions and UI behavior

### Computer Vision / ML
- Pillow (PIL)
- NumPy
- OpenCV (`cv2`)
- Torch
- Transformers
- Diffusers
- Segformer model (`nvidia/segformer`-style local model in `segformer_model/`)

### Data and storage
- `instance/users.db` for local user data
- Local static assets in `static/`
- Local model directory `segformer_model/`

---

## Core Runtime Flow

### 1. Startup
When `python app.py` runs:

- Flask app is created.
- `app.secret_key` is set from `SECRET_KEY` or a default dev key.
- SQLite database is initialized in `instance/users.db`.
- The `User` model is created and `db.create_all()` is run.
- The app loads optional AI components:
  - `SegformerImageProcessor` and `SegformerForSemanticSegmentation` if available locally
  - `StableDiffusionPipeline` is lazy-loaded later, not at startup, to avoid blocking the app

This is important: the app does not completely fail if the Stable Diffusion model is not ready yet. It waits until the image generation route is actually called.

### 2. Authentication flow
Routes:
- `/` redirects to `/login`
- `/login` authenticates user via email/password
- `/register` creates a new account with hashed password
- `session['username']` is stored for authenticated browsing

Password safety is implemented with:
- `generate_password_hash(...)`
- `check_password_hash(...)`

This is standard Flask security practice.

### 3. Room selection flow
Routes:
- `/selectroom`
- `/designer`

The user selects a room type from the UI, which then redirects to `/designer?room_type=...`.
The page loads with the selected room context and renders the main interactive design workspace.

### 4. Internal designer UI
The designer page uses a canvas and JavaScript to:
- accept room width and length input
- estimate room height
- scale furniture items to match room dimensions
- drag and resize a sofa representation on the canvas
- update room/furniture info in real time
- generate furniture suggestions based on remaining area

This part is highly frontend-heavy and uses browser-side math rather than any backend geometry engine.

### 5. Wall painting flow
Route:
- `/paint_wall`

This is the most important computer vision flow:

1. The user uploads an image.
2. The backend opens it as a Pillow image.
3. It runs the Segformer model to predict pixel-wise segmentation classes.
4. It assumes wall pixels correspond to a known class (in this code, class `0`).
5. It creates a mask for those wall pixels.
6. It applies a chosen color to the wall mask using a blend factor.
7. It smooths the area slightly with Gaussian blur.
8. It returns a PNG image to the browser.

The logic is implemented in `paint_wall_on_image(...)` and is conceptually a segmentation-based recoloring pipeline.

### 6. Height prediction flow
Route:
- `/predict_height`

This endpoint accepts an uploaded room image and calculates a rough estimated height using image dimensions:

```python
width, height = img.size
estimated_height = 2.7 + (height / 1000.0)
```

This is a heuristic, not a true ML-based room height predictor. It is a simplified placeholder for future real model integration.

### 7. Text-to-image generation flow
Route:
- `/generate_stable_diffusion_image`

This endpoint:

1. Loads the Stable Diffusion pipeline lazily.
2. Accepts a prompt string from the browser.
3. Calls the model with `guidance_scale=7.5` and `num_inference_steps=25`.
4. Converts the first generated image into base64.
5. Returns it to the frontend for display.

The frontend page at `templates/text_to_image.html` displays the resulting image inline.

---

## Detailed File-by-File Explanation

### `app.py`
This is the center of the project. It defines:
- Flask app creation
- route configuration
- auth logic
- DB model
- AI model load logic
- image generation endpoints
- wall painting pipeline
- local design heuristics

This is the main file and the most important one in the project.

### `model.py`
This file is a standalone ML experiment script.
It loads the same Segformer model and applies a recolor effect to a sample room image. It is not part of the web app flow, but it demonstrates the background research and prototype logic used to build the feature in `app.py`.

### `templates/`
These are Jinja HTML files rendered by Flask.

- `login.html` – login form with branded background
- `register.html` – registration form
- `selectroom.html` – room type picker
- `index.html` – main designer canvas UI
- `text_to_image.html` – AI prompt and image-generation page

### `static/`
This folder holds all non-server assets used by the UI.

- `style.css` – site styling
- `script.js` – core room editor logic
- `image/` – background images and UI art
- `3d/` – extra demo assets or helper scripts

### `instance/`
This is Flask’s instance folder. In this project it is used for local DB storage:

- `instance/users.db`

### `segformer_model/`
This folder should contain the locally downloaded Segformer model weights and config files. The app expects it to exist for the wall-painting segmentation feature to work.

---

## How the Frontend JS Works

The front-end logic in `static/script.js` is responsible for the room simulator:

- `applyRoomDimensions()` sets room width/length and computes scaling
- `paintWall()` uploads the current image and calls the backend recoloring endpoint
- `draw()` renders the room background and the sofa image onto the canvas
- drag events allow moving and resizing the sofa
- `generateFurnitureSuggestions()` calculates space left in the room and suggests furniture items
- `update2DLayout()` displays a simple plan view for the room composition

This gives a highly interactive “dummy CAD” feel without real geometry libraries such as Three.js or a full backend layout engine.

---

## How the Project Is Organized

```text
AI2/
├── app.py                  # Core Flask app and routes
├── model.py                # Segformer demo script
├── README.md               # Project documentation
├── requirements.txt        # Python dependencies
├── .env.example            # Example environment config
├── instance/
│   └── users.db            # Local SQLite DB
├── segformer_model/        # Local segmentation weights (expected)
├── static/
│   ├── script.js           # Frontend interaction logic
│   ├── style.css           # Shared styles
│   ├── image/              # Background images and assets
│   └── 3d/                 # Extra helper/demo assets
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── selectroom.html
│   ├── index.html
│   └── text_to_image.html
└── .venv/                  # Local virtual environment
```

---

## Setup Instructions

### 1. Create a virtual environment

```bash
python -m venv .venv
```

### 2. Activate it

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` if needed and update values:

```env
SECRET_KEY=change-me
FLASK_DEBUG=0
```

### 5. Run the app

```bash
python app.py
```

Then open:

```text
http://127.0.0.1:5000/login
```

---

## Important Notes and Limitations

### 1. This is a local prototype
The app is designed for local experimentation, not production deployment.

### 2. Stable Diffusion downloads at runtime
The big model is not loaded at import time anymore; it loads lazily when the generation endpoint is used. This was done to keep the app responsive.

### 3. Segformer model must exist locally
If `segformer_model/` is missing or invalid, the wall-color feature will fail gracefully and show a message instead of crashing the app.

### 4. Height prediction is a placeholder
The room height function is currently a rough estimate based on image dimensions, not a trained regressor.

### 5. Some logic is heuristic and not production-grade
Examples:
- furniture placement suggestions are rule-based
- room geometry is simplified
- authentication is basic and local only
- no user session persistence beyond Flask session cookies

---

## Real-World Functionality Summary

This project is essentially a browser-based interior design sandbox that combines:

- Flask web app
- SQLite user login
- canvas-based room composition editor
- segmentation-based wall recoloring
- text-to-image generation from a diffusion model
- simple heuristics for furniture planning

In other words: it is a “creative design prototype” built to show how AI and web interfaces can work together in a compact demo project.

---

## Verified Runtime Status

I verified the app is running locally by hitting the live endpoint:

- GET `/login` responded with HTTP `200 OK`

This confirms the Flask app is serving pages successfully from the local project environment.

---

## License

This project is provided as a local educational/demo application. There is no formal production license declared in the repository.

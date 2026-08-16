import torch
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
import cv2

# Paths to model and image
model_dir = "./segformer_model"
image_path = "./room1.jpg"

# Load model and processor
processor = SegformerImageProcessor.from_pretrained(model_dir, local_files_only=True)
model = SegformerForSemanticSegmentation.from_pretrained(model_dir, local_files_only=True)

# Load and preprocess the image
image = Image.open(image_path).convert("RGB")
inputs = processor(images=image, return_tensors="pt")

# Perform inference
with torch.no_grad():
    outputs = model(**inputs)

# Extract predictions
logits = outputs.logits
predicted_segmentation = torch.argmax(logits, dim=1).squeeze(0).cpu().numpy()

# Resize segmentation mask to match original image size
original_width, original_height = image.size
resized_segmentation = np.array(Image.fromarray(predicted_segmentation.astype(np.uint8)).resize(
    (original_width, original_height), resample=Image.NEAREST))

# Identify the wall class (assumed class 0 for 'wall')
wall_class_id = 0
wall_mask = resized_segmentation == wall_class_id

# Convert the image to a NumPy array
image_array = np.array(image)

# Dark wall color options
color_options = {
    "Charcoal": (54, 69, 79),
    "Navy Blue": (0, 0, 128),
    "Forest Green": (34, 139, 34),
    "Maroon": (128, 0, 0),
    "Deep Purple": (48, 25, 52),
    "Dark Slate Gray": (47, 79, 79),
    "Indigo": (75, 0, 130),
    "Dark Olive Green": (85, 107, 47),
    "Chocolate": (123, 63, 0),
    "Saddle Brown": (139, 69, 19),
    "Crimson": (220, 20, 60),
    "Teal": (0, 128, 128),
    "Midnight Blue": (25, 25, 112),
    "Dark Cyan": (0, 139, 139),
    "Dark Magenta": (139, 0, 139),
}

# Show available color options
print("Available Dark Wall Colors:")
for i, color_name in enumerate(color_options):
    print(f"{i+1}. {color_name}")

# Get user's color choice
while True:
    try:
        choice = int(input("Enter the number of the color you want to use (or 0 to exit): "))
        if choice == 0:
            exit()
        if 1 <= choice <= len(color_options):
            selected_color = list(color_options.values())[choice - 1]
            break
        else:
            print("Invalid choice. Please enter a valid number.")
    except ValueError:
        print("Invalid input. Please enter a number.")

# Use the selected dark color directly (no brightening)
new_color = np.array(selected_color)

# Blending factor
alpha = 0.4

# Ensure wall_mask shape matches image
wall_mask = cv2.resize(wall_mask.astype(np.uint8), (image_array.shape[1], image_array.shape[0]), interpolation=cv2.INTER_NEAREST) == 1

# Blend selected color with wall pixels
for c in range(3):
    image_array[wall_mask, c] = (1 - alpha) * image_array[wall_mask, c] + alpha * new_color[c]

# Apply a subtle blur to simulate paint finish
kernel_size = (5, 5)
blurred_wall = cv2.GaussianBlur(image_array, kernel_size, 0)
image_array[wall_mask] = blurred_wall[wall_mask]

# Convert back to PIL image
output_image = Image.fromarray(image_array)

# Display result
plt.figure(figsize=(10, 10))
plt.imshow(output_image)
plt.title(f"Wall Color Changed to {list(color_options.keys())[choice-1]} (Dark Tone)")
plt.axis("off")
plt.show()

# Save output
output_image.save(f"output_with_{list(color_options.keys())[choice-1].lower().replace(' ', '_')}_wall.jpg")
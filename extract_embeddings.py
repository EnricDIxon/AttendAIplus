import os
import numpy as np
from PIL import Image
from mtcnn.mtcnn import MTCNN
from keras_facenet import FaceNet
import pickle

# Paths
BASE_DIR = "static/uploads/student"
ENCODINGS_FILE = "student_embeddings.pkl"

# Initialize models
detector = MTCNN()
embedder = FaceNet()   # ✅ Facenet loaded correctly


def extract_face(filename, size=(160, 160)):
    img = Image.open(filename).convert("RGB")
    pixels = np.asarray(img)

    results = detector.detect_faces(pixels)
    if len(results) == 0:
        return None

    x1, y1, width, height = results[0]['box']
    x1, y1 = abs(x1), abs(y1)
    x2, y2 = x1 + width, y1 + height

    face = pixels[y1:y2, x1:x2]
    face = Image.fromarray(face).resize(size)

    return np.asarray(face)


def get_embedding(face_pixels):
    face_pixels = face_pixels.astype("float32")

    # Normalize
    mean, std = face_pixels.mean(), face_pixels.std()
    face_pixels = (face_pixels - mean) / (std + 1e-6)

    # Get embedding using FaceNet
    embedding = embedder.embeddings([face_pixels])[0]
    return embedding


all_embeddings = []
all_ids = []

# Loop through students
for student_id in os.listdir(BASE_DIR):
    photo_folder = os.path.join(BASE_DIR, student_id, "photos")

    if not os.path.isdir(photo_folder):
        continue

    for file in os.listdir(photo_folder):
        img_path = os.path.join(photo_folder, file)

        try:
            face = extract_face(img_path)
            if face is None:
                continue

            embedding = get_embedding(face)
            all_embeddings.append(embedding)
            all_ids.append(student_id)

        except Exception as e:
            print(f"Skipping {img_path}: {e}")

# Save embeddings
data = {
    "embeddings": np.array(all_embeddings),
    "ids": np.array(all_ids)
}

with open(ENCODINGS_FILE, "wb") as f:
    pickle.dump(data, f)

print(f"✅ Embeddings generated for {len(all_ids)} images and saved to {ENCODINGS_FILE}")

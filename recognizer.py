import numpy as np
import pickle
from PIL import Image
from mtcnn.mtcnn import MTCNN
from keras_facenet import FaceNet

# Load FaceNet model
embedder = FaceNet()

# Load MTCNN detector
detector = MTCNN()

# Load saved embeddings
ENCODINGS_FILE = "student_embeddings.pkl"
with open(ENCODINGS_FILE, "rb") as f:
    data = pickle.load(f)

known_emb = np.array(data["embeddings"])
known_ids = np.array(data["ids"])

# Extract face from an image path
def extract_face_from_image(image_path):
    img = Image.open(image_path).convert("RGB")
    pixels = np.asarray(img)
    results = detector.detect_faces(pixels)

    if len(results) == 0:
        return None

    x1, y1, w, h = results[0]['box']
    x1, y1 = abs(x1), abs(y1)
    face = pixels[y1:y1+h, x1:x1+w]
    face_img = Image.fromarray(face).resize((160, 160))
    return np.asarray(face_img)

# Get embedding using keras-facenet
def get_embedding(face_pixels):
    face_pixels = face_pixels.astype("float32")
    mean, std = face_pixels.mean(), face_pixels.std()
    face_pixels = (face_pixels - mean) / std
    face_pixels = np.expand_dims(face_pixels, axis=0)
    embedding = embedder.embeddings(face_pixels)[0]
    return embedding

# Recognize face by comparing embeddings
def recognize(image_path):
    face = extract_face_from_image(image_path)
    if face is None:
        return None

    emb = get_embedding(face)
    distances = np.linalg.norm(known_emb - emb, axis=1)
    match_index = np.argmin(distances)

    # Threshold for matching
    if distances[match_index] < 0.95:
        return known_ids[match_index]

    return None

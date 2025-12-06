import os
import numpy as np
from PIL import Image
from mtcnn.mtcnn import MTCNN
from keras.models import load_model
import pickle

FACENET_MODEL = "facenet/facenet_keras.h5"
BASE_DIR = "static/uploads/student"
ENCODINGS_FILE = "student_embeddings.pkl"

detector = MTCNN()
model = load_model(FACENET_MODEL)


def extract_face(filename, size=(160, 160)):
    img = Image.open(filename)
    img = img.convert("RGB")
    pixels = np.asarray(img)
    results = detector.detect_faces(pixels)
    
    if len(results) == 0:
        return None
    
    x1, y1, width, height = results[0]['box']
    x1, y1 = abs(x1), abs(y1)
    x2, y2 = x1 + width, y1 + height
    
    face = pixels[y1:y2, x1:x2]
    face = Image.fromarray(face)
    face = face.resize(size)
    return np.asarray(face)


def get_embedding(face_pixels):
    face_pixels = face_pixels.astype("float32")
    mean, std = face_pixels.mean(), face_pixels.std()
    face_pixels = (face_pixels - mean) / std
    sample = np.expand_dims(face_pixels, axis=0)
    embedding = model.predict(sample)[0]
    return embedding


all_embeddings = []
all_ids = []

for student_id in os.listdir(BASE_DIR):
    photo_folder = os.path.join(BASE_DIR, student_id, "photos")
    
    if not os.path.isdir(photo_folder):
        continue
    
    for file in os.listdir(photo_folder):
        img_path = os.path.join(photo_folder, file)
        
        face = extract_face(img_path)
        if face is None:
            continue
        
        embedding = get_embedding(face)
        all_embeddings.append(embedding)
        all_ids.append(student_id)

data = {"embeddings": all_embeddings, "ids": all_ids}

with open(ENCODINGS_FILE, "wb") as f:
    pickle.dump(data, f)

print("Embeddings generated and saved!")

from flask import Flask, render_template, request, jsonify, redirect, session
from recognizer import recognize
import csv
import os
import cv2




app = Flask(__name__)
app.secret_key = "SECRET_KEY"

camera = cv2.VideoCapture(0)
def gen_frames():
    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            # Save frame temporarily
            temp_path = "temp.jpg"
            cv2.imwrite(temp_path, frame)

            # Recognize face in frame
            student_name = recognize(temp_path)
            if student_name:
                # Put student name on frame
                cv2.putText(frame, f"{student_name}", (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

            # Encode frame as JPEG
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()

            # Yield frame in byte format
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email= request.form.get('loginEmailID')
        password = request.form.get('loginPassword')
        with open('users.csv','r',) as csvfile:
            reader = csv.reader(csvfile)
            for row in reader:
                if row[0] == email:
                    if password == row[1]:
                        return redirect('/about')
                    else: return 'Incorrect Password'
            else:
                return 'Incorrect Email'
    return render_template('login.html')

@app.route('/webcam', methods=['GET', 'POST'])
def webcam():
    return render_template('webcam.html')
    
@app.route('/sign_up', methods=['GET','POST'])
def sign_up():
    if request.method == "POST":
        email = request.form.get('email_id')
        password=request.form.get('password')
        c_pwd = request.form.get('confirm_password')
        if password != c_pwd:
            return 'Passwords do not match'
        else:
            with open('users.csv','a',newline='') as csvfile:
                writer=csv.writer(csvfile)
                writer.writerow([email,password])
            return redirect('/about')
    return render_template('sign_up.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/attendance', methods=['GET','POST'])
def attendance():
    return render_template('attendance.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # Get text fields
        student_name = request.form.get('studentName')
        guardian_name = request.form.get('guardianName')
        guardian_contact = request.form.get('guardianContact')
        guardian_email = request.form.get('guardianEmail')
        address = request.form.get('address')
        student_id= request.form.get("studentID")
        student_class=request.form.get("studentClass")
        
        with open("students.csv","a",newline='') as csvfile:
            writer=csv.writer(csvfile)
            record=[student_id,student_name,guardian_name,address,guardian_contact,guardian_email]
            writer.writerow(record)
        # Handle file upload
        base_path = f"static/uploads/student/{student_id}"
        photo_folder = os.path.join(base_path, "photos")
        id_card_folder = os.path.join(base_path, "id_card")
        
        os.makedirs(photo_folder, exist_ok=True)
        os.makedirs(id_card_folder, exist_ok=True)
        
        # Save MULTIPLE images
        student_photos = request.files.getlist("studentPhotos")
        for photo in student_photos:
            if photo.filename:
                photo.save(os.path.join(photo_folder, photo.filename))
        
        # Save SINGLE ID CARD
        id_card = request.files.get("idCard")
        if id_card and id_card.filename:
            id_card.save(os.path.join(id_card_folder, id_card.filename))
        
        return redirect('/success')

    return render_template('register_student.html')

@app.route("/success", methods=["GET"])
def success():
    return render_template('success.html')

from recognizer import identify_student

@app.route("/scan", methods=["POST"])
def scan():
    file = request.files["frame"]
    path = "temp/frame.jpg"
    file.save(path)

    student_id = identify_student(path)
    if student_id:
        mark_attendance(student_id)
        return {"status": "success", "id": student_id}
    else:
        return {"status": "no_face"}



if __name__ == '__main__':
    app.run(debug=True)

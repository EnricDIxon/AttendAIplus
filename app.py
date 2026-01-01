from flask import Flask, render_template, request, jsonify, redirect
from datetime import datetime
import csv
import os
import base64
import mysql.connector as mysql
import cv2
import numpy as np
from recognizer import recognize
import subprocess
import sys


def Mysql(qry, params=(), commit=False):
    conn = mysql.connect(
        host='localhost',
        user='root',
        password='Awesome@2008',
        database='AttendAI'
    )
    cursor = conn.cursor(dictionary=True)
    cursor.execute(qry, params)

    if commit:
        conn.commit()
        cursor.close()
        conn.close()
        return True
    else:
        result = cursor.fetchall()
        cursor.close()
        conn.close()
        return result

from datetime import time

def format_mysql_time(td):
    if not td:
        return ""
    total = int(td.total_seconds())
    return time(
        hour=total // 3600,
        minute=(total % 3600) // 60,
        second=total % 60
    ).strftime("%H:%M:%S")



def mark_attendance(student_id):
    now = datetime.now()
    date_today = now.strftime("%Y-%m-%d")   # MySQL DATE format
    time_now = now.strftime("%H:%M:%S")     # MySQL TIME format
    
    check_qry = """
        SELECT id FROM attendance
        WHERE student_id = %s AND date = %s
    """
    existing = Mysql(check_qry, (student_id, date_today))

    if existing:
        return "Already marked"
    
    insert_qry = """
        INSERT INTO attendance (student_id, date, time, status)
        VALUES (%s, %s, %s, %s)
    """
    Mysql(insert_qry, (student_id, date_today, time_now, "Present"), commit=True)

    return "Attendance marked"

app = Flask(__name__)
app.secret_key = "SECRET_KEY"



@app.route("/recognize_frame", methods=["POST"])
def recognize_frame():
    data = request.json.get("image")

    if not data:
        return jsonify({"recognized": False})

    # Decode base64 image
    encoded = data.split(",")[1]
    img_bytes = base64.b64decode(encoded)
    np_arr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    # Save temporary image
    temp_path = "temp_frame.jpg"
    cv2.imwrite(temp_path, frame)

    # Recognize student
    student_id = recognize(temp_path)

    if student_id:
        marked = mark_attendance(student_id)

        student = Mysql(
            "SELECT name FROM students WHERE student_id=%s",
            (student_id,)
        )

        return jsonify({
            "recognized": True,
            "student_id": student_id,
            "name": student[0]["name"],
            "marked": marked
        })

    return jsonify({"recognized": False})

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

        student_id = request.form.get("studentID")
        student_name = request.form.get("studentName")
        student_class = request.form.get("studentClass")
        guardian_name = request.form.get("guardianName")
        guardian_contact = request.form.get("guardianContact")
        guardian_email = request.form.get("guardianEmail")
        address = request.form.get("address")
        
        check_qry = "SELECT student_id FROM students WHERE student_id = %s"
        exists = Mysql(check_qry, (student_id,))

        if exists:
            return "Student already registered"

        
        insert_qry = """
            INSERT INTO students
            (student_id, name, class, guardian_name, address, guardian_contact, guardian_email)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """

        Mysql(insert_qry, (
            student_id,
            student_name,
            student_class,
            guardian_name,
            address,
            guardian_contact,
            guardian_email
        ), commit=True)
            
            
        # Handle file upload
        base_path = f"static/uploads/student/{student_id}"
        photo_folder = os.path.join(base_path, "photos")
        id_card_folder = os.path.join(base_path, "id_card")
        
        os.makedirs(photo_folder, exist_ok=True)
        os.makedirs(id_card_folder, exist_ok=True)
        
        student_photos = request.files.getlist("studentPhotos")
        
        for idx, photo in enumerate(student_photos, start=1):
            if photo and photo.filename:
                ext = os.path.splitext(photo.filename)[1]  # .jpg / .png
                filename = f"{idx}{ext}"
                photo.save(os.path.join(photo_folder, filename))
        
        # Save SINGLE ID CARD
        # Save SINGLE ID CARD as 1.jpg
        id_card = request.files.get("idCard")
        if id_card and id_card.filename:
            ext = os.path.splitext(id_card.filename)[1]
            id_card.save(os.path.join(id_card_folder, f"1{ext}"))
        
        subprocess.run([sys.executable, "extract_embeddings.py"], check=True)
        return redirect('/success')

    return render_template('register_student.html')

@app.route("/success", methods=["GET"])
def success():
    return render_template('success.html')

@app.route("/attendance_data")
def attendance_data():
    date = request.args.get("date")
    student_class = request.args.get("class")
    
    qry = """
        SELECT
            s.student_id,
            s.name,
            s.address,
            s.class,
            s.guardian_name,
            s.guardian_contact,
            a.time,
            a.date
        FROM attendance a
        JOIN students s ON a.student_id = s.student_id
        WHERE a.status = 'Present'
    """
    
    params = []
    
    try:
        qry += " AND a.date = %s"
        params.append(date)
    except:
        pass
    
    if student_class:
        qry += " AND s.class = %s"
        params.append(student_class)
    
    
    
    results = Mysql(qry, tuple(params))
    
    records = []
    for row in results:
        records.append({
            "photo": f"/static/uploads/student/{row['student_id']}/id_card/",
            "name": row["name"],
            "address": row["address"],
            "time": format_mysql_time(row["time"]),
            "date": row["date"].strftime("%d/%m/%Y"),
            "class": row["class"],
            "contact": row["guardian_contact"],
            "guardian": row["guardian_name"]
        })
    
    return jsonify(records)




#add notification once recognised and redirect to other page


if __name__ == '__main__':
    app.run(debug=True)

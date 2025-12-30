from flask import Flask, render_template, request, jsonify, redirect, session
import cv2
from datetime import datetime
import csv
from recognizer import recognize
import os
import base64
import mysql.connector as mysql

def Mysql(qry,params,commit=False):
    conn = mysql.connect(host='localhost',user='root',password='Awesome@2008',database='AttendAI')
    cursor = conn.cursor(dictionary=True)
    cursor.execute(qry, params)
    if commit:
        conn.commit()
        cursor.close()
        conn.close()
        return 'Committed'
    else:
        result=cursor.fetchall()
        cursor.close()
        conn.close()
        return result

def format_mysql_time(t):
    if t is None:
        return ""
    total_seconds = int(t.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"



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
            a.time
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
            "photo": f"/static/uploads/student/{row['student_id']}/id_card/1.jpg",
            "name": row["name"],
            "address": row["address"],
            "time": format_mysql_time(row["time"]),
            "class": row["class"],
            "contact": row["guardian_contact"],
            "guardian": row["guardian_name"]
        })
    
    return jsonify(records)




if __name__ == '__main__':
    app.run(debug=True)

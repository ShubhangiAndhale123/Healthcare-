from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message
import random
import requests
from twilio.rest import Client
from datetime import datetime, timedelta
from flask import jsonify
import os
from werkzeug.utils import secure_filename
from flask_apscheduler import APScheduler
from datetime import datetime
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet



app = Flask(__name__)
app.secret_key = "your-secret-key"

app.config['SERVER_NAME'] = 'localhost:5000'
app.config['PREFERRED_URL_SCHEME'] = 'http'


UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)  # creates folder if not exists


scheduler = APScheduler()
scheduler.init_app(app)
scheduler.start()


def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Shubh@123",
        database="healthcare"
    )


app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = "healthcaremedicine111@gmail.com"
app.config['MAIL_PASSWORD'] = "zbxo vday fwzc plpj"

mail = Mail(app)

import os
from dotenv import load_dotenv

load_dotenv()

TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE = "+13142371866"  

def send_sms(phone_no, message):
    try:
        client = Client(TWILIO_SID, TWILIO_AUTH)

        msg = client.messages.create(
            body=message,
            from_=TWILIO_PHONE,
            to=phone_no
        )

        print("SMS sent successfully!")
        return {"type": "success", "sid": msg.sid}

    except Exception as e:
        print("Error sending SMS:", e)
        return {"type": "error", "message": str(e)}




def send_registration_email(email, name):
    msg = Message(
        "Welcome to HealthCare+",
        sender=app.config['MAIL_USERNAME'],
        recipients=[email]
    )
    msg.body = f"Hello {name},\n\nYour registration was successful! Welcome to HealthCare+.\n\nThank you!"
    try:
        mail.send(msg)
        print(f"Registration email sent to {email}")
    except Exception as e:
        print(f"Error sending registration email: {e}")

def send_otp(email, otp):
    msg = Message("Password Reset OTP - HealthCare+",
                  sender=app.config['MAIL_USERNAME'],
                  recipients=[email])
    msg.body = f"Your OTP for password reset is: {otp}"
    try:
        mail.send(msg)
    except Exception as e:
        print(f"Error sending OTP email: {e}")

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()

        if user:
            otp = str(random.randint(100000, 999999))
            
            session['reset_email'] = email
            session['reset_otp'] = otp

            send_otp(email, otp)

            flash("OTP sent to your email. Please check.", "success")
            return redirect(url_for('verify_otp'))
        else:
            flash("Email not found!", "error")

    return render_template('forgot_password.html')


@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if request.method == 'POST':
        entered_otp = request.form.get('otp')
        email = session.get('reset_email')
        correct_otp = session.get('reset_otp')

        if not email or not correct_otp:
            flash("Session expired! Please try again.", "error")
            return redirect(url_for('forgot_password'))

        if entered_otp == correct_otp:
            flash("OTP verified! You can now reset your password.", "success")
            return redirect(url_for('reset_password', email=email))
        else:
            flash("Invalid OTP!", "error")
    
    return render_template('verify_otp.html')


@app.route('/reset_password/<email>', methods=['GET', 'POST'])
def reset_password(email):
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cur.fetchone()
    if not user:
        flash("User not found!", "error")
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not password or not confirm_password:
            flash("Please fill all fields!", "error")
            return redirect(url_for('reset_password', email=email))

        if password != confirm_password:
            flash("Passwords do not match!", "error")
            return redirect(url_for('reset_password', email=email))

        hashed_password = generate_password_hash(password)
        cur.execute("UPDATE users SET password=%s WHERE email=%s", (hashed_password, email))
        conn.commit()

        session.pop('reset_email', None)
        session.pop('reset_otp', None)

        flash("Password updated successfully!", "success")
        return redirect(url_for('login'))

    return render_template('reset_password.html', email=email)


@app.route('/')
def index():
    return render_template('index.html')

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get('email')
        password = request.form.get('password')
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        if user and check_password_hash(user['password'], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid Email or Password", "error")
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        phone_no = request.form.get('phone_no')  
        role = request.form.get('role')

        if not all([name, email, password, phone_no, role]):
            flash("Please fill all fields!", "error")
            return redirect(url_for("signup"))

        hashed_password = generate_password_hash(password)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute("""
                INSERT INTO users (name, email, password, phone_no, role)
                VALUES (%s, %s, %s, %s, %s)
            """, (name, email, hashed_password, phone_no, role))
            conn.commit()

    
            send_registration_email(email, name)

            
            sms_response = send_sms(phone_no, f"Hello {name}, your HealthCare+ account has been created successfully!")
            if sms_response.get("type") == "success":
                print("SMS sent successfully!")
            else:
                print(" SMS failed:", sms_response)

            flash("Account created successfully! Check your email and SMS.", "success")
            return redirect(url_for("login"))

        except mysql.connector.errors.IntegrityError:
            flash("Email or Phone Number already exists!", "error")
            return redirect(url_for("signup"))

    return render_template("signup.html")



@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    role = session.get("role", "").lower().strip()
    user_id = session.get("user_id")

    print("Dashboard role:", role)

    #  PATIENT
    if role == "patient":
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        cur.execute(
            "SELECT * FROM patient_profile WHERE patient_id=%s",
            (user_id,)
        )
        profile = cur.fetchone()

        cur.close()
        conn.close()

        #  If profile missing → go fill profile
        if not profile:
            return redirect(url_for("patient_profile"))

        return render_template(
            "dashboard.html",
            username=session.get("name"),
            role=role
        )

    #  DOCTOR
    elif role == "doctor":
        return render_template(
            "doctor_dashboard.html",
            username=session.get("name"),
            role=role
        )

    #  ADMIN
    elif role == "admin":
        return render_template(
            "admin_dashboard.html",
            username=session.get("name"),
            role=role
        )

    else:
        session.clear()
        return redirect(url_for("login"))



@app.route("/doctor/dashboard")
def doctor_dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "doctor":
        return redirect(url_for("dashboard"))

    return render_template(
        "doctor_dashboard.html",
        username=session.get("name"),
        role="doctor"
    )


@app.route("/admin/dashboard")
def admin_dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "admin":
        return redirect(url_for("dashboard"))

    return render_template(
        "admin_dashboard.html",
        username=session.get("name"),
        role="admin"
    )

@app.route("/admin/reports")
def admin_reports():
    return "<h2>Reports Page (placeholder)</h2>"


from datetime import date

@app.route("/overview")
def overview():
    if "user_id" not in session:
        return redirect(url_for("login"))

    patient_id = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 🔹 Patient Info
    cur.execute("""
        SELECT u.name, u.phone_no,
               p.age, p.gender, p.blood_group
        FROM users u
        LEFT JOIN patient_profile p
        ON u.id = p.patient_id
        WHERE u.id = %s
    """, (patient_id,))
    patient = cur.fetchone()

    # 🔹 Recent Appointments
    cur.execute("""
    SELECT a.appointment_date AS date, a.status
    FROM appointments a
    WHERE a.patient_id = %s
    AND a.appointment_date >= NOW() - INTERVAL 10 DAY
    ORDER BY a.appointment_date DESC
    LIMIT 5
""", (patient_id,))
    appointments = cur.fetchall()

    # 🔹 Recent Prescriptions
    cur.execute("""
    SELECT pr.created_at AS date, pr.medicines, pr.file_path
    FROM prescriptions pr
    WHERE pr.patient_id = %s
    AND pr.created_at >= NOW() - INTERVAL 10 DAY
    ORDER BY pr.created_at DESC
    LIMIT 5
""", (patient_id,))
    prescriptions = cur.fetchall()

    # 🔹 Recent Reports
    cur.execute("""
    SELECT r.uploaded_at AS date, r.file_path
    FROM patient_reports r
    WHERE r.patient_id = %s
    AND r.uploaded_at >= NOW() - INTERVAL 10 DAY
    ORDER BY r.uploaded_at DESC
    LIMIT 5
""", (patient_id,))
    reports = cur.fetchall()

    # 🔹 Current Medicines (from latest prescriptions)

    cur.execute("""
        SELECT medicine_name
        FROM medicine_tracking
        WHERE patient_id = %s
        AND DATE_ADD(start_date, INTERVAL duration DAY) >= NOW()
        ORDER BY start_date DESC
    """, (patient_id,))

    medicines = [m['medicine_name'] for m in cur.fetchall()]

    cur.close()
    conn.close()

    return render_template(
        "overview.html",
        patient=patient,
        recent_appointments=appointments,
        recent_prescriptions=prescriptions,
        recent_reports=reports,
        current_medicines=medicines
    )



@app.route("/appointments")
def appointments():
    if "user_id" not in session or session.get("role", "").lower() != "patient":
        return redirect(url_for("login"))

    selected_doctor_id = request.args.get("doctor_id", type=int)

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # doctors
    cur.execute("""
        SELECT doctor_id, name, speciality
        FROM doctor_directory
    """)
    doctors = cur.fetchall()

    # clinic data (NEW)
    clinic_data = None
    if selected_doctor_id:
        cur.execute("""
            SELECT start_time, close_time, weekly_holidays, optional_dates
            FROM clinic
            WHERE doctor_id = %s
        """, (selected_doctor_id,))
        clinic_data = cur.fetchone()

    patient_id = session["user_id"]

    cur.execute("""
        SELECT a.id AS appointment_id,
               a.appointment_date,
               a.appointment_time,
               a.reason,
               a.status,
               d.name AS doctor_name,
               d.speciality,
               p.medicines,
               p.file_path AS prescription_file
        FROM appointments a
        JOIN doctor_directory d ON a.doctor_id = d.doctor_id
        LEFT JOIN prescriptions p ON a.id = p.appointment_id
        WHERE a.patient_id = %s
        ORDER BY a.appointment_date, a.appointment_time
    """, (patient_id,))

    upcoming_appointments = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "appointments.html",
        doctors=doctors,
        upcoming_appointments=upcoming_appointments,
        selected_doctor_id=selected_doctor_id,
        clinic=clinic_data     # NEW
    )


from datetime import datetime
import re

@app.route("/medicine")
def medicine():
    #  Authentication check
    if "user_id" not in session or session.get("role", "").lower() != "patient":
        return redirect(url_for("login"))

    patient_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    #  STEP 1: Fix NULL start_date
    cur.execute("""
        UPDATE medicine_tracking
        SET start_date = NOW()
        WHERE start_date IS NULL AND id IS NOT NULL
    """)

    #  STEP 2: DELETE ONLY expired medicines
    cur.execute("""
        DELETE FROM medicine_tracking
        WHERE patient_id=%s
        AND start_date IS NOT NULL
        AND DATE_ADD(start_date, INTERVAL duration DAY) <= NOW()
    """, (patient_id,))

    #  STEP 3: Get latest prescription
    cur.execute("""
        SELECT medicines
        FROM prescriptions
        WHERE patient_id=%s
        ORDER BY created_at DESC
        LIMIT 1
    """, (patient_id,))

    prescription = cur.fetchone()

    #  STEP 4: Insert medicines (ONLY if not already present)
    if prescription and prescription.get("medicines"):

        lines = prescription["medicines"].strip().split("\n")

        for line in lines:
            parts = [x.strip() for x in line.split("|")]

            if len(parts) != 4:
                continue

            name, dosage, time_slot, duration = parts

            try:
                days = int(re.search(r"\d+", duration).group())
            except:
                days = 1

            #  CHECK DUPLICATE (IMPORTANT)
            cur.execute("""
                SELECT id FROM medicine_tracking
                WHERE patient_id=%s
                AND medicine_name=%s
                AND dosage=%s
                AND time_slot=%s
                AND DATE_ADD(start_date, INTERVAL duration DAY) > NOW()
            """, (patient_id, name, dosage, time_slot))

            exists = cur.fetchone()

            if not exists:
                cur.execute("""
                    INSERT INTO medicine_tracking
                    (patient_id, medicine_name, dosage, time_slot, duration, status, start_date)
                    VALUES (%s, %s, %s, %s, %s, %s, NOW())
                """, (patient_id, name, dosage, time_slot, days, "PENDING"))

    conn.commit()

    #  STEP 5: Fetch active medicines
    cur.execute("""
      SELECT 
            medicine_name AS name,
            dosage,
            time_slot AS time,
            duration,
            status
      FROM medicine_tracking
      WHERE patient_id=%s
      AND status != 'COMPLETED'
      ORDER BY start_date DESC
    """, (patient_id,))

    medicines = cur.fetchall()

    # STEP 6: Format
    for m in medicines:
        m["time"] = m["time"].replace(",", ", ")
        m["duration"] = f"{m['duration']} Days"

    cur.close()
    conn.close()

    return render_template("medicine.html", medicines=medicines)

    
@app.route("/records")
def patient_records():
    #  Ensure patient is logged in
    if "user_id" not in session or session.get("role", "").lower() != "patient":
        return redirect(url_for("login"))

    patient_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # Fetch all reports uploaded by doctors for this patient
    cur.execute("""
        SELECT pr.id, pr.report_title, pr.report_date, pr.file_path,
               d.name AS doctor_name,
               'Uploaded' AS status
        FROM patient_reports pr
        JOIN doctor_directory d ON pr.doctor_id = d.doctor_id
        WHERE pr.patient_id = %s
        ORDER BY pr.report_date DESC
    """, (patient_id,))

    reports = cur.fetchall()

    cur.close()
    conn.close()

    return render_template("records.html", reports=reports)


@app.route("/analytics")
def health_analytics():
    if "user_id" not in session:
        return redirect(url_for("login"))

    patient_id = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 1️ Active medicines
    cur.execute("""
        SELECT COUNT(*) AS active_count
        FROM medicine_tracking
        WHERE patient_id=%s AND status='PENDING'
    """, (patient_id,))
    active_meds = cur.fetchone()["active_count"]

    # 2️ Appointments done
    cur.execute("""
        SELECT COUNT(*) AS done_count
        FROM appointments
        WHERE patient_id=%s AND status='Completed'
    """, (patient_id,))
    appointments_done = cur.fetchone()["done_count"]

    # 3️ Checkups this month
    cur.execute("""
        SELECT COUNT(*) AS month_count
        FROM appointments
        WHERE patient_id=%s
          AND status='Completed'
          AND MONTH(appointment_date) = MONTH(CURDATE())
          AND YEAR(appointment_date) = YEAR(CURDATE())
    """, (patient_id,))
    checkups_this_month = cur.fetchone()["month_count"]

    # 4️ Weekly medicine intake
    cur.execute("""
        SELECT DAYOFWEEK(created_at) AS day_index, COUNT(*) AS taken_count
        FROM medicine_tracking
        WHERE patient_id=%s
          AND status='TAKEN'
          AND created_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        GROUP BY DAYOFWEEK(created_at)
    """, (patient_id,))
    weekly_rows = cur.fetchall()

    # 5️ Appointments per month
    cur.execute("""
        SELECT MONTH(appointment_date) AS month, COUNT(*) AS total
        FROM appointments
        WHERE patient_id=%s
          AND status='Completed'
          AND YEAR(appointment_date) = YEAR(CURDATE())
        GROUP BY MONTH(appointment_date)
        ORDER BY MONTH(appointment_date)
    """, (patient_id,))
    monthly_rows = cur.fetchall()

    #  NOW close
    cur.close()
    conn.close()

    # Process weekly data
    days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    taken_counts = [0] * 7
    for row in weekly_rows:
        taken_counts[row['day_index'] - 1] = row['taken_count']

    # Process monthly data
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
              'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    monthly_counts = [0] * 12
    for row in monthly_rows:
        monthly_counts[row['month'] - 1] = row['total']

    return render_template(
        "analytics.html",
        active_meds=active_meds,
        appointments_done=appointments_done,
        checkups_this_month=checkups_this_month,
        weekly_labels=days,
        weekly_data=taken_counts,
        monthly_labels=months,
        monthly_data=monthly_counts
    )



from flask import render_template, session

from flask import render_template, session
import mysql.connector
from datetime import datetime

@app.route("/doctor/directory", methods=["GET", "POST"])
def doctor_directory():
    if session.get("role", "").lower() != "doctor":
        return redirect(url_for("dashboard"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    doctor_id = session["user_id"]
    doctor_name = session["name"]

    # Fetch mobile number from users table
    cur.execute("SELECT `Phone_no` FROM users WHERE id=%s", (doctor_id,))
    user_data = cur.fetchone()
    session_mobile = user_data["Phone_no"] if user_data else ""

    # Fetch existing doctor directory data
    cur.execute("""
        SELECT speciality, hospital, mobile_no,
               location, gender, experience, fees, photo
        FROM doctor_directory
        WHERE doctor_id=%s
    """, (doctor_id,))
    
    rows = cur.fetchall()
    doctor = rows[0] if rows else None

    if request.method == "POST":
        speciality = request.form["speciality"]
        hospital = request.form["hospital"]
        mobile_no = request.form["mobile_no"]
        location = request.form["location"]
        gender = request.form["gender"]
        experience = request.form["experience"]
        fees = request.form["fees"]

        # Photo Upload
        photo = request.files.get("photo")
        photo_name = doctor["photo"] if doctor else None

        if photo and photo.filename != "":
            from werkzeug.utils import secure_filename
            import os

            photo_name = secure_filename(photo.filename)
            upload_path = os.path.join("static/uploads", photo_name)
            photo.save(upload_path)

        if doctor:
            # Update existing record
            cur.execute("""
                UPDATE doctor_directory
                SET speciality=%s,
                    hospital=%s,
                    mobile_no=%s,
                    location=%s,
                    gender=%s,
                    experience=%s,
                    fees=%s,
                    photo=%s
                WHERE doctor_id=%s
            """, (
                speciality,
                hospital,
                mobile_no,
                location,
                gender,
                experience,
                fees,
                photo_name,
                doctor_id
            ))

        else:
            # Insert new record
            cur.execute("""
                INSERT INTO doctor_directory
                (doctor_id, name, speciality, hospital, mobile_no,
                 location, gender, experience, fees, photo)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                doctor_id,
                doctor_name,
                speciality,
                hospital,
                mobile_no,
                location,
                gender,
                experience,
                fees,
                photo_name
            ))

        conn.commit()
        cur.close()
        conn.close()

        return redirect(url_for("doctor_directory"))

    cur.close()
    conn.close()

    return render_template(
        "doctor_directory.html",
        doctor=doctor,
        doctor_name=doctor_name,
        session_mobile=session_mobile
    )

@app.route("/directory")
def directory():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 🔹 IMPORTANT: include doctor_id
    cur.execute("""
           SELECT doctor_id, name, speciality, hospital, mobile_no,
           location, gender, experience, fees, rating, photo
           FROM doctor_directory
    """)
    doctors = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "directory.html",
        doctors=doctors
    )


@app.route("/doctor_patient_reports", methods=["GET", "POST"])
def doctor_patient_reports():
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        return redirect(url_for("login"))

    doctor_id = session["user_id"]

    # 👇 Get patient_id from URL
    selected_patient_id = request.args.get("patient_id")

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 🔹 Fetch patients who have appointments with this doctor
    cur.execute("""
        SELECT DISTINCT u.id AS patient_id, u.name AS patient_name
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        WHERE a.doctor_id = %s
    """, (doctor_id,))
    patients = cur.fetchall()

    # 🔹 Handle POST: uploading new report
    if request.method == "POST":
        patient_id = request.form["patient_id"]
        report_name = request.form["report_name"]
        report_date = request.form["report_date"]
        file = request.files["report_file"]

        if file and file.filename:
            filename = file.filename
            path = f"uploads/{filename}"
            file.save(f"static/{path}")

            cur.execute("""
                INSERT INTO patient_reports
                (doctor_id, patient_id, report_title, report_date, file_path)
                VALUES (%s, %s, %s, %s, %s)
            """, (doctor_id, patient_id, report_name, report_date, path))
            conn.commit()

            # 🔔 FETCH PATIENT DETAILS
            cur.execute("""
                SELECT name, email, Phone_no 
                FROM users 
                WHERE id=%s
            """, (patient_id,))
            patient = cur.fetchone()

            # 🔔 FETCH DOCTOR NAME
            cur.execute("""
                SELECT name 
                FROM users 
                WHERE id=%s
            """, (doctor_id,))
            doctor = cur.fetchone()

            if patient and doctor:
                send_patient_report_email(
                    patient["email"],
                    patient["name"],
                    doctor["name"],
                    report_name,
                    report_date
                )

                send_patient_report_sms(
                    patient["Phone_no"],
                    patient["name"],
                    doctor["name"],
                    report_name,
                    report_date
                )

            flash("Report uploaded & notification sent!", "success")

    # 🔹 Fetch reports uploaded by this doctor
    cur.execute("""
        SELECT pr.id, pr.report_title, pr.report_date, pr.file_path,
               u.name AS patient_name
        FROM patient_reports pr
        JOIN users u ON pr.patient_id = u.id
        WHERE pr.doctor_id = %s
        ORDER BY pr.report_date DESC
    """, (doctor_id,))
    reports = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "doctor_patient_reports.html",
        username=session.get("name"),
        patients=patients,
        reports=reports,
        selected_patient_id=selected_patient_id   # 👈 important
    )

@app.route("/patient/profile", methods=["GET", "POST"])
def patient_profile():
    if "user_id" not in session or session.get("role", "").lower() != "patient":
        return redirect(url_for("dashboard"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)
    patient_id = session["user_id"]

    # Fetch existing profile
    cur.execute(
        "SELECT * FROM patient_profile WHERE patient_id=%s",
        (patient_id,)
    )
    profile = cur.fetchone()

    if request.method == "POST":
        age = request.form["age"]
        gender = request.form["gender"]
        blood_group = request.form["blood_group"]

        if profile:
            cur.execute("""
                UPDATE patient_profile
                SET age=%s, gender=%s, blood_group=%s
                WHERE patient_id=%s
            """, (age, gender, blood_group, patient_id))
        else:
            cur.execute("""
                INSERT INTO patient_profile
                (patient_id, age, gender, blood_group)
                VALUES (%s, %s, %s, %s)
            """, (patient_id, age, gender, blood_group))

        conn.commit()
        cur.close()
        conn.close()

        return redirect(url_for("overview"))

    cur.close()
    conn.close()

    return render_template("patient_profile.html", profile=profile)


@app.route("/doctor/prescription/<int:appointment_id>", methods=["GET", "POST"])
def doctor_prescription(appointment_id):
    # ✅ Doctor login check
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        flash("Please login as doctor", "error")
        return redirect(url_for("login"))

    doctor_id = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 🔹 Fetch appointment + patient details
    cur.execute("""
        SELECT a.id AS appointment_id,
               a.patient_id,
               u.name AS patient_name,
               u.phone_no
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        WHERE a.id=%s AND a.doctor_id=%s
    """, (appointment_id, doctor_id))

    appointment = cur.fetchone()

    if not appointment:
        flash("Unauthorized access", "error")
        cur.close()
        conn.close()
        return redirect(url_for("doctor_appointments"))

    # ✅ Handle form submission
    if request.method == "POST":
        medicines = request.form.get("medicines")

        if not medicines:
            flash("Please enter medicines", "error")
            return redirect(request.url)

        # 🔥 Auto Generate Prescription PDF
        file_path = generate_prescription_pdf(
            patient_name=appointment["patient_name"],
            phone=appointment["phone_no"],
            doctor_name=session.get("name"),
            medicines=medicines,
            appointment_id=appointment_id
        )

        # 🔹 Insert into prescriptions table
        cur.execute("""
            INSERT INTO prescriptions
            (doctor_id, patient_id, appointment_id, medicines, file_path, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (
            doctor_id,
            appointment["patient_id"],
            appointment_id,
            medicines,
            file_path
        ))

        # 🔹 Update appointment (mark completed + attach prescription)
        cur.execute("""
            UPDATE appointments
            SET prescription_file=%s, status='Completed'
            WHERE id=%s
        """, (file_path, appointment_id))

        # 🔹 Add notification for patient
        message = f"Your prescription has been generated by Dr. {session.get('name')}."
        cur.execute("""
            INSERT INTO notifications (user_id, message, created_at)
            VALUES (%s, %s, NOW())
        """, (appointment["patient_id"], message))

        conn.commit()

        cur.close()
        conn.close()

        flash("Prescription generated successfully!", "success")
        return redirect(url_for("doctor_appointments"))

    # 🔹 Render page
    cur.close()
    conn.close()

    return render_template(
        "doctor_prescription.html",
        appointment=appointment,
        appointment_id=appointment_id
    )

@app.route("/doctor/appointments")
def doctor_appointments():
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        return redirect(url_for("login"))

    doctor_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT 
            a.id,
            a.appointment_date,
            a.appointment_time,
            a.reason,
            a.status,
            a.prescription_file,
            u.name AS patient_name,
            u.phone_no
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        WHERE a.doctor_id = %s
          AND a.appointment_date >= CURDATE() - INTERVAL 8 DAY
        ORDER BY a.appointment_date, a.appointment_time
    """, (doctor_id,))

    appointments = cur.fetchall()
    cur.close()
    conn.close()

    return render_template("doctor_appointments.html", appointments=appointments)


@app.route("/doctor/appointment/update/<int:appt_id>", methods=["POST"])
def update_appointment_status(appt_id):
    # ✅ Session check
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        return redirect(url_for("login"))

    new_status = request.form.get("status")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE appointments SET status=%s WHERE id=%s", (new_status, appt_id))
    conn.commit()
    cur.close()
    conn.close()

    return redirect(url_for("doctor_appointments"))


from datetime import datetime


@app.route("/book_appointment", methods=["POST"])
def book_appointment():

    print("FORM DATA:", request.form)

    #  Session & role check
    if "user_id" not in session:
        flash("Please login to book an appointment.", "error")
        return redirect(url_for("login"))

    if session.get("role", "").lower() != "patient":
        flash("Only patients can book appointments.", "error")
        return redirect(url_for("dashboard"))

    patient_id = session["user_id"]

    # Form data
    doctor_id = request.form.get("doctor_id")
    date = request.form.get("date")
    appointment_time = request.form.get("appointment_time")
    reason = request.form.get("reason")

    #  Validation
    if not all([doctor_id, date, appointment_time, reason]):
        flash("Please fill all fields!", "error")
        return redirect(url_for("appointments"))

    #  Convert time to 24-hour format
    from datetime import datetime
    appointment_time = datetime.strptime(
        appointment_time,
        "%I:%M %p"
    ).strftime("%H:%M:%S")

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    #  Prevent double booking
    cur.execute("""
        SELECT id FROM appointments
        WHERE doctor_id=%s
          AND appointment_date=%s
          AND appointment_time=%s
    """, (doctor_id, date, appointment_time))

    if cur.fetchone():
        cur.close()
        conn.close()
        flash("❌ This time slot is already booked. Choose another time.", "error")
        return redirect(url_for("appointments"))

    #  Insert appointment
    cur.execute("""
        INSERT INTO appointments
        (patient_id, doctor_id, appointment_date, appointment_time, reason, status)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        patient_id,
        doctor_id,
        date,
        appointment_time,
        reason,
        "Upcoming"
    ))

    # 🔹 Fetch patient details
    cur.execute("""
        SELECT name, email, phone_no
        FROM users
        WHERE id=%s
    """, (patient_id,))
    patient = cur.fetchone()

    # 🔹 Fetch doctor details
    cur.execute("""
        SELECT u.name, u.email, d.mobile_no
        FROM users u
        JOIN doctor_directory d ON u.id = d.doctor_id
        WHERE d.doctor_id=%s
    """, (doctor_id,))
    doctor = cur.fetchone()

    conn.commit()
    cur.close()
    conn.close()

    #  Email Notifications
    try:
        send_patient_appointment_email(
            patient["email"],
            patient["name"],
            doctor["name"],
            date,
            appointment_time
        )

        send_doctor_appointment_email(
            doctor["email"],
            doctor["name"],
            patient["name"],
            date,
            appointment_time,
            reason
        )
    except Exception as e:
        print("❌ Email notification error:", e)

    #  SMS Notifications
    try:
        send_patient_appointment_sms(
            patient["phone_no"],
            patient["name"],
            doctor["name"],
            date,
            appointment_time
        )

        send_doctor_appointment_sms(
            doctor["mobile_no"],
            doctor["name"],
            patient["name"],
            date,
            appointment_time,
            reason
        )
    except Exception as e:
        print("❌ SMS notification error:", e)

    #  WhatsApp Notification
    try:
        send_whatsapp_message(
            patient["phone_no"],
            f"✅ Appointment Confirmed\nPatient: {patient['name']}\nDoctor: Dr. {doctor['name']}\nDate: {date}\nTime: {appointment_time}\n- HealthCare+"
        )

        send_whatsapp_message(
            doctor["mobile_no"],
            f"📅 New Appointment Booked\nPatient: {patient['name']}\nDate: {date}\nTime: {appointment_time}\nReason: {reason}\n- HealthCare+"
        )
    except Exception as e:
        print("❌ WhatsApp notification error:", e)

    flash("✅ Appointment booked successfully! Email & SMS sent.", "success")
    return redirect(url_for("appointments"))

@app.route("/get_available_slots")
def get_available_slots():
    doctor_id = request.args.get("doctor_id")
    date = request.args.get("date")

    if not doctor_id or not date:
        return jsonify([])

    conn = get_db()
    cur = conn.cursor()

    # Get already booked times
    cur.execute("""
        SELECT appointment_time 
        FROM appointments 
        WHERE doctor_id=%s AND appointment_date=%s
    """, (doctor_id, date))

    booked = {row[0] for row in cur.fetchall()}

    cur.close()
    conn.close()

    # Doctor working hours
    start_time = datetime.strptime("09:00", "%H:%M")
    end_time = datetime.strptime("17:00", "%H:%M")

    slots = []
    current = start_time

    while current < end_time:
        slot = current.strftime("%H:%M")
        if slot not in booked:
            slots.append(slot)
        current += timedelta(minutes=30)

    return jsonify(slots)

@app.route("/doctor/my-patients")
def doctor_my_patients():

    # 🔐 Doctor login check
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        flash("Please login as a doctor", "error")
        return redirect(url_for("login"))

    doctor_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 🔹 Fetch patient + appointment + profile details for last 8 days
    cur.execute("""
        SELECT
            a.id AS appointment_id,
            a.appointment_date,
            a.appointment_time,
            a.reason,
            a.status,

            u.id AS patient_id,
            u.name AS patient_name,
            u.email,
            u.phone_no,

            p.age,
            p.gender,
            p.blood_group
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        LEFT JOIN patient_profile p ON u.id = p.patient_id
        WHERE a.doctor_id = %s
          AND a.appointment_date > CURDATE() - INTERVAL 8 DAY
        ORDER BY a.appointment_date, a.appointment_time
    """, (doctor_id,))

    patients = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "doctor_my_patients.html",
        patients=patients
    )


@app.route("/doctor/upload_prescription", methods=["POST"])
def upload_prescription():

    if "user_id" not in session or session.get("role") != "doctor":
        return redirect(url_for("login"))

    appointment_id = request.form["appointment_id"]
    file = request.files["prescription"]

    filename = secure_filename(file.filename)
    path = f"prescriptions/{appointment_id}_{filename}"
    file.save(os.path.join("static", path))

    conn = get_db()
    cur = conn.cursor()

    # Save prescription file
    cur.execute("""
        UPDATE appointments
        SET prescription_file=%s, status='Completed'
        WHERE id=%s
    """, (path, appointment_id))

    # Get patient id
    cur.execute("SELECT patient_id FROM appointments WHERE id=%s", (appointment_id,))
    patient_id = cur.fetchone()[0]

    # Create notification
    cur.execute("""
        INSERT INTO notifications (user_id, message)
        VALUES (%s, %s)
    """, (patient_id, "Your prescription has been uploaded by the doctor."))

    conn.commit()
    cur.close()
    conn.close()

    flash("Prescription uploaded successfully!", "success")
    return redirect(url_for("doctor_appointments"))


@app.route("/medicine/respond/<status>/<int:med_id>")
def medicine_response(status, med_id):

    if status not in ["YES", "NO"]:
        return "Invalid response"

    new_status = "TAKEN" if status == "YES" else "MISSED"

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE medicine_tracking
        SET status=%s
        WHERE id=%s
    """, (new_status, med_id))
    conn.commit()

    cur.close()
    conn.close()

    return "✅ Response recorded. Thank you!"


# @scheduler.task("interval", id="medicine_reminder", minutes=5)
# def medicine_reminder():
#     with app.app_context():
#         conn = get_db()
#         cur = conn.cursor(dictionary=True)

#         now = datetime.now()
#         current_hour = now.hour
#         today = now.date()

#         time_map = {
#             "Morning": range(6, 12),
#             "Afternoon": range(12, 16),
#             "Evening": range(16, 20),
#             "Night": range(20, 24)
#         }

#         # Fetch all pending medicines
#         cur.execute("""
#             SELECT m.*, u.email, u.phone_no
#             FROM medicine_tracking m
#             JOIN users u ON m.patient_id = u.id
#             WHERE m.status = 'PENDING'
#         """)
#         medicines = cur.fetchall()

#         for m in medicines:

#             # ✅ 1. Stop reminders after duration ends
#             start_date = m.get("created_at")
#             duration_days = m.get("duration")

#             if start_date and duration_days:
#                 end_date = start_date + timedelta(days=int(duration_days))
#                 if now.date() > end_date.date():
#                     cur.execute("""
#                         UPDATE medicine_tracking
#                         SET status = 'COMPLETED'
#                         WHERE id = %s
#                     """, (m["id"],))
#                     continue

#             # ✅ 2. Check time slot
#             slots = [s.strip() for s in m["time_slot"].split(",")]
#             current_slot = None

#             for slot in slots:
#                 if current_hour in time_map.get(slot, []):
#                     current_slot = slot
#                     break

#             if not current_slot:
#                 continue

#             # ✅ 3. NEW LOGIC → send only once per slot per day
#             if (
#                 m.get("last_notified_slot") == current_slot and
#                 m.get("last_notified_date") == today
#             ):
#                 continue

#             # ✅ 4. Send notifications
#             send_medicine_email(m["email"], m)

#             send_sms(
#                 m["phone_no"],
#                 f"""💊 Medicine Reminder
# Medicine: {m['medicine_name']}
# Dosage: {m['dosage']}
# Time: {current_slot}

# Reply:
# YES {m['id']} → Taken
# NO {m['id']} → Not Taken
# """
#             )

#             # ✅ 5. Update notification tracking
#             cur.execute("""
#                 UPDATE medicine_tracking
#                 SET last_notified_slot = %s,
#                     last_notified_date = %s
#                 WHERE id = %s
#             """, (current_slot, today, m["id"]))

#         conn.commit()
#         cur.close()
#         conn.close()

@scheduler.task("interval", id="medicine_reminder", minutes=1)
def medicine_reminder():
    with app.app_context():
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        now = datetime.now()
        current_time = now.strftime("%H:%M")
        today = now.date()

        # fixed reminder times
        fixed_times = {
            "Morning": "09:00",
            "Afternoon": "14:00",
            "Night": "20:00"
        }

        cur.execute("""
            SELECT m.*, u.email, u.phone_no
            FROM medicine_tracking m
            JOIN users u ON m.patient_id = u.id
            WHERE m.status = 'PENDING'
        """)
        medicines = cur.fetchall()

        for m in medicines:

            # ✅ STOP AFTER DURATION (FIXED)
            start_date = m.get("start_date")
            duration_days = m.get("duration")

            if start_date and duration_days:
                end_date = start_date + timedelta(days=int(duration_days))

                if now.date() > end_date.date():
                    cur.execute("""
                        UPDATE medicine_tracking
                        SET status = 'COMPLETED'
                        WHERE id = %s
                    """, (m["id"],))
                    continue

            # split time slots
            slots = [s.strip() for s in m["time_slot"].split(",")]

            for slot in slots:

                reminder_time = fixed_times.get(slot)

                if not reminder_time:
                    continue

                # ✅ avoid duplicate reminder same day
                if (
                    m.get("last_notified_slot") == slot and
                    m.get("last_notified_date") == today
                ):
                    continue

                # ✅ exact time match
                if current_time == reminder_time:

                    # EMAIL
                    send_medicine_email(m["email"], m)

                    # SMS
                    send_sms(
                        m["phone_no"],
                        f"""💊 Medicine Reminder
Medicine: {m['medicine_name']}
Dosage: {m['dosage']}
Time: {slot}
Reply YES after taking medicine
"""
                    )

                    # update last notified
                    cur.execute("""
                        UPDATE medicine_tracking
                        SET last_notified_slot = %s,
                            last_notified_date = %s
                        WHERE id = %s
                    """, (slot, today, m["id"]))

        conn.commit()
        cur.close()
        conn.close()


def send_medicine_email(to_email, m):
    try:
        with app.app_context():
            msg = Message(
                subject="💊 Medicine Reminder - HealthCare+",
                sender=app.config['MAIL_USERNAME'],
                recipients=[to_email]
            )

            yes_link = url_for(
                "medicine_email_response",
                status="YES",
                med_id=m["id"],
                _external=True
            )

            no_link = url_for(
                "medicine_email_response",
                status="NO",
                med_id=m["id"],
                _external=True
            )

            msg.html = f"""
            <div style="font-family:Arial;padding:15px">
                <h3>⏰ Medicine Reminder</h3>

                <p><b>Medicine:</b> {m['medicine_name']}</p>
                <p><b>Dosage:</b> {m['dosage']}</p>
                <p><b>Time Slot:</b> {m['time_slot']}</p>

                <br>

                <a href="{yes_link}"
                   style="padding:10px 18px;background:#16a34a;
                          color:white;text-decoration:none;
                          border-radius:6px;margin-right:10px;">
                   ✅ YES, I took it
                </a>

                <a href="{no_link}"
                   style="padding:10px 18px;background:#dc2626;
                          color:white;text-decoration:none;
                          border-radius:6px;">
                   ❌ NO, I missed it
                </a>

                <br><br>
                <small>This reminder will repeat daily based on your schedule.</small>
            </div>
            """

            mail.send(msg)
            print(f"✅ Medicine email sent to {to_email}")

    except Exception as e:
        print("❌ Error sending medicine email:", e)


@app.route("/sms/reply", methods=["POST"])
def sms_reply():
    from twilio.twiml.messaging_response import MessagingResponse

    incoming_msg = request.form.get("Body", "").strip().upper()
    parts = incoming_msg.split()

    if len(parts) != 2:
        return "Invalid format"

    status, med_id = parts

    if status not in ["YES", "NO"]:
        return "Invalid response"

    new_status = "TAKEN" if status == "YES" else "MISSED"

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        UPDATE medicine_tracking
        SET status=%s
        WHERE id=%s
    """, (new_status, med_id))

    conn.commit()
    cur.close()
    conn.close()

    resp = MessagingResponse()
    resp.message("✅ Thank you! Your response has been recorded.")
    return str(resp)


@app.route("/medicine/email/respond/<status>/<int:med_id>")
def medicine_email_response(status, med_id):

    if status not in ["YES", "NO"]:
        return "Invalid response"

    new_status = "TAKEN" if status == "YES" else "MISSED"

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        UPDATE medicine_tracking
        SET status=%s
        WHERE id=%s
    """, (new_status, med_id))

    conn.commit()
    cur.close()
    conn.close()

    return """
    <h2>✅ Thank you!</h2>
    <p>Your response has been recorded successfully.</p>
    """

@app.route("/test-email")
def test_email():
    msg = Message(
        "Test Email",
        sender=app.config['MAIL_USERNAME'],
        recipients=["YOUR_EMAIL@gmail.com"]
    )
    msg.body = "This is a test email from HealthCare+"

    mail.send(msg)
    return "Email sent"


@app.route("/admin/users")
def admin_users():
    if "user_id" not in session or session.get("role") != "Admin":
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT name, email, phone_no, role FROM users ORDER BY id ASC")
    users = cur.fetchall()
    cur.close()
    conn.close()

    return render_template("admin_users.html", users=users)

@app.route("/admin/doctors")
def admin_doctors():
    if "user_id" not in session or session.get("role") != "Admin":
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT name, speciality, hospital, mobile_no
        FROM doctor_directory
        ORDER BY name ASC
    """)
    doctors = cur.fetchall()
    cur.close()
    conn.close()

    return render_template("admin_doctors.html", doctors=doctors)


def send_patient_appointment_email(email, patient_name, doctor_name, date, time):
    msg = Message(
        "Appointment Confirmed | HealthCare+",
        sender=app.config['MAIL_USERNAME'],
        recipients=[email]
    )
    msg.body = f"""
Hello {patient_name},

✅ Your appointment has been successfully booked.

Doctor: Dr. {doctor_name}
Date: {date}
Time: {time}

Thank you for choosing HealthCare+.
"""
    mail.send(msg)


def send_doctor_appointment_email(email, doctor_name, patient_name, date, time, reason):
    msg = Message(
        "New Appointment Booked | HealthCare+",
        sender=app.config['MAIL_USERNAME'],
        recipients=[email]
    )
    msg.body = f"""
Hello Dr. {doctor_name},

📅 A new appointment has been booked.

Patient: {patient_name}
Date: {date}
Time: {time}
Reason: {reason}

Please login to your dashboard for more details.
"""
    mail.send(msg)

def send_patient_appointment_sms(phone, patient_name, doctor_name, date, time):
    message = (
        f"✅ Appointment Confirmed\n"
        f"Patient: {patient_name}\n"
        f"Doctor: Dr. {doctor_name}\n"
        f"Date: {date}\n"
        f"Time: {time}\n"
        f"- HealthCare+"
    )
    return send_sms(phone, message)


def send_doctor_appointment_sms(phone, doctor_name, patient_name, date, time, reason):
    message = (
        f"📅 New Appointment Booked\n"
        f"Patient: {patient_name}\n"
        f"Date: {date}\n"
        f"Time: {time}\n"
        f"Reason: {reason}\n"
        f"- HealthCare+"
    )
    return send_sms(phone, message)

@scheduler.task("interval", id="appointment_reminder", minutes=30)
def appointment_reminder():
    with app.app_context():
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        tomorrow = (datetime.now() + timedelta(days=1)).date()

        cur.execute("""
            SELECT 
                a.id,
                a.appointment_date,
                a.appointment_time,
                u.name AS patient_name,
                u.email AS patient_email,
                u.phone_no AS patient_phone,
                d.name AS doctor_name,
                du.email AS doctor_email,
                d.mobile_no AS doctor_phone
            FROM appointments a
            JOIN users u ON a.patient_id = u.id
            JOIN doctor_directory d ON a.doctor_id = d.doctor_id
            JOIN users du ON du.id = d.doctor_id
            WHERE a.appointment_date=%s
              AND a.status='Upcoming'
              AND a.reminder_sent=0
        """, (tomorrow,))

        appointments = cur.fetchall()

        for appt in appointments:
            time_str = appt["appointment_time"]

            #  Email
            send_patient_appointment_email(
                appt["patient_email"],
                appt["patient_name"],
                appt["doctor_name"],
                tomorrow,
                time_str
            )

            #  SMS
            send_patient_appointment_sms(
                appt["patient_phone"],
                appt["patient_name"],
                appt["doctor_name"],
                tomorrow,
                time_str
            )

            #  WhatsApp
            send_whatsapp_message(
                appt["patient_phone"],
                f"📅 Reminder: Appointment with Dr. {appt['doctor_name']} tomorrow at {time_str}"
            )

            #  Mark reminder sent
            cur.execute(
                "UPDATE appointments SET reminder_sent=1 WHERE id=%s",
                (appt["id"],)
            )

        conn.commit()
        cur.close()
        conn.close()

@app.route("/appointment/cancel/<int:appt_id>")
def cancel_appointment(appt_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # Fetch appointment details
    cur.execute("""
        SELECT 
            a.appointment_date,
            a.appointment_time,
            u.name AS patient_name,
            u.email AS patient_email,
            u.phone_no AS patient_phone,
            d.name AS doctor_name,
            du.email AS doctor_email,
            d.mobile_no AS doctor_phone
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        JOIN doctor_directory d ON a.doctor_id = d.doctor_id
        JOIN users du ON du.id = d.doctor_id
        WHERE a.id=%s
    """, (appt_id,))
    appt = cur.fetchone()

    if not appt:
        flash("Appointment not found", "error")
        cur.close()
        conn.close()
        return redirect(url_for("appointments"))

    # Cancel the appointment in DB
    cur.execute("UPDATE appointments SET status='Cancelled' WHERE id=%s", (appt_id,))
    conn.commit()
    cur.close()
    conn.close()

    try:
        print(f"📧 Sending patient email to {appt['patient_email']}")
        send_patient_appointment_email(
            appt["patient_email"],
            appt["patient_name"],
            appt["doctor_name"],
            appt["appointment_date"],
            appt["appointment_time"]
        )
    except Exception as e:
        print(f"❌ Failed to send patient email: {e}")

    # --- Email to doctor ---
    try:
        print(f"📧 Sending doctor email to {appt['doctor_email']}")
        send_doctor_appointment_email(
            appt["doctor_email"],
            appt["doctor_name"],
            appt["patient_name"],
            appt["appointment_date"],
            appt["appointment_time"],
            "CANCELLED"
        )
    except Exception as e:
        print(f"❌ Failed to send doctor email: {e}")

    # --- SMS to patient ---
    try:
        print(f"📱 Sending SMS to patient {appt['patient_phone']}")
        send_patient_appointment_sms(
            appt["patient_phone"],
            appt["patient_name"],
            appt["doctor_name"],
            appt["appointment_date"],
            appt["appointment_time"]
        )
    except Exception as e:
        print(f"❌ Failed to send patient SMS: {e}")

    # --- SMS to doctor ---
    try:
        print(f"📱 Sending SMS to doctor {appt['doctor_phone']}")
        send_doctor_appointment_sms(
            appt["doctor_phone"],
            appt["doctor_name"],
            appt["patient_name"],
            appt["appointment_date"],
            appt["appointment_time"],
            "CANCELLED"
        )
    except Exception as e:
        print(f"❌ Failed to send doctor SMS: {e}")

    # --- WhatsApp to patient ---
    try:
        print(f"💬 Sending WhatsApp to {appt['patient_phone']}")
        send_whatsapp_message(
            appt["patient_phone"],
            f"❌ Your appointment on {appt['appointment_date']} at {appt['appointment_time']} with {appt['doctor_name']} has been cancelled."
        )
    except Exception as e:
        print(f"❌ Failed to send WhatsApp: {e}")

    flash("❌ Appointment cancelled. Notifications attempted (check console for errors).", "success")
    return redirect(url_for("appointments"))


# Updated WhatsApp function with logging
def send_whatsapp_message(phone, message):
    try:
        print(f"Sending WhatsApp to {phone}: {message}")
        client = Client(TWILIO_SID, TWILIO_AUTH)
        client.messages.create(
            from_="whatsapp:+14155238886",  # Twilio sandbox
            to=f"whatsapp:{phone}",
            body=message
        )
        print("✅ WhatsApp message sent")
    except Exception as e:
        print("❌ WhatsApp error:", e)



def send_whatsapp_message(to, body):
    """
    Send WhatsApp message using Twilio.
    - 'to' must include country code, e.g., +919876543210
    - 'body' is the message text
    """
    from twilio.rest import Client

    client = Client(TWILIO_SID, TWILIO_AUTH)
    try:
        msg = client.messages.create(
            body=body,
            from_="whatsapp:+14155238886",  # Twilio Sandbox number (or your approved number)
            to=f"whatsapp:{to}"              # patient number with country code
        )
        print(f"✅ WhatsApp sent: {msg.sid}")
        return {"type": "success", "sid": msg.sid}
    except Exception as e:
        print("❌ WhatsApp sending error:", e)
        return {"type": "error", "message": str(e)}


@app.route("/prescription/add", methods=["POST"])
def add_prescription():
    if "user_id" not in session or session.get("role","").lower() != "doctor":
        return redirect(url_for("login"))

    doctor_id = session["user_id"]
    patient_id = request.form.get("patient_id")
    medicines = request.form.get("medicines")

    if not patient_id or not medicines:
        flash("Please select patient and enter medicines.", "error")
        return redirect(url_for("prescriptions"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    #  Insert prescription into DB
    try:
        cur.execute("""
            INSERT INTO prescriptions (patient_id, doctor_id, medicines, created_at)
            VALUES (%s, %s, %s, NOW())
        """, (patient_id, doctor_id, medicines))
        conn.commit()
        prescription_id = cur.lastrowid
        print("✅ Prescription inserted with ID:", prescription_id)
    except Exception as e:
        conn.rollback()
        print("❌ Error inserting prescription:", e)
        flash("Failed to add prescription.", "error")
        return redirect(url_for("prescriptions"))

    #  Fetch patient and doctor info
    try:
        cur.execute("""
            SELECT u.name AS patient_name, u.email AS patient_email, u.phone_no AS patient_phone,
                   d.name AS doctor_name, du.email AS doctor_email, d.mobile_no AS doctor_phone
            FROM users u
            JOIN doctor_directory d ON d.doctor_id=%s
            JOIN users du ON du.id=d.doctor_id
            WHERE u.id=%s
        """, (doctor_id, patient_id))
        info = cur.fetchone()
        if not info:
            print("❌ Patient or doctor info not found!")
            flash("Cannot fetch patient info for notifications.", "error")
            return redirect(url_for("prescriptions"))
    except Exception as e:
        print("❌ Error fetching patient info:", e)
        flash("Failed to fetch patient info.", "error")
        return redirect(url_for("prescriptions"))

    cur.close()
    conn.close()

    # Send notifications
    try:
        # Email
        send_patient_appointment_email(
            info["patient_email"],
            info["patient_name"],
            info["doctor_name"],
            "N/A",
            "N/A",
            subject="New Prescription Added"
        )
        send_doctor_appointment_email(
            info["doctor_email"],
            info["doctor_name"],
            info["patient_name"],
            "N/A",
            "N/A",
            status="PRESCRIPTION ADDED",
            subject="Prescription Added Successfully"
        )
        print("✅ Emails sent")
    except Exception as e:
        print("❌ Email sending error:", e)

    try:
        # SMS
        send_patient_appointment_sms(
            info["patient_phone"],
            info["patient_name"],
            info["doctor_name"],
            "N/A",
            "N/A",
            message="A new prescription has been added for you by your doctor."
        )
        send_doctor_appointment_sms(
            info["doctor_phone"],
            info["doctor_name"],
            info["patient_name"],
            "N/A",
            "N/A",
            status="PRESCRIPTION ADDED",
            message="Prescription added successfully."
        )
        print("✅ SMS sent")
    except Exception as e:
        print("❌ SMS sending error:", e)

    try:
        # WhatsApp
        send_whatsapp_message(
            info["patient_phone"],
            f"💊 Hello {info['patient_name']}, a new prescription has been added by Dr. {info['doctor_name']}."
        )
        print("✅ WhatsApp sent")
    except Exception as e:
        print("❌ WhatsApp error:", e)

    flash("✅ Prescription added & notifications sent.", "success")
    return redirect(url_for("prescriptions"))

from flask import session
import mysql.connector
from datetime import datetime

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Shubh@123",
        database="healthcare"
    )

def get_recent_appointments(patient_id, limit=5):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT a.appointment_date, a.appointment_time, a.reason, a.status, d.name AS doctor_name
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.patient_id = %s
        ORDER BY a.appointment_date DESC, a.appointment_time DESC
        LIMIT %s
    """, (patient_id, limit))
    result = cursor.fetchall()
    cursor.close()
    db.close()
    return result

def get_recent_prescriptions(patient_id, limit=5):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT prescription_date AS date, medicines, prescription_file AS file
        FROM prescriptions
        WHERE patient_id = %s
        ORDER BY prescription_date DESC
        LIMIT %s
    """, (patient_id, limit))
    result = cursor.fetchall()
    cursor.close()
    db.close()
    return result

def get_recent_reports(patient_id, limit=5):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT report_date AS date, report_file AS file
        FROM reports
        WHERE patient_id = %s
        ORDER BY report_date DESC
        LIMIT %s
    """, (patient_id, limit))
    result = cursor.fetchall()
    cursor.close()
    db.close()
    return result

@app.route("/notifications")
def notifications():

    if "user_id" not in session:
        return redirect(url_for("login"))

    patient_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    notifications = []

    #  APPOINTMENT NOTIFICATIONS (5 DAYS)
 
    cur.execute("""
        SELECT a.appointment_date AS date, a.status
        FROM appointments a
        WHERE a.patient_id = %s
        AND a.appointment_date >= CURDATE() - INTERVAL 5 DAY
        ORDER BY a.appointment_date DESC
    """, (patient_id,))

    for a in cur.fetchall():
        notifications.append({
            "type": "appointment",
            "title": "Appointment Update",
            "message": f"Your appointment is {a['status']} on {a['date']}.",
            "time_label": a['date'].strftime('%d %b %Y')
        })

    # PRESCRIPTION NOTIFICATIONS (5 DAYS)
  
    cur.execute("""
        SELECT pr.created_at AS date, pr.medicines
        FROM prescriptions pr
        WHERE pr.patient_id = %s
        AND pr.created_at >= NOW() - INTERVAL 5 DAY
        ORDER BY pr.created_at DESC
    """, (patient_id,))

    for p in cur.fetchall():
        notifications.append({
            "type": "medicine",
            "title": "Prescription Uploaded",
            "message": f"Medicines prescribed: {p['medicines']}",
            "time_label": p['date'].strftime('%d %b %Y')
        })

  
    #  REPORT NOTIFICATIONS (5 DAYS)
   
    cur.execute("""
        SELECT r.uploaded_at AS date
        FROM patient_reports r
        WHERE r.patient_id = %s
        AND r.uploaded_at >= NOW() - INTERVAL 5 DAY
        ORDER BY r.uploaded_at DESC
    """, (patient_id,))

    for r in cur.fetchall():
        notifications.append({
            "type": "report",
            "title": "Report Uploaded",
            "message": "A new medical report has been uploaded.",
            "time_label": r['date'].strftime('%d %b %Y')
        })

    cur.close()
    conn.close()

    return render_template(
        "notifications.html",
        notifications=notifications
    )


@app.route("/api/medicine_status")
def api_medicine_status():
    if "user_id" not in session:
        return jsonify([])

    patient_id = session["user_id"]

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # ✅ STEP 1: Fix NULL start_date (important for old records)
    cur.execute("""
        UPDATE medicine_tracking
        SET start_date = NOW()
        WHERE start_date IS NULL AND id IS NOT NULL
    """)

    # ✅ STEP 2: Mark expired medicines as COMPLETED
    cur.execute("""
        UPDATE medicine_tracking
        SET status='COMPLETED'
        WHERE patient_id=%s
        AND start_date IS NOT NULL
        AND DATE_ADD(start_date, INTERVAL duration DAY) <= NOW()
    """, (patient_id,))

    # ✅ STEP 3: Fetch ONLY active medicines
    cur.execute("""
        SELECT id, medicine_name, dosage, time_slot, duration, status
        FROM medicine_tracking
        WHERE patient_id=%s
        AND start_date IS NOT NULL
        AND DATE_ADD(start_date, INTERVAL duration DAY) > NOW()
        ORDER BY start_date DESC
    """, (patient_id,))

    medicines = cur.fetchall()

    conn.commit()   # ✅ commit updates
    cur.close()
    conn.close()

    return jsonify(medicines)

@app.route("/doctor/analytics")
def doctor_analytics():
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        return redirect(url_for("login"))

    doctor_id = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 1️⃣ Total appointments for this doctor
    cur.execute("""
        SELECT COUNT(*) AS total
        FROM appointments
        WHERE doctor_id = %s
    """, (doctor_id,))
    total_appointments = cur.fetchone()["total"]

    # 2️⃣ Completed appointments
    cur.execute("""
        SELECT COUNT(*) AS completed
        FROM appointments
        WHERE doctor_id = %s AND status = 'Completed'
    """, (doctor_id,))
    completed_appointments = cur.fetchone()["completed"]

    # 3️⃣ Cancelled appointments
    cur.execute("""
        SELECT COUNT(*) AS cancelled
        FROM appointments
        WHERE doctor_id = %s AND status = 'Cancelled'
    """, (doctor_id,))
    cancelled_appointments = cur.fetchone()["cancelled"]

    # 4️⃣ Appointments per month (current year)
    cur.execute("""
        SELECT MONTH(appointment_date) AS month_idx, COUNT(*) AS count
        FROM appointments
        WHERE doctor_id = %s AND YEAR(appointment_date) = YEAR(CURDATE())
        GROUP BY MONTH(appointment_date)
        ORDER BY month_idx
    """, (doctor_id,))
    month_data = cur.fetchall()

    # Prepare month labels and counts
    month_labels = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    appointments_per_month = [0]*12
    for row in month_data:
        idx = row['month_idx'] - 1  # MySQL months 1-12
        appointments_per_month[idx] = row['count']

    # 5️⃣ Weekly appointments done (last 7 days)
    cur.execute("""
        SELECT DAYOFWEEK(appointment_date) AS day_index, COUNT(*) AS count
        FROM appointments
        WHERE doctor_id = %s AND status = 'Completed' 
          AND appointment_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        GROUP BY DAYOFWEEK(appointment_date)
        ORDER BY day_index
    """, (doctor_id,))
    weekly_data = cur.fetchall()

    # Map to Sun-Sat order
    weekly_appointments = [0]*7
    for row in weekly_data:
        idx = row['day_index']  # 1=Sun .. 7=Sat
        weekly_appointments[idx-1] = row['count']

    cur.close()
    conn.close()

    return render_template(
        "doctor_analytics.html",
        total_appointments=total_appointments,
        completed_appointments=completed_appointments,
        cancelled_appointments=cancelled_appointments,
        month_labels=month_labels,
        appointments_per_month=appointments_per_month,
        weekly_appointments=weekly_appointments
    )


from flask import render_template
from datetime import datetime, timedelta
from flask import render_template
from mysql.connector import Error
from datetime import datetime, timedelta

@app.route("/admin/system-health")
def admin_system_health():
    # 🔐 Admin check (optional)
    if "user_id" not in session or session.get("role", "").lower() != "admin":
        flash("Please login as admin", "error")
        return redirect(url_for("login"))

    # 1️⃣ Check DB connection
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT 1")  # simple query to test connection
        db_status = "Connected"
    except Error:
        db_status = "Disconnected"
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass

    # 2️⃣ Pending appointments
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM appointments WHERE status='Upcoming'")
        pending_appointments = cur.fetchone()[0]
    except:
        pending_appointments = "N/A"
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass

    # 3️⃣ Scheduler status
    # If using APScheduler
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler_status = "Running" if scheduler.running else "Stopped"
    except:
        scheduler_status = "Unknown"

    # 4️⃣ Errors in last 24h
    # Assuming you have a table 'error_logs' with column 'created_at'
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT COUNT(*) FROM error_logs
            WHERE created_at >= %s
        """, (datetime.now() - timedelta(days=1),))
        error_count = cur.fetchone()[0]
    except:
        error_count = 0
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass

    # Package into dictionary for template
    system_health = {
        "db_status": db_status,
        "scheduler_status": scheduler_status,
        "pending_appointments": pending_appointments,
        "error_count": error_count
    }

    # Render the template
    return render_template("admin_system_health.html", system_health=system_health)

from flask import render_template, session, redirect, url_for
from datetime import datetime

@app.route("/admin/analytics")
def admin_analytics():
    # 🔐 Admin login check
    if "user_id" not in session or session.get("role", "").lower() != "admin":
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 1️⃣ Total users
    cur.execute("SELECT COUNT(*) AS total_users FROM users")
    total_users = cur.fetchone()["total_users"]

    # 2️⃣ Total doctors
    cur.execute("SELECT COUNT(*) AS total_doctors FROM users WHERE role='doctor'")
    total_doctors = cur.fetchone()["total_doctors"]

    # 3️⃣ Total patients
    cur.execute("SELECT COUNT(*) AS total_patients FROM users WHERE role='patient'")
    total_patients = cur.fetchone()["total_patients"]

    # 4️⃣ Total appointments completed
    cur.execute("SELECT COUNT(*) AS completed_appointments FROM appointments WHERE status='Completed'")
    completed_appointments = cur.fetchone()["completed_appointments"]

    # 5️⃣ Total upcoming appointments
    cur.execute("SELECT COUNT(*) AS upcoming_appointments FROM appointments WHERE status='Upcoming'")
    upcoming_appointments = cur.fetchone()["upcoming_appointments"]

    # 6️⃣ Appointments per month chart
    cur.execute("""
        SELECT MONTH(appointment_date) AS month, COUNT(*) AS appt_count
        FROM appointments
        GROUP BY MONTH(appointment_date)
        ORDER BY month
    """)
    appt_per_month_raw = cur.fetchall()
    # Prepare data for chart
    month_labels = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    appt_counts = [0]*12
    for row in appt_per_month_raw:
        month_index = row['month'] - 1  # 1-12 → 0-11
        appt_counts[month_index] = row['appt_count']

    cur.close()
    conn.close()

    return render_template(
        "admin_analytics.html",
        total_users=total_users,
        total_doctors=total_doctors,
        total_patients=total_patients,
        completed_appointments=completed_appointments,
        upcoming_appointments=upcoming_appointments,
        month_labels=month_labels,
        appt_counts=appt_counts
    )
@app.route("/admin/patient-records")
def admin_patient_records():
    # 🔐 Admin login check
    if "user_id" not in session or session.get("role", "").lower() != "admin":
        flash("Please login as admin", "error")
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # Fetch all appointments as records
    cur.execute("""
        SELECT 
            a.id AS record_id,
            u.name AS patient_name,
            u.email,
            u.phone_no,
            a.reason AS description,
            a.status,
            a.appointment_date,
            a.appointment_time
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        ORDER BY a.appointment_date DESC, a.appointment_time DESC
    """)

    records = cur.fetchall()
    cur.close()
    conn.close()

    return render_template(
        "admin_patient_records.html",
        records=records
    )


def generate_prescription_pdf(patient_name, phone, doctor_name, medicines, appointment_id):
    folder = "static/prescriptions"
    os.makedirs(folder, exist_ok=True)

    file_path = f"{folder}/prescription_{appointment_id}.pdf"

    doc = SimpleDocTemplate(file_path)
    styles = getSampleStyleSheet()

    content = []

    # 🔹 Logo (Optional - place logo.png in static folder)
    try:
        logo = Image("static/logo.png", width=80, height=50)
        content.append(logo)
    except:
        pass

    # 🔹 Title
    content.append(Paragraph("<b>HealthCare+ Prescription</b>", styles['Title']))
    content.append(Spacer(1, 10))

    # 🔹 Date
    date_str = datetime.now().strftime("%d-%m-%Y %H:%M")
    content.append(Paragraph(f"<b>Date:</b> {date_str}", styles['Normal']))
    content.append(Spacer(1, 10))

    # 🔹 Patient + Doctor Info Table
    info_data = [
        ["Doctor", f"Dr. {doctor_name}"],
        ["Patient", patient_name],
        ["Phone", phone],
    ]

    table = Table(info_data, colWidths=[100, 300])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.black),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 8)
    ]))

    content.append(table)
    content.append(Spacer(1, 20))

    # 🔹 Medicines Section
    content.append(Paragraph("<b>Medicines & Instructions</b>", styles['Heading2']))
    content.append(Spacer(1, 10))

    for line in medicines.split("\n"):
        if line.strip():
            content.append(Paragraph(f"• {line}", styles['Normal']))
            content.append(Spacer(1, 5))

    content.append(Spacer(1, 20))

    # 🔹 Signature (Optional)
    content.append(Spacer(1, 30))

    content.append(Paragraph("<b>Doctor Signature</b>", styles['Normal']))
    content.append(Spacer(1, 10))

    content.append(Paragraph(f"Dr. {doctor_name}", styles['Heading3']))

    # 🔹 Footer
    content.append(Paragraph(
        "<i>Note: Take medicines as prescribed. Contact doctor if issues arise.</i>",
        styles['Normal']
    ))

    doc.build(content)

    return f"prescriptions/prescription_{appointment_id}.pdf"

def send_patient_report_email(email, patient_name, doctor_name, report_title, report_date):
    msg = Message(
        "New Medical Report Uploaded | HealthCare+",
        sender=app.config['MAIL_USERNAME'],
        recipients=[email]
    )
    msg.body = f"""
Hello {patient_name},

📄 A new medical report has been uploaded by your doctor.

Doctor: Dr. {doctor_name}
Report: {report_title}
Date: {report_date}

Please login to HealthCare+ to view your report.

- HealthCare+
"""
    mail.send(msg)

def send_patient_report_sms(phone, patient_name, doctor_name, report_title, report_date):
    message = (
        f"📄 New Report Uploaded\n"
        f"Patient: {patient_name}\n"
        f"Doctor: Dr. {doctor_name}\n"
        f"Report: {report_title}\n"
        f"Date: {report_date}\n"
        f"- HealthCare+"
    )
    return send_sms(phone, message)

@app.route("/doctor/schedule", methods=["GET", "POST"])
def set_doctor_schedule():
    if "user_id" not in session or session.get("role", "").lower() != "doctor":
        return redirect(url_for("login"))

    doctor_id = session["user_id"]
    conn = get_db()
    cur = conn.cursor()

    if request.method == "POST":
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")
        holiday_date = request.form.get("holiday_date")  # can be empty

        # Upsert schedule
        cur.execute("""
            INSERT INTO doctor_schedule (doctor_id, start_time, end_time, holiday_date)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE start_time=%s, end_time=%s, holiday_date=%s
        """, (doctor_id, start_time, end_time, holiday_date, start_time, end_time, holiday_date))
        
        conn.commit()
        flash("Schedule updated!", "success")

    # Fetch current schedule
    cur.execute("SELECT * FROM doctor_schedule WHERE doctor_id=%s", (doctor_id,))
    schedule = cur.fetchone()
    cur.close()
    conn.close()

    return render_template("doctor_schedule.html", schedule=schedule)
    
@app.route('/doctor/clinics', methods=['GET', 'POST'])
def doctor_clinics():
    if "user_id" not in session or session.get("role") != "Doctor":
        return redirect(url_for("login"))

    doctor_id = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM clinic WHERE doctor_id=%s", (doctor_id,))
    clinic = cur.fetchone()

    if request.method == "POST":
        start_time = request.form.get("start_time")
        close_time = request.form.get("close_time")
        weekly_holidays = ",".join(request.form.getlist("weekly_holidays"))
        optional_dates = request.form.get("optional_dates")

        if clinic:
            cur.execute("""
                UPDATE clinic 
                SET start_time=%s, close_time=%s, weekly_holidays=%s, optional_dates=%s
                WHERE doctor_id=%s
            """, (start_time, close_time, weekly_holidays, optional_dates, doctor_id))
        else:
            cur.execute("""
                INSERT INTO clinic (doctor_id, start_time, close_time, weekly_holidays, optional_dates)
                VALUES (%s, %s, %s, %s, %s)
            """, (doctor_id, start_time, close_time, weekly_holidays, optional_dates))

        conn.commit()
        cur.close()
        conn.close()
        flash("Clinic timings updated successfully!", "success")
        return redirect(url_for("doctor_clinics"))

    cur.close()
    conn.close()
    return render_template("doctor_clinics.html", clinic=clinic)

@app.route('/get-clinic')
def get_clinic():
    doctor_id = request.args.get('doctor_id')

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT start_time, close_time, weekly_holidays, optional_dates
        FROM clinic
        WHERE doctor_id = %s
    """, (doctor_id,))

    clinic = cursor.fetchone()

    cursor.close()
    conn.close()

    return jsonify(clinic)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)


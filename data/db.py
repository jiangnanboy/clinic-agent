"""诊所预约系统的 SQLite 数据库配置和操作。"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "clinic.db")

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            doctor_id TEXT PRIMARY KEY,
            doctor_name TEXT NOT NULL,
            speciality TEXT NOT NULL,
            office_timing TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            booking_id TEXT PRIMARY KEY,
            doctor_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id),
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        )
    """)

    # 插入国内医生示例数据 (时间格式改为24小时制)
    doctors = [
        ("D1", "张建国 主任医师", "全科", "08:00-12:00"),
        ("D2", "李芳 副主任医师", "皮肤科", "09:00-15:00"),
        ("D3", "王伟 主治医师", "骨科", "08:30-11:30"),
        ("D4", "赵静 主任医师", "儿科", "14:00-17:00"),
        ("D5", "刘洋 副主任医师", "耳鼻喉科", "10:00-16:00"),
    ]

    for doctor in doctors:
        cursor.execute(
            "INSERT OR IGNORE INTO doctors (doctor_id, doctor_name, speciality, office_timing) VALUES (?, ?, ?, ?)",
            doctor
        )

    conn.commit()
    conn.close()

def get_all_doctors():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors")
    doctors = cursor.fetchall()
    conn.close()
    return doctors

def get_doctor_by_speciality(speciality):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors WHERE LOWER(speciality) = LOWER(?)", (speciality,))
    doctor = cursor.fetchone()
    conn.close()
    return doctor

def get_doctor_by_id(doctor_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors WHERE doctor_id = ?", (doctor_id,))
    doctor = cursor.fetchone()
    conn.close()
    return doctor

def create_customer(customer_id, name, phone):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO customers (customer_id, name, phone) VALUES (?, ?, ?)", (customer_id, name, phone))
    conn.commit()
    conn.close()

def get_customer_by_phone(phone):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM customers WHERE phone = ?", (phone,))
    customer = cursor.fetchone()
    conn.close()
    return customer

def create_booking(booking_id, doctor_id, customer_id, appointment_date, appointment_time, status="已预约"):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO bookings (booking_id, doctor_id, customer_id, appointment_date, appointment_time, status) VALUES (?, ?, ?, ?, ?, ?)",
        (booking_id, doctor_id, customer_id, appointment_date, appointment_time, status)
    )
    conn.commit()
    conn.close()

def get_bookings_by_doctor_and_date(doctor_id, date_str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT appointment_time FROM bookings WHERE doctor_id = ? AND appointment_date = ? AND status = '已预约'",
        (doctor_id, date_str)
    )
    bookings = cursor.fetchall()
    conn.close()
    return [b[0] for b in bookings]

def get_booking_by_id(booking_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,))
    booking = cursor.fetchone()
    conn.close()
    return booking

if __name__ == "__main__":
    print("正在初始化数据库...")
    init_db()
    print("数据库初始化成功。")
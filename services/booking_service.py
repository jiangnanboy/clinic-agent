"""预约相关操作的服务层。"""

import uuid
from datetime import datetime
from data.db import (
    create_customer,
    create_booking,
    get_customer_by_phone,
    get_bookings_by_doctor_and_date,
    get_booking_by_id
)
from services.doctor_service import parse_time_slot

def get_or_create_customer(name, phone):
    customer = get_customer_by_phone(phone)
    if customer:
        return customer[0]

    customer_id = f"CUST-{uuid.uuid4().hex[:6].upper()}"
    create_customer(customer_id, name, phone)
    return customer_id

def get_available_slots(doctor_id, office_timing):
    from services.doctor_service import generate_time_slots

    today = datetime.now().strftime("%Y-%m-%d")
    all_slots = generate_time_slots(office_timing)
    booked_times = get_bookings_by_doctor_and_date(doctor_id, today)

    available = []
    for slot in all_slots:
        slot_24h = parse_time_slot(slot)
        if slot_24h not in booked_times:
            available.append(slot)

    return available

def confirm_booking(doctor_id, customer_name, customer_phone, time_slot, appointment_date=None):
    customer_id = get_or_create_customer(customer_name, customer_phone)

    # 预约号改为 YY (医院预约缩写)
    booking_id = f"YY{datetime.now().strftime('%m%d')}-{uuid.uuid4().hex[:4].upper()}"

    if not appointment_date:
        appointment_date = datetime.now().strftime("%Y-%m-%d")
    appointment_time = parse_time_slot(time_slot)

    create_booking(booking_id, doctor_id, customer_id, appointment_date, appointment_time)

    return booking_id

def get_booking_details(booking_id):
    booking = get_booking_by_id(booking_id)
    if booking:
        return {
            "booking_id": booking[0],
            "doctor_id": booking[1],
            "customer_id": booking[2],
            "appointment_date": booking[3],
            "appointment_time": booking[4],
            "status": booking[5]
        }
    return None
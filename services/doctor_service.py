"""医生相关操作的服务层。"""

from data.db import get_all_doctors, get_doctor_by_speciality, get_doctor_by_id

def get_specialities_list():
    """获取所有科室列表"""
    doctors = get_all_doctors()
    return list(dict.fromkeys([doc[2] for doc in doctors]))

def get_doctor_info(speciality):
    """通过科室获取医生信息"""
    doctor = get_doctor_by_speciality(speciality)
    if doctor:
        return {
            "doctor_id": doctor[0],
            "doctor_name": doctor[1],
            "speciality": doctor[2],
            "office_timing": doctor[3]
        }
    return None

def get_doctor_info_by_id(doctor_id):
    """通过ID获取医生信息"""
    doctor = get_doctor_by_id(doctor_id)
    if doctor:
        return {
            "doctor_id": doctor[0],
            "doctor_name": doctor[1],
            "speciality": doctor[2],
            "office_timing": doctor[3]
        }
    return None

def generate_time_slots(office_timing):
    """根据出诊时间生成小时级时间段 (国内采用24小时制)"""
    start_time, end_time = office_timing.split("-")
    start_hour = int(start_time.split(":")[0])
    end_hour = int(end_time.split(":")[0])

    slots = []
    for hour in range(start_hour, end_hour):
        slots.append(f"{hour:02d}:00")

    return slots

def parse_time_slot(slot_str):
    """解析时间字符串为标准格式。
    由于已经统一为24小时制 HH:00，直接返回即可。
    """
    return slot_str.split(":")[0] + ":00"
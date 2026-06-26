from datetime import datetime,date,timedelta
import string
import secrets
from database.db_connection import get_study_week_by_date,get_study_year,get_study_year_info
def to_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()
def random_password(length=8):
    chars=string.ascii_letters+string.digits
    return ''.join(secrets.choice(chars) for i in range(length))

def valid_rank(rank):
    try:
        rank=int(rank)
        if rank in [1,2,3,4]:
            return rank
        return 1
    except:
        return 1

def level_name(rank):
    levels={1:"Thường",2:"CLC",3:"Cận chuyên",4:"Chuyên"}
    return levels.get(rank,"Thường")

def day_name(day_of_week):
    days = {
        1: "Thứ 2",
        2: "Thứ 3",
        3: "Thứ 4",
        4: "Thứ 5",
        5: "Thứ 6",
        6: "Thứ 7",
        7: "Chủ nhật"
    }
    return days.get(day_of_week, "")

def parse_time(value):
    if hasattr(value, "hour"):
        return value
    if len(value) == 5:
        return datetime.strptime(value, "%H:%M").time()
    return datetime.strptime(value, "%H:%M:%S").time()

def ensure_class_session(cursor,class_id,teacher_id,study_week,study_year,study_date,start_time,end_time):
    study_date_obj = to_date(study_date)
    study_date_str = study_date_obj.strftime("%Y-%m-%d")

    start_time_obj = parse_time(start_time)
    end_time_obj = parse_time(end_time)

    start_time_str = start_time_obj.strftime("%H:%M:%S")
    end_time_str = end_time_obj.strftime("%H:%M:%S")

    cursor.execute("""
        SELECT 1
        FROM class_session
        WHERE class_id=?
        AND teacher_id=?
        AND study_date=?
        AND CONVERT(VARCHAR(8), start_time, 108)=?
        AND CONVERT(VARCHAR(8), end_time, 108)=?
    """, (class_id, teacher_id, study_date_str, start_time_str, end_time_str))

    exists = cursor.fetchone()

    if not exists:
        cursor.execute("""
            INSERT INTO class_session
            (class_id, teacher_id, study_date, study_week, study_year, start_time, end_time)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            class_id,
            teacher_id,
            study_date_str,
            study_week,
            study_year,
            start_time_str,
            end_time_str
        ))
def ensure_class_study_records(cursor,class_id,study_week,study_year,study_date):
    study_date = to_date(study_date).strftime("%Y-%m-%d")
    cursor.execute("SELECT class_name FROM clazz WHERE class_id=?",(class_id,))
    clazz=cursor.fetchone()
    if not clazz:
        return False
    class_name = clazz.class_name
    cursor.execute("SELECT student_id FROM student WHERE class_id=? AND student_status=N'Đang học'",(class_id,))
    students=cursor.fetchall()
    for s in students:
        cursor.execute("""
            SELECT 1
            FROM attendance
            WHERE student_id=?
            AND class_id=?
            AND study_week=?
            AND study_year=?
            AND study_date=?
        """, (s.student_id, class_id, study_week, study_year, study_date))

        exists = cursor.fetchone()

        if not exists:
            cursor.execute("""
                INSERT INTO attendance
                (student_id, class_id, study_week, study_year, attended, study_date)
                VALUES (?, ?, ?, ?, 1, ?)
            """, (s.student_id, class_id, study_week, study_year, study_date))
        cursor.execute("""
            SELECT 1
            FROM student_result
            WHERE student_id=?
            AND class_id=?
            AND study_week=?
            AND study_year=?
            AND study_date=?
        """, (s.student_id, class_id, study_week, study_year, study_date))

        exists = cursor.fetchone()

        if not exists:
            cursor.execute("""
                INSERT INTO student_result
                (student_id, class_id, class_name, study_week, study_year, study_date, result_status)
                VALUES (?, ?, ?, ?, ?, ?, N'Chưa có điểm')
            """, (s.student_id, class_id, class_name, study_week, study_year, study_date))
    return True
def ensure_session_records(cursor, class_id, teacher_id, study_date, start_time, end_time):
    study_date_obj = to_date(study_date)
    study_date_str = study_date_obj.strftime("%Y-%m-%d")

    start_time_obj = parse_time(start_time)
    end_time_obj = parse_time(end_time)

    start_time_str = start_time_obj.strftime("%H:%M:%S")
    end_time_str = end_time_obj.strftime("%H:%M:%S")

    study_year = get_study_year()
    study_week = get_study_week_by_date(study_date_str)

    ensure_class_session(cursor, class_id, teacher_id, study_week, study_year, study_date_str, start_time_str, end_time_str)
    ensure_class_study_records(cursor, class_id, study_week, study_year, study_date_str)

def backfill_teacher_sessions(cursor, teacher_id, from_date=None, until_date=None):
    study_year = get_study_year()
    study_info = get_study_year_info()

    study_start = datetime(
        study_info["start_year"],
        study_info["start_month"],
        study_info["start_day"]
    ).date()

    study_end = datetime(
        study_info["end_year"],
        study_info["end_month"],
        study_info["end_day"]
    ).date()

    if from_date is None:
        from_date = study_start
    else:
        from_date = to_date(from_date)

    if until_date is None:
        until_date = min(datetime.today().date(), study_end)
    else:
        until_date = to_date(until_date)

    from_date = max(from_date, study_start)
    until_date = min(until_date, study_end)

    if from_date > until_date:
        return

    schedule_by_date = {}

    cursor.execute("""
        SELECT 
            f.fixed_schedule_id,
            f.class_id,
            f.teacher_id,
            f.day_of_week,
            f.start_time,
            f.end_time,
            f.start_date,
            f.end_date
        FROM fixed_class_schedule f
        WHERE f.teacher_id = ?
        AND f.study_year = ?
        AND f.schedule_status = N'Đang áp dụng'
    """, (teacher_id, study_year))

    fixed_schedules = cursor.fetchall()

    current = from_date
    while current <= until_date:
        weekday = current.weekday() + 1
        date_key = current.strftime("%Y-%m-%d")

        for s in fixed_schedules:
            schedule_start = to_date(s.start_date) if s.start_date else study_start
            schedule_end = to_date(s.end_date) if s.end_date else study_end

            if current < schedule_start or current > schedule_end:
                continue

            if weekday == s.day_of_week:
                if date_key not in schedule_by_date:
                    schedule_by_date[date_key] = []

                schedule_by_date[date_key].append({
                    "class_id": s.class_id,
                    "teacher_id": s.teacher_id,
                    "start_time": str(s.start_time)[:5],
                    "end_time": str(s.end_time)[:5],
                    "fixed_schedule_id": s.fixed_schedule_id,
                    "type": "Cố định"
                })

        current += timedelta(days=1)

    cursor.execute("""
        SELECT 
            t.fixed_schedule_id,
            t.class_id,
            t.teacher_id,
            t.schedule_date,
            t.start_time,
            t.end_time,
            t.schedule_type
        FROM temp_class_schedule t
        WHERE t.teacher_id = ?
        AND t.schedule_date BETWEEN ? AND ?
    """, (
        teacher_id,
        from_date.strftime("%Y-%m-%d"),
        until_date.strftime("%Y-%m-%d")
    ))

    temp_schedules = cursor.fetchall()

    for t in temp_schedules:
        temp_date = to_date(t.schedule_date)

        if temp_date < study_start or temp_date > study_end:
            continue

        date_key = temp_date.strftime("%Y-%m-%d")
        schedule_type = t.schedule_type.strip()

        if schedule_type in ["Nghỉ", "Đổi giờ"]:
            if date_key in schedule_by_date:
                schedule_by_date[date_key] = [
                    s for s in schedule_by_date[date_key]
                    if s["fixed_schedule_id"] != t.fixed_schedule_id
                ]

                if not schedule_by_date[date_key]:
                    del schedule_by_date[date_key]

        if schedule_type != "Nghỉ":
            if date_key not in schedule_by_date:
                schedule_by_date[date_key] = []

            schedule_by_date[date_key].append({
                "class_id": t.class_id,
                "teacher_id": t.teacher_id,
                "start_time": str(t.start_time)[:5],
                "end_time": str(t.end_time)[:5],
                "fixed_schedule_id": t.fixed_schedule_id,
                "type": schedule_type
            })

    for date_key, schedules in schedule_by_date.items():
        for s in schedules:
            ensure_session_records(
                cursor,
                s["class_id"],
                s["teacher_id"],
                date_key,
                s["start_time"],
                s["end_time"]
            )
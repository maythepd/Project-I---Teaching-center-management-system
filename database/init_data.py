from werkzeug.security import generate_password_hash
from datetime import date, datetime, timedelta

try:
    from database.db_connection import get_db
except ImportError:
    from db_connection import get_db

STUDY_YEAR = 2025
STUDY_START = date(2025, 9, 1)
STUDY_END = date(2026, 6, 30)


def d(value):
    """SQL Server DATE string: YYYY-MM-DD."""
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    return str(value)


def t(value):
    """SQL Server TIME string: HH:MM:SS."""
    value = str(value)
    if len(value) == 5:
        return value + ":00"
    return value


def dt(value):
    """SQL Server DATETIME string."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def week_of(day_str):
    day = datetime.strptime(day_str, "%Y-%m-%d").date()
    return ((day - STUDY_START).days // 7) + 1


def grade_from(correct_items, total_items):
    if not total_items:
        return None
    return round(correct_items / total_items * 10, 2)


conn = get_db()
cursor = conn.cursor()

try:
    # Nếu lỡ chạy init nhiều lần thì vẫn sạch dữ liệu.
    for table in [
        "class_session",
        "salary_rate",
        "schedule_request",
        "temp_class_schedule",
        "fixed_class_schedule",
        "attendance",
        "student_result",
        "student",
        "clazz",
        "teacher",
        "admin_post",
        "account",
        "global_variable",
    ]:
        cursor.execute(f"DELETE FROM {table}")

    for table in [
        "account", "admin_post", "teacher", "clazz", "student",
        "fixed_class_schedule", "temp_class_schedule", "schedule_request",
        "salary_rate", "class_session"
    ]:
        try:
            cursor.execute(f"DBCC CHECKIDENT ('{table}', RESEED, 0)")
        except Exception:
            pass

    # =========================
    # 1. GLOBAL VARIABLE
    # =========================
    cursor.executemany("""
        INSERT INTO global_variable(var_name, var_value)
        VALUES (?, ?)
    """, [
        ("study_year", "2025"),
        ("study_year_start_month", "9"),
        ("study_year_start_day", "1"),
        ("study_year_end_month", "6"),
        ("study_year_end_day", "30"),
    ])

    # =========================
    # 2. ACCOUNT
    # password tất cả là 123
    # =========================
    accounts = [
        ("admin1", "admin"),
        ("teacher1", "teacher"),
        ("teacher2", "teacher"),
        ("teacher3", "teacher"),
        ("teacher4", "teacher"),
        ("teacher5", "teacher"),   # giáo viên chưa assign
        ("student1", "student"),
        ("student2", "student"),
        ("student3", "student"),
        ("student4", "student"),
        ("student5", "student"),
        ("student6", "student"),
        ("student7", "student"),
        ("student8", "student"),
        ("student9", "student"),   # học sinh chưa assign lớp
        ("student10", "student"),  # account chưa assign người
    ]

    for username, account_type in accounts:
        cursor.execute("""
            INSERT INTO account(username, password, account_type, assigned, account_status)
            VALUES (?, ?, ?, 0, N'Hoạt động')
        """, (username, generate_password_hash("123"), account_type))

    cursor.execute("SELECT account_id, username FROM account")
    account_map = {r.username: r.account_id for r in cursor.fetchall()}

    # =========================
    # 3. ADMIN POST
    # =========================
    posts = [
        ("2026-06-01 08:00:00", "Thông báo lịch học tháng 6", "Các lớp học theo lịch cố định. Lịch nghỉ, dạy bù và dạy thay sẽ được cập nhật trên hệ thống.", 1),
        ("2026-06-05 09:00:00", "Nhắc học phí tháng 6", "Phụ huynh vui lòng hoàn thành học phí trước ngày 10 hằng tháng.", 1),
        ("2026-06-10 10:30:00", "Kiểm tra cuối kỳ", "Giáo viên cập nhật điểm, nhận xét và tình trạng bài tập đầy đủ sau từng buổi.", 0),
        ("2026-06-20 14:00:00", "Tuyển sinh lớp mới", "Trung tâm mở thêm lớp mới cho năm học tiếp theo.", 0),
    ]
    cursor.executemany("""
        INSERT INTO admin_post(post_time, title, content, pinned)
        VALUES (?, ?, ?, ?)
    """, posts)

    # =========================
    # 4. TEACHER
    # đủ bậc 1-4, có 1 giáo viên đã nghỉ để test filter/status
    # =========================
    teachers = [
        ("Nguyễn Văn An", "1995-03-12", "Nam", "0900000001", "an.teacher@gmail.com", 2020, account_map["teacher1"], "Đang làm việc", 1),
        ("Trần Minh Đức", "1993-07-20", "Nam", "0900000002", "duc.teacher@gmail.com", 2019, account_map["teacher2"], "Đang làm việc", 2),
        ("Lê Thu Hà", "1996-11-05", "Nữ", "0900000003", "ha.teacher@gmail.com", 2021, account_map["teacher3"], "Đang làm việc", 3),
        ("Phạm Quốc Bảo", "1990-01-18", "Nam", "0900000004", "bao.teacher@gmail.com", 2018, account_map["teacher4"], "Đang làm việc", 4),
        ("Đặng Thị Mai", "1992-04-02", "Nữ", "0900000005", "mai.teacher@gmail.com", 2017, None, "Đã nghỉ", 2),
    ]
    for teacher in teachers:
        cursor.execute("""
            INSERT INTO teacher
            (teacher_name, dob, gender, phone_number, email, start_year,
             teacher_acc, teacher_status, teacher_level_rank)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, teacher)

    cursor.execute("SELECT teacher_id, teacher_name, teacher_acc FROM teacher")
    teacher_map = {}
    for r in cursor.fetchall():
        teacher_map[r.teacher_name] = r.teacher_id
        if r.teacher_acc:
            cursor.execute("UPDATE account SET assigned=? WHERE account_id=?", (r.teacher_id, r.teacher_acc))

    # =========================
    # 5. CLASS
    # có lớp đang học, lớp đã kết thúc, lớp chưa có giáo viên
    # =========================
    classes = [
        ("M6A", teacher_map["Nguyễn Văn An"], "Đang diễn ra", "https://drive.google.com/material-m6a", 1),
        ("M7A", teacher_map["Trần Minh Đức"], "Đang diễn ra", "https://drive.google.com/material-m7a", 2),
        ("M8A", teacher_map["Lê Thu Hà"], "Đang diễn ra", "https://drive.google.com/material-m8a", 3),
        ("M9A", teacher_map["Phạm Quốc Bảo"], "Đang diễn ra", "https://drive.google.com/material-m9a", 4),
        ("E6A", None, "Đang diễn ra", "https://drive.google.com/material-e6a", 1),
        ("OLD", teacher_map["Nguyễn Văn An"], "Đã kết thúc", "https://drive.google.com/material-old", 1),
    ]
    for class_name, teacher_id, class_status, material_link, rank in classes:
        cursor.execute("""
            INSERT INTO clazz
            (class_name, number_of_student, teacher_id, class_status, material_link, class_level_rank)
            VALUES (?, 0, ?, ?, ?, ?)
        """, (class_name, teacher_id, class_status, material_link, rank))

    cursor.execute("SELECT class_id, class_name FROM clazz")
    class_map = {r.class_name: r.class_id for r in cursor.fetchall()}

    # =========================
    # 6. STUDENT
    # có học sinh đang học, đã nghỉ, chưa có lớp
    # =========================
    students = [
        ("Nguyễn Minh Anh", "2013-02-10", "Nữ", "0911000001", "student1@gmail.com", class_map["M6A"], account_map["student1"], "Đang học", 1),
        ("Trần Gia Huy", "2013-05-22", "Nam", "0911000002", "student2@gmail.com", class_map["M6A"], account_map["student2"], "Đang học", 1),
        ("Lê Bảo Ngọc", "2012-04-11", "Nữ", "0911000003", "student3@gmail.com", class_map["M7A"], account_map["student3"], "Đang học", 2),
        ("Phạm Đức Anh", "2012-09-15", "Nam", "0911000004", "student4@gmail.com", class_map["M7A"], account_map["student4"], "Đang học", 2),
        ("Đỗ Khánh Linh", "2012-12-20", "Nữ", "0911000005", "student5@gmail.com", class_map["M7A"], account_map["student5"], "Đang học", 2),
        ("Hoàng Minh Quân", "2011-06-30", "Nam", "0911000006", "student6@gmail.com", class_map["M8A"], account_map["student6"], "Đang học", 3),
        ("Vũ Hà My", "2010-08-19", "Nữ", "0911000007", "student7@gmail.com", class_map["M9A"], account_map["student7"], "Đang học", 4),
        ("Bùi Nhật Nam", "2013-10-01", "Nam", "0911000008", "student8@gmail.com", class_map["M6A"], account_map["student8"], "Đã nghỉ", 1),
        ("Mai Phương Linh", "2013-07-07", "Nữ", "0911000009", "student9@gmail.com", None, account_map["student9"], "Đang học", 1),
    ]
    for student in students:
        cursor.execute("""
            INSERT INTO student
            (student_name, dob, gender, phone_number, email, class_id,
             student_acc, student_status, student_level_rank)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, student)

    cursor.execute("SELECT student_id, student_acc FROM student")
    for r in cursor.fetchall():
        if r.student_acc:
            cursor.execute("UPDATE account SET assigned=? WHERE account_id=?", (r.student_id, r.student_acc))

    cursor.execute("""
        UPDATE clazz
        SET number_of_student = (
            SELECT COUNT(*)
            FROM student
            WHERE student.class_id = clazz.class_id
              AND student.student_status=N'Đang học'
        )
    """)

    # =========================
    # 7. SALARY RATE
    # đủ mọi bậc và số lượng học sinh hiện tại
    # =========================
    salary_rates = [
        (1, 1, 2, 150000), (1, 3, 5, 180000), (1, 6, 20, 220000),
        (2, 1, 2, 180000), (2, 3, 5, 220000), (2, 6, 20, 260000),
        (3, 1, 2, 250000), (3, 3, 5, 300000), (3, 6, 20, 350000),
        (4, 1, 2, 280000), (4, 3, 5, 320000), (4, 6, 20, 380000),
    ]
    cursor.executemany("""
        INSERT INTO salary_rate(class_level_rank, min_students, max_students, salary_per_session, is_active)
        VALUES (?, ?, ?, ?, 1)
    """, salary_rates)

    # =========================
    # 8. FIXED CLASS SCHEDULE
    # Có lịch trong tuần hiện tại 26/06/2026 để teacher_class hiện được nút điểm danh.
    # day_of_week: 1=Thứ 2 ... 7=Chủ nhật
    # =========================
    fixed_schedules = [
        ("M6A", "Nguyễn Văn An", 1, "18:00:00", "19:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("M6A", "Nguyễn Văn An", 4, "18:00:00", "19:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("M7A", "Trần Minh Đức", 2, "19:00:00", "20:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("M7A", "Trần Minh Đức", 5, "19:00:00", "20:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("M8A", "Lê Thu Hà", 3, "18:00:00", "19:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("M8A", "Lê Thu Hà", 6, "08:00:00", "09:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("M9A", "Phạm Quốc Bảo", 7, "09:00:00", "10:30:00", "2025-09-01", "2026-06-30", "Đang áp dụng"),
        ("OLD", "Nguyễn Văn An", 3, "17:00:00", "18:30:00", "2025-09-01", "2026-01-31", "Đã kết thúc"),
    ]
    for class_name, teacher_name, day_of_week, start_time, end_time, start_date, end_date, status in fixed_schedules:
        cursor.execute("""
            INSERT INTO fixed_class_schedule
            (class_id, teacher_id, study_year, day_of_week, start_time, end_time,
             start_date, end_date, schedule_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            class_map[class_name], teacher_map[teacher_name], STUDY_YEAR,
            day_of_week, start_time, end_time, start_date, end_date, status
        ))

    cursor.execute("SELECT fixed_schedule_id, class_id, day_of_week FROM fixed_class_schedule")
    fixed_map = {(r.class_id, r.day_of_week): r.fixed_schedule_id for r in cursor.fetchall()}

    # =========================
    # 9. TEMP SCHEDULE
    # đủ Nghỉ, Lịch bù, Đổi giờ, Dạy thay
    # =========================
    temp_schedules = [
        # Nghỉ buổi cố định M6A ngày 15/06
        (fixed_map[(class_map["M6A"], 1)], class_map["M6A"], teacher_map["Nguyễn Văn An"], "2026-06-15", None, None, "Nghỉ", "Giáo viên xin nghỉ"),
        # Lịch bù cho M6A
        (None, class_map["M6A"], teacher_map["Nguyễn Văn An"], "2026-06-17", "18:00:00", "19:30:00", "Lịch bù", "Bù cho buổi nghỉ 15/06"),
        # Đổi giờ M7A ngày thứ 3
        (fixed_map[(class_map["M7A"], 2)], class_map["M7A"], teacher_map["Trần Minh Đức"], "2026-06-16", "20:00:00", "21:30:00", "Đổi giờ", "Đổi giờ do phòng học bận"),
        # Dạy thay M8A
        (fixed_map[(class_map["M8A"], 3)], class_map["M8A"], teacher_map["Phạm Quốc Bảo"], "2026-06-18", "18:00:00", "19:30:00", "Dạy thay", "Thầy Bảo dạy thay cô Hà"),
        # Lịch dạy thêm hôm nay để test teacher_class của teacher1
        (None, class_map["M6A"], teacher_map["Nguyễn Văn An"], "2026-06-26", "17:00:00", "18:00:00", "Lịch bù", "Buổi test hôm nay"),
    ]
    for row in temp_schedules:
        cursor.execute("""
            INSERT INTO temp_class_schedule
            (fixed_schedule_id, class_id, teacher_id, schedule_date, start_time, end_time, schedule_type, reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, row)

    # =========================
    # 10. SCHEDULE REQUEST / QUEST
    # open_until không NULL cho các trạng thái đang xử lý.
    # =========================
    requests = [
        # Admin có thể ấn mở quest hoặc duyệt nghỉ
        (fixed_map[(class_map["M6A"], 1)], class_map["M6A"], teacher_map["Nguyễn Văn An"], None,
         "2026-06-29", "18:00:00", "19:30:00", "Thầy An xin nghỉ, chờ admin xử lý", "Chờ duyệt", "2026-06-28"),
        # Teacher khác có thể nhận quest vì open_until >= hiện tại
        (fixed_map[(class_map["M7A"], 5)], class_map["M7A"], teacher_map["Trần Minh Đức"], None,
         "2026-06-26", "19:00:00", "20:30:00", "Thầy Đức xin mở quest tìm giáo viên dạy thay", "Đã mở quest", "2026-06-28"),
        # Admin có thể duyệt dạy thay hoặc từ chối dạy thay
        (fixed_map[(class_map["M8A"], 3)], class_map["M8A"], teacher_map["Lê Thu Hà"], teacher_map["Phạm Quốc Bảo"],
         "2026-06-24", "18:00:00", "19:30:00", "Cô Hà nghỉ, thầy Bảo đã nhận dạy thay", "Đã nhận dạy thay", "2026-06-28"),
        # Lịch sử đã duyệt dạy thay
        (fixed_map[(class_map["M8A"], 3)], class_map["M8A"], teacher_map["Lê Thu Hà"], teacher_map["Phạm Quốc Bảo"],
         "2026-06-18", "18:00:00", "19:30:00", "Đã duyệt dạy thay mẫu", "Đã duyệt dạy thay", "2026-06-17"),
        # Lịch sử đã duyệt nghỉ
        (fixed_map[(class_map["M6A"], 1)], class_map["M6A"], teacher_map["Nguyễn Văn An"], None,
         "2026-06-15", "18:00:00", "19:30:00", "Đã duyệt nghỉ và có lịch bù", "Đã duyệt nghỉ", "2026-06-14"),
        # Lịch sử từ chối
        (fixed_map[(class_map["M9A"], 7)], class_map["M9A"], teacher_map["Phạm Quốc Bảo"], None,
         "2026-06-21", "09:00:00", "10:30:00", "Đơn mẫu đã từ chối", "Từ chối", "2026-06-20"),
    ]
    for row in requests:
        cursor.execute("""
            INSERT INTO schedule_request
            (fixed_schedule_id, class_id, absent_teacher_id, substitute_teacher_id,
             request_date, start_time, end_time, reason, request_status, open_until)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, row)

    # =========================
    # 11. ATTENDANCE + STUDENT_RESULT + CLASS_SESSION
    # Bảo đảm grade = correct_items / total_homework_items * 10.
    # Có cả Đã chấm và Chưa có điểm để test missing_weeks.
    # =========================
    cursor.execute("SELECT student_id, student_name, class_id, student_status FROM student")
    students_raw = cursor.fetchall()

    cursor.execute("SELECT class_id, class_name, class_level_rank FROM clazz")
    class_info = {r.class_id: (r.class_name, r.class_level_rank) for r in cursor.fetchall()}

    study_sessions = [
        # class_name, teacher_name, study_date, start_time, end_time, finalized
        ("M6A", "Nguyễn Văn An", "2026-06-01", "18:00:00", "19:30:00", 1),
        ("M6A", "Nguyễn Văn An", "2026-06-08", "18:00:00", "19:30:00", 1),
        ("M6A", "Nguyễn Văn An", "2026-06-17", "18:00:00", "19:30:00", 1),
        ("M6A", "Nguyễn Văn An", "2026-06-26", "17:00:00", "18:00:00", 0),

        ("M7A", "Trần Minh Đức", "2026-06-02", "19:00:00", "20:30:00", 1),
        ("M7A", "Trần Minh Đức", "2026-06-09", "19:00:00", "20:30:00", 1),
        ("M7A", "Trần Minh Đức", "2026-06-16", "20:00:00", "21:30:00", 1),
        ("M7A", "Trần Minh Đức", "2026-06-26", "19:00:00", "20:30:00", 0),

        ("M8A", "Lê Thu Hà", "2026-06-03", "18:00:00", "19:30:00", 1),
        ("M8A", "Phạm Quốc Bảo", "2026-06-18", "18:00:00", "19:30:00", 1),
        ("M9A", "Phạm Quốc Bảo", "2026-06-07", "09:00:00", "10:30:00", 1),
    ]

    # map salary theo bậc và số học sinh có mặt
    def salary_for(class_level_rank, attended_count):
        if class_level_rank == 1:
            return 150000 if attended_count <= 2 else 180000
        if class_level_rank == 2:
            return 180000 if attended_count <= 2 else 220000
        if class_level_rank == 3:
            return 250000 if attended_count <= 2 else 300000
        return 280000 if attended_count <= 2 else 320000

    for class_name, teacher_name, study_date, start_time, end_time, finalized in study_sessions:
        class_id = class_map[class_name]
        teacher_id = teacher_map[teacher_name]
        study_week = week_of(study_date)
        active_students = [s for s in students_raw if s.class_id == class_id and s.student_status == "Đang học"]

        attended_count = 0
        for idx, s in enumerate(active_students):
            attended = 0 if (idx == len(active_students) - 1 and study_week % 2 == 0) else 1
            if attended:
                attended_count += 1

            total = 10
            submitted = 9 if attended else 6
            correct = max(0, submitted - (idx % 3))
            grade = grade_from(correct, total)

            # riêng buổi hôm nay tạo record Chưa có điểm để test teacher_fill_result
            is_ungraded_today = study_date == "2026-06-26"

            cursor.execute("""
                INSERT INTO attendance
                (student_id, class_id, study_week, study_year, attended, study_date)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (s.student_id, class_id, study_week, STUDY_YEAR, attended, study_date))

            if is_ungraded_today:
                cursor.execute("""
                    INSERT INTO student_result
                    (student_id, class_id, class_name, study_week, study_year, study_date, result_status)
                    VALUES (?, ?, ?, ?, ?, ?, N'Chưa có điểm')
                """, (s.student_id, class_id, class_info[class_id][0], study_week, STUDY_YEAR, study_date))
            else:
                cursor.execute("""
                    INSERT INTO student_result
                    (student_id, class_id, class_name, study_week, study_year,
                     grade, feedback, result_status, total_homework_items, lesson_name,
                     submitted_items, correct_items, wrong_exercises, missing_exercises, study_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, N'Đã chấm', ?, ?, ?, ?, ?, ?, ?)
                """, (
                    s.student_id,
                    class_id,
                    class_info[class_id][0],
                    study_week,
                    STUDY_YEAR,
                    grade,
                    "Học sinh tiếp thu tốt. Cần duy trì việc làm bài đều đặn.",
                    total,
                    "Bài học tuần " + str(study_week),
                    submitted,
                    correct,
                    "Bài 3, Bài 7" if correct < 8 else "",
                    "Bài 10" if not attended else "",
                    study_date,
                ))

        level_rank = class_info[class_id][1]
        salary_amount = salary_for(level_rank, attended_count)
        cursor.execute("""
            INSERT INTO class_session
            (class_id, teacher_id, study_date, study_week, study_year,
             start_time, end_time, salary_amount, salary_finalized)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            class_id,
            teacher_id,
            study_date,
            study_week,
            STUDY_YEAR,
            start_time,
            end_time,
            salary_amount,
            finalized,
        ))

    conn.commit()
    print("Init data thành công. Tài khoản test: admin1/123, teacher1-5/123, student1-10/123")

except Exception as e:
    conn.rollback()
    print("Init data lỗi:", e)
    raise

finally:
    conn.close()

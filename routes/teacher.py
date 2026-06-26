from flask import Blueprint, render_template,request,flash,redirect,url_for,session
from database.db_connection import get_db,get_study_year,get_study_year_info,get_study_week_by_date
import calendar
from datetime import datetime,date,timedelta
from routes.auth import role_required
from routes.utils import to_date,level_name,parse_time,ensure_class_study_records,ensure_session_records,backfill_teacher_sessions

teacher=Blueprint("teacher",__name__)

def can_update_attendance(study_date,end_time):
    now=datetime.now()
    end_dt=datetime.combine(study_date,end_time)
    return now <= end_dt
def update_session_salary(cursor,class_id,teacher_id,study_week,study_year,study_date,start_time,end_time):
    if hasattr(study_date, "strftime"):
        study_date = study_date.strftime("%Y-%m-%d")
    if hasattr(start_time, "strftime"):
        start_time = start_time.strftime("%H:%M:%S")
    if hasattr(end_time, "strftime"):
        end_time = end_time.strftime("%H:%M:%S")
    now_time = datetime.now().strftime("%H:%M:%S")
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE class_id=? AND study_week=? AND study_year=? AND study_date=? AND attended=1",(class_id,study_week,study_year,study_date))
    attended_count=cursor.fetchone()[0]
    cursor.execute("SELECT class_level_rank FROM clazz WHERE class_id=?",(class_id,))
    clazz=cursor.fetchone()
    if not clazz:
        return
    cursor.execute("SELECT TOP 1 salary_per_session FROM salary_rate WHERE class_level_rank=? AND ? BETWEEN min_students AND max_students AND is_active=1 ORDER BY salary_per_session DESC",(clazz.class_level_rank,attended_count))
    rate=cursor.fetchone()
    salary_amount=rate.salary_per_session if rate else 0
    cursor.execute("UPDATE class_session SET salary_amount=?,salary_finalized=CASE WHEN ? > end_time THEN 1 ELSE salary_finalized END WHERE class_id=? AND teacher_id=? AND study_date=? AND start_time=? AND end_time=?",(salary_amount,now_time,class_id,teacher_id,study_date,start_time,end_time))

def can_teacher_teach_this_session(cursor,teacher_id,class_id,study_date,start_time,end_time):
    study_date_obj = to_date(study_date)
    study_date_str = study_date_obj.strftime("%Y-%m-%d")
    weekday = study_date_obj.weekday() + 1

    start_time_obj = parse_time(start_time)
    end_time_obj = parse_time(end_time)

    start_time_str = start_time_obj.strftime("%H:%M:%S")
    end_time_str = end_time_obj.strftime("%H:%M:%S")

    cursor.execute("""
        SELECT 1
        FROM fixed_class_schedule f
        WHERE f.teacher_id=?
        AND f.class_id=?
        AND f.day_of_week=?
        AND f.schedule_status=N'Đang áp dụng'
        AND (f.start_date IS NULL OR f.start_date <= ?)
        AND (f.end_date IS NULL OR f.end_date >= ?)
        AND CONVERT(VARCHAR(8), f.start_time, 108)=?
        AND CONVERT(VARCHAR(8), f.end_time, 108)=?
        AND NOT EXISTS (
            SELECT 1
            FROM temp_class_schedule t
            WHERE t.fixed_schedule_id=f.fixed_schedule_id
            AND t.schedule_date=?
            AND t.schedule_type IN (N'Nghỉ', N'Đổi giờ', N'Dạy thay')
        )
    """, (
        teacher_id,
        class_id,
        weekday,
        study_date_str,
        study_date_str,
        start_time_str,
        end_time_str,
        study_date_str
    ))

    if cursor.fetchone():
        return True

    cursor.execute("""
        SELECT 1
        FROM temp_class_schedule
        WHERE teacher_id=?
        AND class_id=?
        AND schedule_date=?
        AND schedule_type<>N'Nghỉ'
        AND CONVERT(VARCHAR(8), start_time, 108)=?
        AND CONVERT(VARCHAR(8), end_time, 108)=?
    """, (
        teacher_id,
        class_id,
        study_date_str,
        start_time_str,
        end_time_str
    ))

    if cursor.fetchone():
        return True

    return False
def can_teacher_access_session_result(cursor, teacher_id, class_id, study_date):
    study_date_obj = to_date(study_date)
    study_date_str = study_date_obj.strftime("%Y-%m-%d")
    cursor.execute("""
        SELECT 1
        FROM clazz
        WHERE class_id=? AND teacher_id=?
    """, (class_id, teacher_id))
    if cursor.fetchone():
        return True
    cursor.execute("""
        SELECT 1
        FROM class_session
        WHERE class_id=?
          AND teacher_id=?
          AND study_date=?
    """, (class_id, teacher_id, study_date_str))
    if cursor.fetchone():
        return True
    return False
def can_teacher_access_class_result(cursor,teacher_id,class_id,study_date=None):
    cursor.execute("SELECT 1 FROM clazz WHERE class_id=? AND teacher_id=?",(class_id,teacher_id))
    if cursor.fetchone():
        return True
    if study_date:
        cursor.execute("SELECT 1 FROM temp_class_schedule WHERE class_id=? AND teacher_id=? AND schedule_date=? AND schedule_type<>N'Nghỉ'",(class_id,teacher_id,study_date))
        if cursor.fetchone():
            return True
    return False
@teacher.route("/teacher")
@role_required("teacher")
def teacher_page():
    conn=get_db()
    cursor=conn.cursor()
    post_list=[]
    cursor.execute("SELECT * from admin_post ORDER BY pinned DESC, post_time DESC")
    posts=cursor.fetchall()
    for p in posts:
        post_list.append({
            "post_id": p[0],
            "post_time":p[1],
            "title": p[2],
            "content": p[3],
            "pinned": p[4]
        })
    conn.close()
    return render_template("teacher.html",posts=post_list)

@teacher.route("/teacher_info")
@role_required("teacher")
def teacher_info_page():
    teacher_id=session["teacher_id"]
    today=date.today()
    month=request.args.get("month",type=int,default=today.month)
    year=request.args.get("year",type=int,default=today.year)

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("""
        SELECT teacher_id,teacher_name,dob,gender,phone_number,email,
            start_year,teacher_acc,teacher_status,teacher_level_rank
        FROM teacher
        WHERE teacher_id=?
    """, (teacher_id,))
    t=cursor.fetchone()

    start_year = t[6]
    teaching_year = datetime.now().year - start_year if start_year else None

    teacher = {
        "teacher_id": t[0],
        "teacher_name": t[1],
        "dob": t[2],
        "gender": t[3],
        "phone_number": t[4],
        "email": t[5],
        "start_year": start_year,
        "teaching_year": teaching_year,
        "teacher_acc": t[7],
        "teacher_status": t[8],
        "teacher_level_rank": t[9],
        "teacher_level_name": level_name(t[9])
    }

    cursor.execute("UPDATE class_session SET salary_finalized=1 WHERE teacher_id=? AND salary_finalized=0 AND ((study_date < CAST(GETDATE() AS DATE)) OR (study_date = CAST(GETDATE() AS DATE) AND end_time < CAST(GETDATE() AS TIME)))",(teacher_id,))
    conn.commit()
    cursor.execute("SELECT cs.session_id,cs.study_date,c.class_name,cs.start_time,cs.end_time,COUNT(a.student_id) AS total_students,SUM(CASE WHEN a.attended=1 THEN 1 ELSE 0 END) AS attended_students,ISNULL(cs.salary_amount,0) AS salary_amount,cs.salary_finalized FROM class_session cs JOIN clazz c ON cs.class_id=c.class_id LEFT JOIN attendance a ON cs.class_id=a.class_id AND cs.study_week=a.study_week AND cs.study_year=a.study_year AND cs.study_date=a.study_date WHERE cs.teacher_id=? AND MONTH(cs.study_date)=? AND YEAR(cs.study_date)=? GROUP BY cs.session_id,cs.study_date,c.class_name,cs.start_time,cs.end_time,cs.salary_amount,cs.salary_finalized ORDER BY cs.study_date,cs.start_time",(teacher_id,month,year))
    salary_rows=cursor.fetchall()

    total_salary=sum([r.salary_amount or 0 for r in salary_rows])

    conn.close()

    return render_template("teacher_info.html",t=teacher,salary_rows=salary_rows,total_salary=total_salary,month=month,year=year)

@teacher.route("/edit_teacher_info")
@role_required("teacher")
def edit_teacher_info_page():
    teacher_id=session["teacher_id"]
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT dob,gender,phone_number,email FROM teacher WHERE teacher_id=?",(teacher_id,))
    teacher=cursor.fetchone()
    t={
        "dob":teacher[0],
        "gender":teacher[1],
        "phone_number":teacher[2],
        "email":teacher[3]
    }
    conn.close()
    return render_template("edit_teacher_info.html",t=teacher)

@teacher.route("/edit_teacher_info", methods=["POST"])
@role_required("teacher")
def edit_teacher_info():
    dob=request.form.get("dob")
    gender=request.form.get("gender")
    phone_number=request.form.get("phone_number")
    email=request.form.get("email")
    teacher_id=session["teacher_id"]

    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT * FROM teacher WHERE teacher_id=?",(teacher_id,))
    t=cursor.fetchone()
    if not t:
        flash("Giáo viên không tồn tại","error")
        conn.close()
        return redirect(url_for("teacher.edit_teacher_info_page"))

    cursor.execute("UPDATE teacher SET dob=?,gender=?,phone_number=?,email=? WHERE teacher_id=?",(dob,gender,phone_number,email,teacher_id))
    conn.commit()
    conn.close()
    flash("Cập nhật thành công","success")
    return redirect(url_for("teacher.teacher_info_page"))

@teacher.route("/teacher_calendar")
@role_required("teacher")
def teacher_calendar_page():
    today=datetime.today()
    month=int(request.args.get("month", today.month))
    year=int(request.args.get("year", today.year))
    study_year=get_study_year()
    study_info=get_study_year_info()
    study_start=datetime(study_info["start_year"],study_info["start_month"],study_info["start_day"])
    study_end=datetime(study_info["end_year"],study_info["end_month"],study_info["end_day"])
    prev_month=12 if month==1 else month-1
    prev_year=year-1 if month==1 else year
    next_month=1 if month==12 else month+1
    next_year=year+1 if month==12 else year
    cal=calendar.Calendar(firstweekday=0)
    month_days=cal.monthdayscalendar(year, month)
    teach_cal={
        "month_days":month_days,
        "month_name":f"Tháng {month}/{year}",
        "study_year":f"{study_info['start_year']}-{study_info['end_year']}"
    }
    today_day=today.day if month==today.month and year==today.year else -1
    teacher_id=session["teacher_id"]
    schedule_by_date={}
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT f.fixed_schedule_id,c.class_id,c.class_name,c.number_of_student,f.day_of_week,f.start_time,f.end_time,f.start_date,f.end_date FROM fixed_class_schedule f JOIN clazz c ON f.class_id=c.class_id WHERE f.teacher_id=? AND f.study_year=? AND f.schedule_status=N'Đang áp dụng'",(teacher_id,study_year))
    fixed_schedules=cursor.fetchall()
    days_in_month=calendar.monthrange(year,month)[1]
    for day in range(1,days_in_month+1):
        current=datetime(year,month,day)
        if current<study_start or current>study_end:
            continue
        weekday=current.weekday()+1
        date_key=current.strftime("%Y-%m-%d")
        for s in fixed_schedules:
            schedule_start=to_date(s.start_date) if s.start_date else study_start.date()
            schedule_end=to_date(s.end_date) if s.end_date else study_end.date()

            if current.date()<schedule_start or current.date()>schedule_end:
                continue
            if weekday==s.day_of_week:
                if date_key not in schedule_by_date:
                    schedule_by_date[date_key]=[]
                cursor.execute("SELECT TOP 1 request_status FROM schedule_request WHERE fixed_schedule_id=? AND request_date=? AND absent_teacher_id=?",(s.fixed_schedule_id, date_key, teacher_id))
                req = cursor.fetchone()
                absence_status = req.request_status if req else None
                schedule_by_date[date_key].append({
                    "class_id": s.class_id,
                    "teacher_id": teacher_id,
                    "class_name": s.class_name,
                    "number_of_student": s.number_of_student,
                    "start_time": str(s.start_time)[:5],
                    "end_time": str(s.end_time)[:5],
                    "fixed_schedule_id": s.fixed_schedule_id,
                    "type": "Cố định",
                    "absence_status": absence_status
                })
                
    cursor.execute("SELECT t.fixed_schedule_id,t.class_id,c.class_name,c.number_of_student,t.schedule_date,t.start_time,t.end_time,t.schedule_type FROM temp_class_schedule t JOIN clazz c ON t.class_id=c.class_id WHERE t.teacher_id=? AND YEAR(t.schedule_date)=? AND MONTH(t.schedule_date)=?",(teacher_id,year,month))
    temp_schedules=cursor.fetchall()
    for t in temp_schedules:
        date_key = to_date(t.schedule_date).strftime("%Y-%m-%d")
        schedule_type = t.schedule_type.strip()

        if schedule_type in ['Nghỉ', 'Đổi giờ']:
            if date_key in schedule_by_date:
                schedule_by_date[date_key] = [
                    s for s in schedule_by_date[date_key]
                    if s["fixed_schedule_id"] != t.fixed_schedule_id
                ]
                if not schedule_by_date[date_key]:
                    del schedule_by_date[date_key]

        if schedule_type != 'Nghỉ':
            if date_key not in schedule_by_date:
                schedule_by_date[date_key] = []

            schedule_by_date[date_key].append({
                "class_id": t.class_id,
                "teacher_id": teacher_id,
                "class_name": t.class_name,
                "number_of_student": t.number_of_student,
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
    conn.commit()
    conn.close()
    return render_template("teacher_calendar.html",teach_cal=teach_cal,today=today_day,prev_month=prev_month,prev_year=prev_year,next_month=next_month,next_year=next_year,schedule_by_date=schedule_by_date,month=month,year=year)

@teacher.route("/teacher_class")
@role_required("teacher")
def teacher_class_page():
    teacher_id=session["teacher_id"]
    study_year=get_study_year()
    today=datetime.today()
    today_date=today.strftime("%Y-%m-%d")
    today_weekday=today.weekday()+1

    conn=get_db()
    cursor=conn.cursor()

    class_list=[]

    cursor.execute("SELECT c.class_id,c.class_name,c.number_of_student,c.material_link,c.class_level_rank,f.fixed_schedule_id,f.day_of_week,f.start_time,f.end_time FROM fixed_class_schedule f JOIN clazz c ON f.class_id=c.class_id WHERE f.teacher_id=? AND f.study_year=? AND f.schedule_status=N'Đang áp dụng' AND c.class_status=N'Đang diễn ra' AND f.day_of_week=? AND ? BETWEEN ISNULL(f.start_date, '1900-01-01') AND ISNULL(f.end_date, '9999-12-31') AND NOT EXISTS (SELECT 1 FROM temp_class_schedule t WHERE t.fixed_schedule_id=f.fixed_schedule_id AND t.schedule_date=? AND t.schedule_type IN (N'Nghỉ',N'Đổi giờ',N'Dạy thay'))",(teacher_id,study_year,today_weekday,today_date,today_date))
    fixed_rows=cursor.fetchall()

    for r in fixed_rows:
        class_list.append({
            "class_id":r.class_id,
            "class_name":r.class_name,
            "number_of_student":r.number_of_student,
            "material_link":r.material_link,
            "class_level_rank":r.class_level_rank,
            "class_level_name":level_name(r.class_level_rank),
            "fixed_schedule_id":r.fixed_schedule_id,
            "temp_schedule_id":None,
            "schedule_type":"Cố định",
            "study_date":today_date,
            "start_time":str(r.start_time)[:5],
            "end_time":str(r.end_time)[:5]
        })

    cursor.execute("SELECT t.temp_schedule_id,t.fixed_schedule_id,c.class_id,c.class_name,c.number_of_student,c.material_link,c.class_level_rank,t.schedule_type,t.schedule_date,t.start_time,t.end_time FROM temp_class_schedule t JOIN clazz c ON t.class_id=c.class_id WHERE t.teacher_id=? AND t.schedule_date=? AND t.schedule_type<>N'Nghỉ' AND c.class_status=N'Đang diễn ra'",(teacher_id,today_date))
    temp_rows=cursor.fetchall()

    for r in temp_rows:
        class_list.append({
            "class_id":r.class_id,
            "class_name":r.class_name,
            "number_of_student":r.number_of_student,
            "material_link":r.material_link,
            "class_level_rank":r.class_level_rank,
            "class_level_name":level_name(r.class_level_rank),
            "fixed_schedule_id":r.fixed_schedule_id,
            "temp_schedule_id":r.temp_schedule_id,
            "schedule_type":r.schedule_type,
            "study_date": to_date(r.schedule_date).strftime("%Y-%m-%d"),
            "start_time":str(r.start_time)[:5],
            "end_time":str(r.end_time)[:5]
        })

    class_list=sorted(class_list,key=lambda x:x["start_time"])
    cursor.execute("""
        SELECT class_id, class_name, number_of_student, class_level_rank, material_link
        FROM clazz
        WHERE teacher_id=?
        AND class_status=N'Đang diễn ra'
        ORDER BY class_level_rank, class_name
    """, (teacher_id,))
    my_classes_raw = cursor.fetchall()

    my_classes = []
    for c in my_classes_raw:
        my_classes.append({
            "class_id": c.class_id,
            "class_name": c.class_name,
            "number_of_student": c.number_of_student,
            "class_level_rank": c.class_level_rank,
            "material_link": c.material_link
        })
    backfill_teacher_sessions(cursor, teacher_id)
    conn.commit()
    conn.close()
    return render_template("teacher_class.html",class_list=class_list,my_classes=my_classes,today=today)

@teacher.route("/teacher_class_info/<int:class_id>")
@role_required("teacher")
def teacher_class_info_page(class_id):
    teacher_id=session["teacher_id"]
    study_year=get_study_year()

    conn=get_db()
    cursor=conn.cursor()
    backfill_teacher_sessions(cursor, teacher_id)
    conn.commit()

    cursor.execute("SELECT class_id,class_name,number_of_student,class_status,class_level_rank FROM clazz WHERE class_id=? AND teacher_id=?",(class_id,teacher_id))
    c=cursor.fetchone()

    if not c:
        flash("Không tìm thấy lớp hoặc bạn không phụ trách lớp này","error")
        conn.close()
        return redirect(url_for("teacher.teacher_class_page"))

    class_info={
        "class_id":c.class_id,
        "class_name":c.class_name,
        "number_of_student":c.number_of_student,
        "class_status":c.class_status,
        "class_level_rank":c.class_level_rank,
        "class_level_name":level_name(c.class_level_rank)
    }

    cursor.execute("SELECT DISTINCT study_week,study_date FROM student_result WHERE class_id=? AND study_year=? ORDER BY study_week,study_date",(class_id,study_year))
    weeks=cursor.fetchall()

    cursor.execute("SELECT s.student_id,s.student_name,AVG(CASE WHEN r.result_status=N'Đã chấm' THEN r.grade END) AS avg_grade FROM student s LEFT JOIN student_result r ON s.student_id=r.student_id AND r.class_id=? AND r.study_year=? WHERE s.class_id=? GROUP BY s.student_id,s.student_name",(class_id,study_year,class_id))
    students=cursor.fetchall()

    conn.close()
    return render_template("teacher_class_info.html",class_info=class_info,weeks=weeks,students=students,study_year=study_year)

@teacher.route("/teacher_class_week_info/<int:class_id>/<int:study_week>/<study_date>")
@role_required("teacher")
def teacher_class_week_info_page(class_id,study_week,study_date):
    teacher_id=session["teacher_id"]
    study_year=get_study_year()

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT class_id,class_name FROM clazz WHERE class_id=?",(class_id,))
    c=cursor.fetchone()

    if not c or not can_teacher_access_session_result(cursor, teacher_id, class_id, study_date):
        flash("Bạn không có quyền xem bảng điểm buổi học này","warning")
        conn.close()
        return redirect(url_for("teacher.teacher_class_page"))

    cursor.execute("""
        SELECT
            s.student_id,
            s.student_name,
            r.study_date,
            r.lesson_name,
            r.total_homework_items,
            r.submitted_items,
            r.correct_items,
            r.wrong_exercises,
            r.missing_exercises,
            r.grade,
            r.feedback,
            r.result_status,
            a.attended
        FROM student s
        LEFT JOIN student_result r
            ON s.student_id=r.student_id
            AND r.class_id=?
            AND r.study_week=?
            AND r.study_year=?
            AND r.study_date=?
        LEFT JOIN attendance a
            ON a.student_id=s.student_id
            AND a.class_id=?
            AND a.study_week=?
            AND a.study_year=?
            AND a.study_date=?
        WHERE s.class_id=?
        ORDER BY s.student_id
    """, (
        class_id, study_week, study_year, study_date,
        class_id, study_week, study_year, study_date,
        class_id
    ))
    results = cursor.fetchall()

    conn.close()
    return render_template("teacher_class_week_info.html",c=c,results=results,study_week=study_week,study_year=study_year,study_date=study_date)

@teacher.route("/teacher_fill_result/<int:class_id>")
@role_required("teacher")
def teacher_fill_result_page(class_id):
    teacher_id=session["teacher_id"]
    study_year=get_study_year()

    conn=get_db()
    cursor=conn.cursor()
    backfill_teacher_sessions(cursor, teacher_id)
    conn.commit()

    cursor.execute("SELECT class_id,class_name FROM clazz WHERE class_id=?",(class_id,))
    c=cursor.fetchone()

    if not c:
        flash("Không tìm thấy lớp","error")
        conn.close()
        return redirect(url_for("teacher.teacher_class_page"))

    cursor.execute("""
        SELECT DISTINCT
            sr.study_week,
            sr.study_date
        FROM student_result sr
        WHERE sr.class_id=?
        AND sr.study_year=?
        AND (
                EXISTS (
                    SELECT 1
                    FROM clazz c
                    WHERE c.class_id=sr.class_id
                    AND c.teacher_id=?
                )
                OR EXISTS (
                    SELECT 1
                    FROM class_session cs
                    WHERE cs.class_id=sr.class_id
                    AND cs.teacher_id=?
                    AND cs.study_date=sr.study_date
                )
        )
        ORDER BY sr.study_week, sr.study_date
    """, (class_id, study_year, teacher_id, teacher_id))
    weeks=cursor.fetchall()
    if not weeks:
        conn.close()
        flash("Chưa có buổi học nào được điểm danh nên chưa thể nhập điểm","warning")
        return redirect(url_for("teacher.teacher_class_page"))
    cursor.execute("""
        SELECT DISTINCT
            sr.study_week,
            sr.study_date
        FROM student_result sr
        WHERE sr.class_id=?
        AND sr.study_year=?
        AND sr.result_status=N'Chưa có điểm'
        AND (
                EXISTS (
                    SELECT 1
                    FROM clazz c
                    WHERE c.class_id=sr.class_id
                    AND c.teacher_id=?
                )
                OR EXISTS (
                    SELECT 1
                    FROM class_session cs
                    WHERE cs.class_id=sr.class_id
                    AND cs.teacher_id=?
                    AND cs.study_date=sr.study_date
                )
        )
        ORDER BY sr.study_week, sr.study_date
    """, (class_id, study_year, teacher_id, teacher_id))

    missing_weeks=cursor.fetchall()

    selected_week=request.args.get("study_week")
    selected_date=request.args.get("study_date")

    if selected_week and selected_date:
        selected_week=int(selected_week)
        selected_date=selected_date
    elif missing_weeks:
        selected_week=missing_weeks[0].study_week
        selected_date=missing_weeks[0].study_date
    elif weeks:
        selected_week=weeks[-1].study_week
        selected_date=weeks[-1].study_date
    else:
        selected_week=1
        selected_date=""
    if not can_teacher_access_session_result(cursor,teacher_id,class_id,selected_date):
        flash("Bạn không có quyền nhập điểm buổi học này","warning")
        conn.close()
        return redirect(url_for("teacher.teacher_class_page"))

    cursor.execute("SELECT student_id,student_name FROM student WHERE class_id=? AND student_status=N'Đang học' ORDER BY student_id",(class_id,))
    students=cursor.fetchall()

    cursor.execute("SELECT TOP 1 total_homework_items,lesson_name FROM student_result WHERE class_id=? AND study_year=? AND study_week=? AND study_date=?",(class_id,study_year,selected_week,selected_date))
    general=cursor.fetchone()

    cursor.execute("SELECT student_id,total_homework_items,lesson_name,submitted_items,correct_items,wrong_exercises,missing_exercises,grade,feedback FROM student_result WHERE class_id=? AND study_year=? AND study_week=? AND study_date=?",(class_id,study_year,selected_week,selected_date))
    old_results=cursor.fetchall()

    result_map={}
    for r in old_results:
        result_map[r.student_id]={
            "submitted_items":r.submitted_items,
            "correct_items":r.correct_items,
            "wrong_exercises":r.wrong_exercises,
            "missing_exercises":r.missing_exercises,
            "grade":r.grade,
            "feedback":r.feedback
        }

    conn.close()
    return render_template("teacher_fill_result.html",c=c,weeks=weeks,missing_weeks=missing_weeks,students=students,result_map=result_map,general=general,study_year=study_year,selected_week=selected_week,selected_date=selected_date)

@teacher.route("/teacher_fill_result/<int:class_id>", methods=["POST"])
@role_required("teacher")
def teacher_fill_result(class_id):
    teacher_id=session["teacher_id"]
    study_year=get_study_year()
    study_week=int(request.form.get("study_week"))
    study_date=request.form.get("study_date")
    total_homework_items=int(request.form.get("total_homework_items") or 0)
    lesson_name=request.form.get("lesson_name")

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT class_name FROM clazz WHERE class_id=?",(class_id,))
    c=cursor.fetchone()

    if not c or not can_teacher_access_session_result(cursor, teacher_id, class_id, study_date):
        conn.close()
        flash("Bạn không có quyền nhập điểm buổi học này","warning")
        return redirect(url_for("teacher.teacher_class_page"))

    study_date_obj=datetime.strptime(study_date,"%Y-%m-%d").date()

    ensure_class_study_records(cursor,class_id,study_week,study_year,study_date_obj)

    for student_id in request.form.getlist("student_id"):
        submitted_items=request.form.get(f"submitted_items_{student_id}",type=int)
        correct_items=request.form.get(f"correct_items_{student_id}",type=int)
        wrong_exercises=request.form.get(f"wrong_exercises_{student_id}")
        missing_exercises=request.form.get(f"missing_exercises_{student_id}")
        feedback=request.form.get(f"feedback_{student_id}")
        grade=request.form.get(f"grade_{student_id}")

        submitted_items=0 if submitted_items is None else submitted_items
        correct_items=0 if correct_items is None else correct_items

        if grade is None or grade == "":
            grade=round((correct_items/total_homework_items)*10,2) if total_homework_items>0 else None

        has_data = grade is not None or feedback or submitted_items>0 or correct_items>0 or wrong_exercises or missing_exercises or lesson_name or total_homework_items>0
        study_date_str = study_date_obj.strftime("%Y-%m-%d")
        if has_data:
            cursor.execute("MERGE student_result AS target USING (SELECT ? AS student_id, ? AS class_id, ? AS study_week, ? AS study_year, ? AS study_date) AS source ON target.student_id=source.student_id AND target.class_id=source.class_id AND target.study_week=source.study_week AND target.study_year=source.study_year AND target.study_date=source.study_date WHEN MATCHED THEN UPDATE SET class_name=?,total_homework_items=?,lesson_name=?,submitted_items=?,correct_items=?,wrong_exercises=?,missing_exercises=?,grade=?,feedback=?,result_status=N'Đã chấm' WHEN NOT MATCHED THEN INSERT (student_id,class_id,class_name,study_week,study_year,study_date,total_homework_items,lesson_name,submitted_items,correct_items,wrong_exercises,missing_exercises,grade,feedback,result_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,N'Đã chấm');",(student_id,class_id,study_week,study_year,study_date_str,c.class_name,total_homework_items,lesson_name,submitted_items,correct_items,wrong_exercises,missing_exercises,grade,feedback,student_id,class_id,c.class_name,study_week,study_year,study_date_str,total_homework_items,lesson_name,submitted_items,correct_items,wrong_exercises,missing_exercises,grade,feedback))

    conn.commit()
    conn.close()

    flash("Đã lưu điểm và nhận xét","success")
    return redirect(url_for("teacher.teacher_fill_result_page",class_id=class_id,study_week=study_week,study_date=study_date))

@teacher.route("/teacher_request_absence/<int:fixed_schedule_id>/<string:schedule_date>")
@role_required("teacher")
def teacher_request_absence_page(fixed_schedule_id,schedule_date):
    teacher_id=session["teacher_id"]
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT f.fixed_schedule_id,c.class_id,c.class_name,f.start_time,f.end_time FROM fixed_class_schedule f JOIN clazz c ON f.class_id=c.class_id WHERE f.fixed_schedule_id=? AND f.teacher_id=?",(fixed_schedule_id,teacher_id))
    sc=cursor.fetchone()

    if not sc:
        flash("Không tìm thấy lịch dạy","error")
        conn.close()
        return redirect(url_for("teacher.teacher_calendar_page"))

    conn.close()
    return render_template("teacher_request_absence.html",sc=sc,schedule_date=schedule_date)

@teacher.route("/teacher_request_absence/<int:fixed_schedule_id>/<string:schedule_date>",methods=["POST"])
@role_required("teacher")
def teacher_request_absence(fixed_schedule_id,schedule_date):
    teacher_id=session["teacher_id"]
    reason=request.form.get("reason")

    request_date=datetime.strptime(schedule_date,"%Y-%m-%d").date()
    open_until=request_date-timedelta(days=2)

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT class_id,start_time,end_time FROM fixed_class_schedule WHERE fixed_schedule_id=? AND teacher_id=?",(fixed_schedule_id,teacher_id))
    sc=cursor.fetchone()

    if not sc:
        flash("Không tìm thấy lịch dạy","error")
        conn.close()
        return redirect(url_for("teacher.teacher_calendar_page"))

    cursor.execute("INSERT INTO schedule_request(fixed_schedule_id,class_id,absent_teacher_id,request_date,start_time,end_time,reason,open_until,request_status) VALUES (?,?,?,?,?,?,?,?,N'Chờ duyệt')",(fixed_schedule_id,sc.class_id,teacher_id,schedule_date,sc.start_time,sc.end_time,reason,open_until.strftime("%Y-%m-%d")))

    conn.commit()
    conn.close()

    flash("Đã gửi đơn xin nghỉ, chờ admin duyệt","success")
    return redirect(url_for("teacher.teacher_calendar_page"))

@teacher.route("/teacher_open_class")
@role_required("teacher")
def teacher_open_class_page():
    teacher_id=session["teacher_id"]
    today=datetime.today().strftime("%Y-%m-%d")

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT teacher_level_rank FROM teacher WHERE teacher_id=?",(teacher_id,))
    teacher_rank=cursor.fetchone()

    if not teacher_rank:
        flash("Giáo viên không tồn tại","error")
        conn.close()
        return redirect(url_for("teacher.teacher_page"))

    cursor.execute("SELECT r.request_id,r.request_date,r.start_time,r.end_time,r.reason,r.open_until,c.class_id,c.class_name,c.class_level_rank,t.teacher_name FROM schedule_request r JOIN clazz c ON r.class_id=c.class_id JOIN teacher t ON r.absent_teacher_id=t.teacher_id WHERE r.request_status=N'Đã mở quest' AND r.open_until>=? AND r.absent_teacher_id<>? AND c.class_level_rank<=? ORDER BY r.request_date",(today,teacher_id,teacher_rank[0]))
    rows=cursor.fetchall()

    requests=[]
    for r in rows:
        requests.append({
            "request_id":r[0],
            "request_date":r[1],
            "start_time":r[2],
            "end_time":r[3],
            "reason":r[4],
            "open_until":r[5],
            "class_id":r[6],
            "class_name":r[7],
            "class_level_rank":r[8],
            "class_level_name":level_name(r[8]),
            "teacher_name":r[9]
        })

    conn.close()
    return render_template("teacher_open_class.html",requests=requests)

@teacher.route("/teacher_accept_open_class/<int:request_id>",methods=["POST"])
@role_required("teacher")
def teacher_accept_open_class(request_id):
    teacher_id=session["teacher_id"]

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("""
        SELECT r.class_id, c.class_level_rank, t.teacher_level_rank,
            r.request_date, r.start_time, r.end_time
        FROM schedule_request r
        JOIN clazz c ON r.class_id=c.class_id
        JOIN teacher t ON t.teacher_id=?
        WHERE r.request_id=?
        AND r.request_status=N'Đã mở quest'
    """, (teacher_id, request_id))
    row=cursor.fetchone()

    if not row:
        flash("Quest không tồn tại hoặc đã có người nhận","error")
        conn.close()
        return redirect(url_for("teacher.teacher_open_class_page"))

    if row.teacher_level_rank < row.class_level_rank:
        flash("Bạn không đủ bậc để nhận lớp này","warning")
        conn.close()
        return redirect(url_for("teacher.teacher_open_class_page"))

    request_date = row.request_date
    start_time = row.start_time
    end_time = row.end_time
    weekday = to_date(row.request_date).weekday() + 1

    cursor.execute("SELECT 1 FROM fixed_class_schedule WHERE teacher_id=? AND study_year=? AND day_of_week=? AND schedule_status=N'Đang áp dụng' AND ? BETWEEN ISNULL(start_date, '1900-01-01') AND ISNULL(end_date, '9999-12-31') AND NOT (end_time<=? OR start_time>=?)", (teacher_id, get_study_year(), weekday, request_date, start_time, end_time))

    if cursor.fetchone():
        conn.close()
        flash("Bạn đã có lịch cố định trùng giờ với quest này", "warning")
        return redirect(url_for("teacher.teacher_open_class_page"))

    cursor.execute("""
        SELECT 1
        FROM temp_class_schedule
        WHERE teacher_id=?
        AND schedule_date=?
        AND schedule_type<>N'Nghỉ'
        AND NOT (end_time<=? OR start_time>=?)
    """, (teacher_id, request_date, start_time, end_time))

    if cursor.fetchone():
        conn.close()
        flash("Bạn đã có lịch tạm trùng giờ với quest này", "warning")
        return redirect(url_for("teacher.teacher_open_class_page"))
    
    cursor.execute("UPDATE schedule_request SET substitute_teacher_id=?,request_status=N'Đã nhận dạy thay' WHERE request_id=? AND request_status=N'Đã mở quest'",(teacher_id,request_id))

    if cursor.rowcount==0:
        flash("Quest này đã có giáo viên khác nhận","warning")
        conn.close()
        return redirect(url_for("teacher.teacher_open_class_page"))

    conn.commit()
    conn.close()

    flash("Đã nhận dạy thay, chờ admin duyệt","success")
    return redirect(url_for("teacher.teacher_open_class_page"))

@teacher.route("/teacher_attendance/<int:class_id>/<study_date>/<start_time>/<end_time>")
@role_required("teacher")
def teacher_attendance_page(class_id,study_date,start_time,end_time):
    teacher_id=session.get("teacher_id")
    study_year=get_study_year()
    study_date_obj=datetime.strptime(study_date,"%Y-%m-%d").date()
    study_week=get_study_week_by_date(study_date_obj)
    start_time_obj=parse_time(start_time)
    end_time_obj=parse_time(end_time)
    study_date_str = study_date_obj.strftime("%Y-%m-%d")
    conn=get_db()
    cursor=conn.cursor()

    if not can_teacher_teach_this_session(cursor,teacher_id,class_id,study_date_obj,start_time_obj,end_time_obj):
        conn.close()
        flash("Bạn không có quyền điểm danh lớp này","warning")
        return redirect(url_for("teacher.teacher_class_page"))

    ensure_session_records(cursor, class_id, teacher_id, study_date_obj, start_time_obj, end_time_obj)
    if not can_update_attendance(study_date_obj,end_time_obj):
        update_session_salary(cursor,class_id,teacher_id,study_week,study_year,study_date_obj,start_time_obj,end_time_obj)

    conn.commit()

    cursor.execute("SELECT s.student_id,s.student_name,a.attended FROM student s JOIN attendance a ON s.student_id=a.student_id WHERE s.class_id=? AND a.class_id=? AND a.study_week=? AND a.study_year=? AND a.study_date=? ORDER BY s.student_id",(class_id,class_id,study_week,study_year,study_date_str))
    students=cursor.fetchall()

    editable=can_update_attendance(study_date_obj,end_time_obj)

    conn.close()

    return render_template("teacher_attendance.html",students=students,class_id=class_id,study_week=study_week,study_year=study_year,study_date=study_date,start_time=start_time,end_time=end_time,editable=editable)

@teacher.route("/update_attendance",methods=["POST"])
@role_required("teacher")
def update_attendance():
    teacher_id=session.get("teacher_id")
    class_id=request.form.get("class_id",type=int)
    study_week=request.form.get("study_week",type=int)
    study_year=request.form.get("study_year",type=int)
    study_date=request.form.get("study_date")
    start_time=request.form.get("start_time")
    end_time=request.form.get("end_time")

    study_date_obj=datetime.strptime(study_date,"%Y-%m-%d").date()
    start_time_obj=parse_time(start_time)
    end_time_obj=parse_time(end_time)

    if not can_update_attendance(study_date_obj,end_time_obj):
        flash("Đã hết giờ cập nhật điểm danh","warning")
        return redirect(url_for("teacher.teacher_attendance_page",class_id=class_id,study_date=study_date,start_time=start_time,end_time=end_time))

    conn=get_db()
    cursor=conn.cursor()

    if not can_teacher_teach_this_session(cursor,teacher_id,class_id,study_date_obj,start_time_obj,end_time_obj):
        conn.close()
        flash("Bạn không có quyền cập nhật lớp này","warning")
        return redirect(url_for("teacher.teacher_class_page"))

    ensure_session_records(cursor, class_id, teacher_id, study_date_obj, start_time_obj, end_time_obj)
    cursor.execute("SELECT student_id FROM student WHERE class_id=? AND student_status=N'Đang học'",(class_id,))
    students=cursor.fetchall()

    for s in students:
        attended=1 if request.form.get(f"attended_{s.student_id}")=="1" else 0
        cursor.execute("UPDATE attendance SET attended=? WHERE student_id=? AND class_id=? AND study_week=? AND study_year=? AND study_date=?",(attended,s.student_id,class_id,study_week,study_year,study_date))

    update_session_salary(cursor,class_id,teacher_id,study_week,study_year,study_date_obj,start_time_obj,end_time_obj)

    conn.commit()
    conn.close()

    flash("Lưu điểm danh thành công","success")
    return redirect(url_for("teacher.teacher_attendance_page",class_id=class_id,study_date=study_date,start_time=start_time,end_time=end_time))


from flask import Blueprint, render_template,request,flash,redirect,url_for,session
from database.db_connection import get_db,get_study_year,get_current_week
import matplotlib.pyplot as plt
import io
import base64
import numpy as np
from routes.auth import role_required
from routes.utils import level_name,to_date

student=Blueprint("student",__name__)

@student.route("/student")
@role_required("student")
def student_page():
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
    return render_template("student.html",posts=post_list)

@student.route("/student_info")
@role_required("student")
def student_info_page():
    student_id=session["student_id"]
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT student_id,student_name,dob,gender,phone_number,email,class_id,student_acc,student_status,student_level_rank FROM student WHERE student_id=?",(student_id,))
    s=cursor.fetchone()
    student={
        "student_id":s[0],
        "student_name":s[1],
        "dob":s[2],
        "gender":s[3],
        "phone_number":s[4],
        "email":s[5],
        "class_id":s[6],
        "student_acc":s[7],
        "student_status":s[8],
        "student_level_rank":s[9],
        "student_level_name":level_name(s[9])
    }
    conn.close()
    return render_template("student_info.html",s=student)

@student.route("/edit_student_info")
@role_required("student")
def edit_student_info_page():
    student_id=session["student_id"]
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT dob,gender,email FROM student WHERE student_id=?",(student_id,))
    student=cursor.fetchone()
    s={
        "dob":student[0],
        "gender":student[1],
        "email":student[2]
    }
    conn.close()
    return render_template("edit_student_info.html",s=student)

@student.route("/edit_student_info", methods=["POST"])
@role_required("student")
def edit_student_info():
    dob=request.form.get("dob")
    gender=request.form.get("gender")
    email=request.form.get("email")
    student_id=session["student_id"]

    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT * FROM student WHERE student_id=?",(student_id,))
    s=cursor.fetchone()
    if not s:
        flash("Học sinh không tồn tại","error")
        conn.close()
        return redirect(url_for("student.edit_student_info_page"))
    cursor.execute("UPDATE student SET dob=?,gender=?,email=? WHERE student_id=?",(dob,gender,email,student_id))
    conn.commit()
    conn.close()
    flash("Cập nhật thành công","success")
    return redirect(url_for("student.student_info_page"))

@student.route("/student_class")
@role_required("student")
def student_class_page():
    student_id=session["student_id"]
    conn=get_db()
    cursor=conn.cursor()
    study_year=get_study_year()
    current_week = get_current_week()

    cursor.execute("SELECT class_id FROM student WHERE student_id=?",(student_id,))
    class_row=cursor.fetchone()

    if class_row is None or class_row[0] is None:
        flash("Học sinh không thuộc lớp nào","error")
        conn.close()
        return redirect(url_for("student.student_page"))

    cursor.execute("""
        SELECT c.class_id,c.class_name,c.number_of_student,
            t.teacher_id,c.class_status,t.teacher_name,
            c.class_level_rank,c.material_link
        FROM clazz c 
        LEFT JOIN teacher t ON c.teacher_id=t.teacher_id 
        WHERE c.class_id=?
    """, (class_row[0],))
    clazz=cursor.fetchone()

    if not clazz:
        flash("Lớp không tồn tại","error")
        conn.close()
        return redirect(url_for("student.student_page"))

    class_id,class_name,number_of_student,teacher_id,class_status,teacher_name,class_level_rank,material_link = clazz

    class_student_info=[]
    cursor.execute("""
        SELECT student_id, student_name, dob, gender, phone_number, email,
            student_status, student_level_rank
        FROM student
        WHERE class_id=?
        ORDER BY student_level_rank, student_name
    """, (class_id,))
    students=cursor.fetchall()

    for s in students:
        cursor.execute("""
            SELECT COUNT(*)
            FROM attendance
            WHERE attended=0
            AND study_year=?
            AND study_week<=?
            AND student_id=?
            AND class_id=?
        """, (study_year, current_week, s[0], class_id))
        absent=cursor.fetchone()[0]

        cursor.execute("""
            SELECT grade
            FROM student_result
            WHERE student_id=?
            AND class_id=?
            AND study_year=?
            AND study_week<=?
            AND result_status=N'Đã chấm'
            AND grade IS NOT NULL
        """, (s[0], class_id, study_year, current_week))
        year_grade=cursor.fetchall()

        y_grade=0
        w=0

        for g in year_grade:
            w+=1
            y_grade+=g[0]

        if w==0:
            avg=0
        else:
            avg=round(y_grade/w,2)

        class_student_info.append({
            "student_id": s[0],
            "student_name": s[1],
            "dob": s[2],
            "gender": s[3],
            "phone_number": s[4],
            "email": s[5],
            "student_status": s[6],
            "student_level_rank": s[7],
            "student_level_name": level_name(s[7]),
            "absent": absent,
            "year_avg_grade": avg
        })

    class_info={
        "class_id":class_id,
        "class_name":class_name,
        "number_of_student":number_of_student,
        "teacher_id":teacher_id,
        "class_status":class_status,
        "teacher_name":teacher_name,
        "class_level_rank":class_level_rank,
        "class_level_name":level_name(class_level_rank),
        "study_year":study_year,
        "current_week":current_week,
        "material_link": material_link,
    }
    cursor.execute("""
        SELECT day_of_week, start_time, end_time, start_date, end_date
        FROM fixed_class_schedule
        WHERE class_id=?
        AND study_year=?
        AND schedule_status=N'Đang áp dụng'
        ORDER BY day_of_week, start_time
    """, (class_id, study_year))

    class_schedules = cursor.fetchall()
    conn.close()
    return render_template("student_class.html",class_info=class_info,class_student_info=class_student_info,class_schedules=class_schedules)

@student.route("/student_result")
@role_required("student")
def student_result_page():
    student_id=session["student_id"]
    conn=get_db()
    cursor=conn.cursor()
    study_year=get_study_year()
    current_week = get_current_week()
    cursor.execute("""
        SELECT class_name, study_week, study_year, study_date,
            lesson_name, grade, feedback, result_status,
            total_homework_items, submitted_items, correct_items,
            wrong_exercises, missing_exercises
        FROM student_result
        WHERE student_id=? 
        AND (study_year<? OR (study_year=? AND study_week<=?))
        ORDER BY study_year DESC, study_week DESC, study_date DESC
    """, (student_id, study_year, study_year, current_week))
    student_res=cursor.fetchall()
    s_res=[]
    years=set()
    for r in student_res:
        years.add(r[2])
        s_res.append({
            "class_name": r[0],
            "study_week": r[1],
            "study_year": r[2],
            "study_date": r[3],
            "lesson_name": r[4],
            "grade": r[5],
            "feedback": r[6],
            "result_status": r[7],
            "total_homework_items": r[8],
            "submitted_items": r[9],
            "correct_items": r[10],
            "wrong_exercises": r[11],
            "missing_exercises": r[12]
        })
    cursor.execute("""
        SELECT study_week, study_year, study_date, attended
        FROM attendance
        WHERE student_id=?
        AND (study_year<? OR (study_year=? AND study_week<=?))
        ORDER BY study_year DESC, study_week DESC, study_date DESC
    """, (student_id, study_year, study_year, current_week))

    attendance_rows = cursor.fetchall()

    attendance_list = []
    for a in attendance_rows:
        attendance_list.append({
            "study_week": a.study_week,
            "study_year": a.study_year,
            "study_date": a.study_date,
            "attended": a.attended
        })
    conn.close()
    # graph by study_date because one week can have many sessions
    years = sorted(list(years), reverse=True)
    graphs = []

    for year in years:
        year_rows = []

        for s in s_res:
            if (
                s["study_year"] == year
                and s["result_status"] == "Đã chấm"
                and s["grade"] is not None
            ):
                year_rows.append(s)

        year_rows.sort(key=lambda item: item["study_date"])

        if len(year_rows) == 0:
            continue

        x = np.arange(len(year_rows))
        y = np.array([float(s["grade"]) for s in year_rows], dtype=float)

        labels = [
            f"T{s['study_week']}\n{to_date(s['study_date']).strftime('%d/%m')}"
            for s in year_rows
        ]

        plt.figure(figsize=(max(6, len(year_rows) * 0.6), 3))
        plt.plot(x, y, marker="o")
        plt.xticks(x, labels, rotation=45, ha="right")
        plt.title(f"Năm học {year}")
        plt.xlabel("Buổi học")
        plt.ylabel("Kết quả")
        plt.ylim(0, 10)

        avg = np.mean(y)
        plt.axhline(avg, linestyle="--")
        plt.text(x[0], avg, f"Average: {avg:.1f}")

        buf = io.BytesIO()
        plt.tight_layout()
        plt.savefig(buf, format="png")
        buf.seek(0)
        image_base64 = base64.b64encode(buf.getvalue()).decode()
        plt.close()

        graphs.append({
            "year": year,
            "graph": image_base64
        })
    return render_template("student_result.html",s_res=s_res,graphs=graphs,attendance_list=attendance_list)
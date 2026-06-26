from flask import Blueprint,send_file
from database.db_connection import get_db
import pandas as pd
import io
from datetime import datetime
from routes.auth import role_required
from routes.utils import level_name

export=Blueprint("export",__name__)
@export.route("/export_account")
@role_required("admin")
def export_excel_account():
    conn=get_db()
    cursor=conn.cursor()
    account_list=[]
    cursor.execute("SELECT * FROM account ORDER BY account_type,account_id,username")
    accounts=cursor.fetchall()
    for a in accounts:
        account_list.append({
            "Id":a[0],
            "Tên tài khoản": a[1],
            "Quyền truy cập":a[3]
        })
    conn.close()
    df=pd.DataFrame(account_list)

    output=io.BytesIO()
    df.to_excel(output,index=False)
    output.seek(0)

    return send_file(
        output,
        download_name="accounts.xlsx",
        as_attachment=True
    )

@export.route("/export_class")
@role_required("admin")
def export_excel_class():
    conn=get_db()
    cursor=conn.cursor()
    class_list=[]
    cursor.execute("SELECT c.class_id,c.class_name,c.number_of_student,c.class_level_rank,t.teacher_id,t.teacher_name FROM clazz c LEFT JOIN teacher t ON c.teacher_id=t.teacher_id ORDER BY c.class_level_rank,c.class_name")
    classes=cursor.fetchall()
    for c in classes:
        class_list.append({
            "Id":c[0],
            "Tên lớp":c[1],
            "Số học sinh":c[2],
            "Bậc lớp":level_name(c[3]),
            "Giáo viên":f"[{c[4]}] {c[5]}" if c[4] else ""
        })
    conn.close()
    df=pd.DataFrame(class_list)

    output=io.BytesIO()
    df.to_excel(output,index=False)
    output.seek(0)

    return send_file(
        output,
        download_name="classes.xlsx",
        as_attachment=True
    )

@export.route("/export_teacher")
@role_required("admin")
def export_excel_teacher():
    conn=get_db()
    cursor=conn.cursor()
    teacher_list=[]
    cursor.execute("SELECT teacher_id,teacher_name,dob,gender,phone_number,email,teacher_acc,teacher_level_rank FROM teacher ORDER BY teacher_level_rank,teacher_id")
    teachers=cursor.fetchall()
    for t in teachers:
        if t[2]:
            dob = datetime.strptime(t[2], "%Y-%m-%d") if isinstance(t[2], str) else t[2]
            age=datetime.now().year-dob.year
        else:
            age=None
        teacher_list.append({
            "Id":t[0],
            "Tên giáo viên":t[1],
            "Tuổi":age,
            "Giới tính":t[3],
            "Số điện thoại":t[4],
            "Email":t[5],
            "Id tài khoản":t[6],
            "Bậc":level_name(t[7])
        })
    
    conn.close()
    df=pd.DataFrame(teacher_list)

    output=io.BytesIO()
    df.to_excel(output,index=False)
    output.seek(0)

    return send_file(
        output,
        download_name="teachers.xlsx",
        as_attachment=True
    )

@export.route("/export_student")
@role_required("admin")
def export_excel_student():
    conn=get_db()
    cursor=conn.cursor()
    student_list=[]
    cursor.execute("SELECT s.student_id,s.student_name,s.dob,s.gender,s.phone_number,s.email,s.class_id,s.student_acc,s.student_level_rank,c.class_name FROM student s LEFT JOIN clazz c ON s.class_id=c.class_id ORDER BY s.student_level_rank,s.student_id")
    students=cursor.fetchall()
    for s in students:
        if s[2]:
            dob = datetime.strptime(s[2], "%Y-%m-%d") if isinstance(s[2], str) else s[2]
            age=datetime.now().year-dob.year
        else:
            age=None
        student_list.append({
            "Id":s[0],
            "Tên học sinh":s[1],
            "Tuổi":age,
            "Giới tính":s[3],
            "Số điện thoại":s[4],
            "Email":s[5],
            "Lớp học":f"[{s[6]}] {s[9]}" if s[6] else "",
            "Id tài khoản":s[7],
            "Bậc":level_name(s[8])
        })
    
    conn.close()
    df=pd.DataFrame(student_list)

    output=io.BytesIO()
    df.to_excel(output,index=False)
    output.seek(0)

    return send_file(
        output,
        download_name="students.xlsx",
        as_attachment=True
    )
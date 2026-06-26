from flask import Blueprint,render_template, request,redirect,url_for,flash,jsonify
from werkzeug.security import generate_password_hash
from database.db_connection import get_db,get_study_year,get_current_week,get_study_year_info
from datetime import datetime,date,timedelta
from routes.auth import role_required
from routes.utils import to_date,level_name,valid_rank,random_password,day_name,ensure_session_records,parse_time

admin=Blueprint("admin",__name__)


@admin.route("/admin")
@role_required("admin")
def admin_page():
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
    return render_template("admin.html",posts=post_list)

@admin.route("/add_account")
@role_required("admin")
def add_account_page():
    return render_template("add_account.html")

@admin.route("/add_account",methods=["POST"])
@role_required("admin")
def add_account():
    username=request.form.get("username")
    password=random_password()
    raw_password=password
    acc_type=request.form.get("account_type")

    if username:
        username=username.strip()
    if acc_type:
        acc_type=acc_type.strip()
    valid_acc_type=["admin","teacher","student"]

    if not username or acc_type not in valid_acc_type or len(username)>50:
        flash("Vui lòng điền đầy đủ thông tin và đúng cú pháp","warning")
        return redirect(url_for("admin.add_account_page"))

    password=password.strip()

    conn=get_db()
    cursor=conn.cursor()
    
    cursor.execute("SELECT * FROM account WHERE username=?",(username,))
    user=cursor.fetchone()
    if user:
        conn.close()
        flash("Trùng tên tài khoản. Vui lòng chọn tên tài khoản khác","warning")
        return redirect(url_for("admin.add_account_page"))
    
    
    password=generate_password_hash(password)
    cursor.execute("INSERT INTO account (username,password,account_type) VALUES (?,?,?);",(username,password,acc_type))
    
    conn.commit()
    conn.close()

    flash(f"Tài khoản đã tạo - Username: {username} - Password: {raw_password}","account_created")
    return redirect(url_for("admin.admin_page"))

@admin.route("/add_admin_post")
@role_required("admin")
def add_admin_post_page():
    return render_template("add_admin_post.html")

@admin.route("/add_admin_post",methods=["POST"])
@role_required("admin")
def add_admin_post():
    title=request.form.get('title')
    content=request.form.get('content')
    pinned=request.form.get('pinned')
    post_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not title or not content:
        flash("Vui lòng nhập tiêu đề và nội dung","warning")
        return redirect(url_for("admin.add_admin_post_page"))
    
    title=title.strip()
    content=content.strip()

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("INSERT INTO admin_post (post_time,title,content,pinned) OUTPUT INSERTED.post_id VALUES (?,?,?,?);",(post_time,title,content,pinned))
    post_id=cursor.fetchone()[0]
    conn.commit()
    conn.close()

    return redirect(url_for("admin.admin_page"))

@admin.route("/edit_admin_post")
@role_required("admin")
def edit_admin_post_page():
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
    return render_template("edit_admin_post.html",posts=post_list)

@admin.route("/admin/edit_pin",methods=["POST"])
@role_required("admin")
def edit_pin():
    data=request.get_json()
    post_id=data['post_id']

    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT pinned FROM admin_post WHERE post_id=?",(post_id,))
    result=cursor.fetchone()
    if result:
        if result[0]==1:
            cursor.execute("UPDATE admin_post SET pinned=NULL WHERE post_id=?",(post_id,))
        else:
            cursor.execute("UPDATE admin_post SET pinned=1 WHERE post_id=?",(post_id,))
        conn.commit()
        conn.close()
        return jsonify({"status":"success"})
    conn.close()
    return jsonify({"status":"error"})

@admin.route("/admin/delete_post",methods=["POST"])
@role_required("admin")
def delete_post():
    data=request.get_json()
    post_id=data['post_id']

    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT * FROM admin_post WHERE post_id=?",(post_id,))
    result=cursor.fetchone()
    if result:
        cursor.execute("DELETE FROM admin_post WHERE post_id=?",(post_id,))
        conn.commit()
        conn.close()
        return jsonify({"status":"success"})
    conn.close()
    return jsonify({"status":"error"})

@admin.route("/account_list")
@role_required("admin")
def account_list_page():
    account_id=request.args.get("account_id",type=int)
    username=request.args.get("username")
    account_type=request.args.get("account_type")
    assigned=request.args.get("assigned",type=int)
    account_status=request.args.get("account_status")
    conn=get_db()
    cursor=conn.cursor()
    account_list=[]
    query="SELECT * FROM account WHERE 1=1 "
    params=[]
    if account_id is not None:
        query+="AND account_id=? "
        params.append(account_id)
    if username is not None:
        query+="AND username LIKE ? "
        username=username.strip()
        params.append(f"%{username}%")
    if account_type is not None:
        query+="AND account_type LIKE ? "
        account_type=account_type.strip()
        params.append(f"%{account_type}%")
    if assigned is not None:
        query+="AND assigned=? "
        params.append(assigned)
    if account_status:
        query+="AND account_status=? "
        params.append(account_status)
    query+="ORDER BY account_type,assigned,account_id,username"
    cursor.execute(query,params)
    accounts=cursor.fetchall()
    for a in accounts:
        account_list.append({
            "account_id":a[0],
            "username": a[1],
            "account_type":a[3],
            "assigned":a[4],
            "account_status":a[5]
        })
    conn.close()
    return render_template("account_list.html",accounts=account_list)

@admin.route("/admin_class")
@role_required("admin")
def admin_class_page():
    class_id=request.args.get("class_id",type=int)
    class_name=request.args.get("class_name")
    number_of_student=request.args.get("number_of_student",type=int)
    teacher_id=request.args.get("teacher_id",type=int)
    class_status=request.args.get("class_status")
    class_level_rank=request.args.get("class_level_rank",type=int)

    conn=get_db()
    cursor=conn.cursor()
    class_list=[]

    query="SELECT c.class_id,c.class_name,c.number_of_student,t.teacher_id,t.teacher_name,c.class_status,c.class_level_rank,c.material_link FROM clazz c LEFT JOIN teacher t ON c.teacher_id=t.teacher_id WHERE 1=1 "
    params=[]

    if class_id is not None:
        query+="AND c.class_id=? "
        params.append(class_id)
    if class_name:
        query+="AND c.class_name LIKE ? "
        class_name=class_name.strip()
        params.append(f"%{class_name}%")
    if number_of_student is not None:
        query+="AND c.number_of_student=? "
        params.append(number_of_student)
    if teacher_id is not None:
        query+="AND c.teacher_id=? "
        params.append(teacher_id)
    if class_status:
        query+="AND c.class_status LIKE ? "
        class_status=class_status.strip()
        params.append(f"%{class_status}%")
    if class_level_rank is not None:
        query+="AND c.class_level_rank=? "
        params.append(class_level_rank)

    query+="ORDER BY c.class_status,c.class_level_rank,c.class_name"
    cursor.execute(query,params)
    classes=cursor.fetchall()

    for c in classes:
        cursor.execute("""
            SELECT day_of_week, start_time, end_time, start_date, end_date
            FROM fixed_class_schedule
            WHERE class_id=?
            AND study_year=?
            AND schedule_status=N'Đang áp dụng'
        """, (c[0], get_study_year()))

        class_schedules = cursor.fetchall()

        class_list.append({
            "class_id": c[0],
            "class_name": c[1],
            "number_of_student": c[2],
            "teacher_id": c[3],
            "teacher_name": c[4],
            "class_status": c[5],
            "class_level_rank": c[6],
            "class_level_name": level_name(c[6]),
            "material_link": c[7],
            "schedules": [
                {
                    "day_of_week": sc.day_of_week,
                    "start_time": str(sc.start_time),
                    "end_time": str(sc.end_time),
                    "start_date": str(sc.start_date) if sc.start_date else "1900-01-01",
                    "end_date": str(sc.end_date) if sc.end_date else "9999-12-31"
                }
                for sc in class_schedules
            ]
        })

    cursor.execute("""
        SELECT teacher_id, teacher_name, teacher_level_rank
        FROM teacher 
        WHERE teacher_status=N'Đang làm việc' 
        ORDER BY teacher_level_rank, teacher_name
    """)
    teachers_raw = cursor.fetchall()

    teachers = []
    for t in teachers_raw:
        cursor.execute("""
            SELECT day_of_week, start_time, end_time, start_date, end_date
            FROM fixed_class_schedule
            WHERE teacher_id=?
            AND study_year=?
            AND schedule_status=N'Đang áp dụng'
        """, (t.teacher_id, get_study_year()))
        schedules = cursor.fetchall()

        teachers.append({
            "teacher_id": t.teacher_id,
            "teacher_name": t.teacher_name,
            "teacher_level_rank": t.teacher_level_rank,
            "schedules": [
                {
                    "day_of_week": sc.day_of_week,
                    "start_time": str(sc.start_time),
                    "end_time": str(sc.end_time),
                    "start_date": str(sc.start_date) if sc.start_date else "1900-01-01",
                    "end_date": str(sc.end_date) if sc.end_date else "9999-12-31"
                }
                for sc in schedules
            ]
        })
    conn.close()
    study_year_info = get_study_year_info()

    return render_template("admin_class.html",classes=class_list,teachers=teachers,today=date.today().isoformat(),study_year_info=study_year_info)

@admin.route("/add_class",methods=["POST"])
@role_required("admin")
def add_class():
    class_name=request.form.get("class_name")
    teacher_id=request.form.get("teacher_id",type=int)
    class_level_rank=valid_rank(request.form.get("class_level_rank"))
    material_link=request.form.get("material_link")
    if material_link:
        material_link=material_link.strip()

    if not class_name or not material_link:
        flash("Vui lòng nhập đầy đủ thông tin","warning")
        return redirect(url_for("admin.admin_class_page"))

    class_name=class_name.strip()

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT * FROM clazz WHERE class_name=?",(class_name,))
    if cursor.fetchone():
        conn.close()
        flash("Lớp đã tồn tại","warning")
        return redirect(url_for("admin.admin_class_page"))

    if teacher_id:
        cursor.execute("SELECT teacher_id,teacher_level_rank,teacher_status FROM teacher WHERE teacher_id=?",(teacher_id,))
        teacher=cursor.fetchone()
        if not teacher:
            conn.close()
            flash("Giáo viên không tồn tại","warning")
            return redirect(url_for("admin.admin_class_page"))
        if teacher[2]!="Đang làm việc":
            conn.close()
            flash("Giáo viên này không còn đang làm việc","warning")
            return redirect(url_for("admin.admin_class_page"))
        if teacher[1] < class_level_rank:
            conn.close()
            flash("Giáo viên không đủ bậc để dạy lớp này","warning")
            return redirect(url_for("admin.admin_class_page"))

        cursor.execute("INSERT INTO clazz (class_name,teacher_id,class_level_rank,material_link) VALUES (?,?,?,?)",(class_name,teacher_id,class_level_rank,material_link))
    else:
        cursor.execute("INSERT INTO clazz (class_name,class_level_rank,material_link) VALUES (?,?,?)",(class_name,class_level_rank,material_link))
    conn.commit()
    conn.close()
    flash("Thêm lớp thành công","success")
    return redirect(url_for("admin.admin_class_page"))

@admin.route("/admin_teacher")
@role_required("admin")
def admin_teacher_page():
    teacher_id=request.args.get("teacher_id",type=int)
    teacher_name=request.args.get("teacher_name")
    age=request.args.get("age",type=int)
    gender=request.args.get("gender")
    phone_number=request.args.get("phone_number")
    email=request.args.get("email")
    teacher_acc=request.args.get("teacher_acc",type=int)
    teacher_status=request.args.get("teacher_status")
    teacher_level_rank=request.args.get("teacher_level_rank",type=int)
    start_year=request.args.get("start_year",type=int)
    teaching_year=request.args.get("teaching_year",type=int)

    conn=get_db()
    cursor=conn.cursor()
    teacher_list=[]

    query="SELECT teacher_id,teacher_name,dob,gender,phone_number,email,teacher_acc,teacher_status,teacher_level_rank,start_year FROM teacher WHERE 1=1 "
    params=[]

    if teacher_id is not None:
        query+="AND teacher_id=? "
        params.append(teacher_id)
    if teacher_name:
        query+="AND teacher_name LIKE ? "
        teacher_name=teacher_name.strip()
        params.append(f"%{teacher_name}%")
    if age is not None:
        query+="AND YEAR(GETDATE())-YEAR(dob)=? "
        params.append(age)
    if gender:
        query+="AND gender LIKE ? "
        gender=gender.strip()
        params.append(f"%{gender}%")
    if phone_number:
        query+="AND phone_number LIKE ? "
        phone_number=phone_number.strip()
        params.append(f"%{phone_number}%")
    if email:
        query+="AND email LIKE ? "
        email=email.strip()
        params.append(f"%{email}%")
    if teacher_acc is not None:
        query+="AND teacher_acc=? "
        params.append(teacher_acc)
    if teacher_status:
        query+="AND teacher_status LIKE ? "
        teacher_status=teacher_status.strip()
        params.append(f"%{teacher_status}%")
    if teacher_level_rank is not None:
        query+="AND teacher_level_rank=? "
        params.append(teacher_level_rank)
    if start_year is not None:
        query+="AND start_year=? "
        params.append(start_year)

    if teaching_year is not None:
        query+="AND YEAR(GETDATE())-start_year=? "
        params.append(teaching_year)
    query+="ORDER BY teacher_status,teacher_level_rank,teacher_id"
    cursor.execute(query,params)
    teachers=cursor.fetchall()

    for t in teachers:
        if t[2] is not None:
            if isinstance(t[2],str):
                dob=datetime.strptime(t[2],"%Y-%m-%d")
            else:
                dob=t[2]
            age=datetime.now().year-dob.year
        else:
            age=None
        start_year=t[9]
        teaching_year=datetime.now().year-start_year if start_year else None
        teacher_list.append({
            "teacher_id":t[0],
            "teacher_name":t[1],
            "age":age,
            "gender":t[3],
            "phone_number":t[4],
            "email":t[5],
            "teacher_acc":t[6],
            "teacher_status":t[7],
            "teacher_level_rank":t[8],
            "teacher_level_name":level_name(t[8]),
            "start_year":start_year,
            "teaching_year":teaching_year
        })

    cursor.execute("SELECT account_id,username FROM account WHERE account_type='teacher' AND (assigned IS NULL OR assigned=0) ORDER BY account_id")
    teacher_accounts=cursor.fetchall()

    conn.close()
    return render_template("admin_teacher.html",teachers=teacher_list,teacher_accounts=teacher_accounts)

@admin.route("/add_teacher",methods=["POST"])
@role_required("admin")
def add_teacher():
    teacher_name=request.form.get("teacher_name")
    dob=request.form.get("dob") or None
    gender=request.form.get("gender") or None
    phone_number=request.form.get("phone_number")
    email=request.form.get("email") or None
    start_year=request.form.get("start_year",type=int)
    teacher_acc=request.form.get("teacher_acc",type=int)
    teacher_level_rank=valid_rank(request.form.get("teacher_level_rank"))

    if not teacher_name or not phone_number or teacher_acc is None:
        flash("Vui lòng nhập đầy đủ thông tin","warning")
        return redirect(url_for("admin.admin_teacher_page"))

    teacher_name=teacher_name.strip()
    phone_number=phone_number.strip()
    if start_year is None or start_year==0:
        start_year=date.today().year
    
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT * FROM account WHERE account_id=?",(teacher_acc,))
    acc=cursor.fetchone()
    if not acc:
        conn.close()
        flash("Tài khoản không tồn tại","warning")
        return redirect(url_for("admin.admin_teacher_page"))

    if acc[3]!="teacher":
        conn.close()
        flash("Không phải tài khoản giáo viên","warning")
        return redirect(url_for("admin.admin_teacher_page"))

    if acc[4] not in [0,None]:
        conn.close()
        flash("Tài khoản này đã được assign","warning")
        return redirect(url_for("admin.admin_teacher_page"))
    acc_id=acc[0]

    cursor.execute("SELECT * FROM teacher WHERE phone_number=? OR teacher_acc=?",(phone_number,acc_id))
    if cursor.fetchone():
        conn.close()
        flash("Giáo viên với SĐT/tài khoản này đã tồn tại","warning")
        return redirect(url_for("admin.admin_teacher_page"))

    cursor.execute("INSERT INTO teacher (teacher_name,dob,gender,phone_number,email,start_year,teacher_acc,teacher_level_rank) OUTPUT INSERTED.teacher_id VALUES (?,?,?,?,?,?,?,?)",(teacher_name,dob,gender,phone_number,email,start_year,acc_id,teacher_level_rank))
    teacher_id=cursor.fetchone()[0]

    cursor.execute("UPDATE account SET assigned=? WHERE account_id=?",(teacher_id,teacher_acc))

    conn.commit()
    conn.close()

    flash("Thêm giáo viên thành công","success")
    return redirect(url_for("admin.admin_teacher_page"))

@admin.route("/admin_student")
@role_required("admin")
def admin_student_page():
    student_id=request.args.get("student_id",type=int)
    student_name=request.args.get("student_name")
    age=request.args.get("age",type=int)
    gender=request.args.get("gender")
    phone_number=request.args.get("phone_number")
    email=request.args.get("email")
    class_id=request.args.get("class_id",type=int)
    student_acc=request.args.get("student_acc",type=int)
    student_status=request.args.get("student_status")
    student_level_rank=request.args.get("student_level_rank",type=int)

    conn=get_db()
    cursor=conn.cursor()
    student_list=[]

    query="SELECT s.student_id,s.student_name,s.dob,s.gender,s.phone_number,s.email,s.class_id,s.student_acc,s.student_status,c.class_name,s.student_level_rank FROM student s LEFT JOIN clazz c ON s.class_id=c.class_id WHERE 1=1 "
    params=[]

    if student_id is not None:
        query+="AND s.student_id=? "
        params.append(student_id)
    if student_name:
        query+="AND s.student_name LIKE ? "
        student_name=student_name.strip()
        params.append(f"%{student_name}%")
    if age is not None:
        query+="AND YEAR(GETDATE())-YEAR(s.dob)=? "
        params.append(age)
    if gender:
        query+="AND s.gender LIKE ? "
        gender=gender.strip()
        params.append(f"%{gender}%")
    if phone_number:
        query+="AND s.phone_number LIKE ? "
        phone_number=phone_number.strip()
        params.append(f"%{phone_number}%")
    if email:
        query+="AND s.email LIKE ? "
        email=email.strip()
        params.append(f"%{email}%")
    if class_id is not None:
        query+="AND s.class_id=? "
        params.append(class_id)
    if student_acc is not None:
        query+="AND s.student_acc=? "
        params.append(student_acc)
    if student_status:
        query+="AND s.student_status LIKE ? "
        student_status=student_status.strip()
        params.append(f"%{student_status}%")
    if student_level_rank is not None:
        query+="AND s.student_level_rank=? "
        params.append(student_level_rank)

    query+="ORDER BY s.student_status,s.student_level_rank,s.student_id"
    cursor.execute(query,params)
    students=cursor.fetchall()

    for s in students:
        if s[2] is not None:
            if isinstance(s[2],str):
                dob=datetime.strptime(s[2],"%Y-%m-%d")
            else:
                dob=s[2]
            age=datetime.now().year-dob.year
        else:
            age=None

        student_list.append({
            "student_id":s[0],
            "student_name":s[1],
            "age":age,
            "gender":s[3],
            "phone_number":s[4],
            "email":s[5],
            "class_id":s[6],
            "student_acc":s[7],
            "student_status":s[8],
            "class_name":s[9],
            "student_level_rank":s[10],
            "student_level_name":level_name(s[10])
        })

    cursor.execute("SELECT class_id,class_name,class_level_rank FROM clazz WHERE class_status=N'Đang diễn ra' ORDER BY class_level_rank,class_name")
    classes=cursor.fetchall()

    cursor.execute("SELECT account_id,username FROM account WHERE account_type='student' AND (assigned IS NULL OR assigned=0) ORDER BY account_id")
    student_accounts=cursor.fetchall()

    conn.close()
    return render_template("admin_student.html",students=student_list,classes=classes,student_accounts=student_accounts)

@admin.route("/add_student",methods=["POST"])
@role_required("admin")
def add_student():
    student_name=request.form.get("student_name")
    dob=request.form.get("dob") or None
    gender=request.form.get("gender") or None
    phone_number=request.form.get("phone_number")
    email=request.form.get("email") or None
    class_id=request.form.get("class_id",type=int)
    student_acc=request.form.get("student_acc",type=int)
    student_level_rank=valid_rank(request.form.get("student_level_rank"))

    if not student_name or not phone_number or student_acc is None:
        flash("Vui lòng nhập tên, SĐT và tài khoản học sinh","warning")
        return redirect(url_for("admin.admin_student_page"))

    student_name=student_name.strip()
    phone_number=phone_number.strip()

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT * FROM account WHERE account_id=?",(student_acc,))
    acc=cursor.fetchone()
    if not acc or acc[3]!="student":
        conn.close()
        flash("Tài khoản học sinh không hợp lệ","warning")
        return redirect(url_for("admin.admin_student_page"))
    
    if acc[4] not in [0,None]:
        conn.close()
        flash("Tài khoản này đã được assign","warning")
        return redirect(url_for("admin.admin_student_page"))

    cursor.execute("SELECT * FROM student WHERE student_acc=?",(student_acc,))
    if cursor.fetchone():
        conn.close()
        flash("Học sinh với tài khoản này đã tồn tại","warning")
        return redirect(url_for("admin.admin_student_page"))

    if class_id:
        cursor.execute("SELECT class_id,class_level_rank FROM clazz WHERE class_id=? AND class_status=N'Đang diễn ra'",(class_id,))
        clazz=cursor.fetchone()
        if not clazz:
            conn.close()
            flash("Lớp không tồn tại hoặc không đang diễn ra","warning")
            return redirect(url_for("admin.admin_student_page"))
        if student_level_rank != clazz[1]:
            conn.close()
            flash("Học sinh chỉ được vào lớp cùng bậc","warning")
            return redirect(url_for("admin.admin_student_page"))

        cursor.execute("INSERT INTO student (student_name,dob,gender,phone_number,email,class_id,student_acc,student_level_rank) OUTPUT INSERTED.student_id VALUES (?,?,?,?,?,?,?,?)",(student_name,dob,gender,phone_number,email,class_id,student_acc,student_level_rank))
        student_id=cursor.fetchone()[0]
        cursor.execute("UPDATE clazz SET number_of_student=number_of_student+1 WHERE class_id=?",(class_id,))
    else:
        cursor.execute("INSERT INTO student (student_name,dob,gender,phone_number,email,student_acc,student_level_rank) OUTPUT INSERTED.student_id VALUES (?,?,?,?,?,?,?)",(student_name,dob,gender,phone_number,email,student_acc,student_level_rank))
        student_id=cursor.fetchone()[0]

    cursor.execute("UPDATE account SET assigned=? WHERE account_id=?",(student_id,student_acc))

    conn.commit()
    conn.close()

    flash("Thêm học sinh thành công","success")
    return redirect(url_for("admin.admin_student_page"))

@admin.route("/assign_student_to_class",methods=["POST"])
@role_required("admin")
def assign_student_to_class():
    student_id=request.form.get("student_id",type=int)
    class_id=request.form.get("class_id",type=int)

    if student_id is None:
        flash("Vui lòng chọn học sinh","warning")
        return redirect(url_for("admin.admin_student_page"))

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT student_id,class_id,student_level_rank FROM student WHERE student_id=?",(student_id,))
    student=cursor.fetchone()
    if not student:
        conn.close()
        flash("Học sinh không tồn tại","warning")
        return redirect(url_for("admin.admin_student_page"))

    old_class_id=student[1]
    student_level_rank=student[2]

    if class_id is None:
        if old_class_id is not None:
            cursor.execute("UPDATE clazz SET number_of_student=number_of_student-1 WHERE class_id=? AND number_of_student>0",(old_class_id,))
        cursor.execute("UPDATE student SET class_id=NULL WHERE student_id=?",(student_id,))
        conn.commit()
        conn.close()
        flash("Đã bỏ assign lớp","success")
        return redirect(url_for("admin.admin_student_page"))

    cursor.execute("SELECT class_id,class_level_rank FROM clazz WHERE class_id=? AND class_status=N'Đang diễn ra'",(class_id,))
    clazz=cursor.fetchone()
    if not clazz:
        conn.close()
        flash("Lớp không tồn tại hoặc không đang diễn ra","warning")
        return redirect(url_for("admin.admin_student_page"))

    if student_level_rank != clazz[1]:
        conn.close()
        flash("Học sinh chỉ được xếp vào lớp cùng bậc","warning")
        return redirect(url_for("admin.admin_student_page"))

    if old_class_id == class_id:
        conn.close()
        flash("Học sinh đã ở lớp này rồi","info")
        return redirect(url_for("admin.admin_student_page"))

    if old_class_id is not None:
        cursor.execute("UPDATE clazz SET number_of_student=number_of_student-1 WHERE class_id=? AND number_of_student>0",(old_class_id,))

    cursor.execute("UPDATE student SET class_id=? WHERE student_id=?",(class_id,student_id))
    cursor.execute("UPDATE clazz SET number_of_student=number_of_student+1 WHERE class_id=?",(class_id,))

    conn.commit()
    conn.close()

    flash("Assign lớp thành công","success")
    return redirect(url_for("admin.admin_student_page"))

@admin.route("/admin_student_info")
@role_required("admin")
def admin_student_info_page():
    student_id=request.args.get('student_id',type=int)
    conn=get_db()
    cursor=conn.cursor()
    study_year=get_study_year()
    current_week = get_current_week()
    cursor.execute("SELECT s.*, c.class_name FROM student s LEFT JOIN clazz c ON s.class_id = c.class_id WHERE s.student_id=?", (student_id,))
    s=cursor.fetchone()
    if not s:
        conn.close()
        flash("Học sinh không tồn tại","warning")
        return redirect(url_for("admin.admin_student_page"))
    student={
        "student_id":student_id,
        "student_name":s[1],
        "dob":s[2],
        "gender":s[3],
        "phone_number":s[4],
        "email":s[5],
        "class_id":s[6],
        "student_acc":s[7],
        "student_status":s[8],
        "student_level_rank":s[9],
        "student_level_name":level_name(s[9]),
        "class_name":s[10]
    }
    cursor.execute("SELECT class_name,study_week,study_year,study_date,grade,feedback,result_status FROM student_result WHERE student_id=? AND (study_year<? OR (study_year=? AND study_week<=?)) ORDER BY study_year DESC, study_week DESC, study_date DESC",(student_id,study_year,study_year,current_week))
    student_res=cursor.fetchall()
    s_res=[]
    for r in student_res:
        s_res.append({
            "class_name":r[0],
            "study_week":r[1],
            "study_year":r[2],
            "study_date":r[3],
            "grade":r[4],
            "feedback":r[5],
            "result_status":r[6]
        })
    class_schedules = []
    if student["class_id"] is not None:
        cursor.execute("SELECT day_of_week, start_time, end_time, start_date, end_date FROM fixed_class_schedule WHERE class_id=? AND study_year=? AND schedule_status=N'Đang áp dụng' ORDER BY day_of_week, start_time", (student["class_id"], study_year))
        schedules = cursor.fetchall()
        for sc in schedules:
            class_schedules.append({
                "day_of_week": day_name(sc[0]),
                "start_time": sc[1],
                "end_time": sc[2],
                "start_date": sc[3],
                "end_date": sc[4]
            })
    conn.close()
    return render_template("admin_student_info.html",s=student,s_res=s_res,class_schedules=class_schedules)

@admin.route("/admin_class_info")
@role_required("admin")
def admin_class_info_page():
    class_id=request.args.get("class_id",type=int)
    conn=get_db()
    cursor=conn.cursor()
    study_year=get_study_year()
    current_week = get_current_week()
    cursor.execute("SELECT c.class_id,c.class_name,c.number_of_student,t.teacher_id,c.class_status,t.teacher_name,c.class_level_rank,c.material_link FROM clazz c LEFT JOIN teacher t ON c.teacher_id=t.teacher_id WHERE c.class_id=?",(class_id,))
    clazz=cursor.fetchone()
    if not clazz:
        flash("Lớp không tồn tại","error")
        conn.close()
        return redirect(url_for("admin.admin_class_page"))
    class_id,class_name,number_of_student,teacher_id,class_status,teacher_name,class_level_rank,material_link=clazz[0],clazz[1],clazz[2],clazz[3],clazz[4],clazz[5],clazz[6],clazz[7]
    class_student_info=[]
    cursor.execute("SELECT student_id,student_name FROM student WHERE class_id=?",(class_id,))
    students=cursor.fetchall()
    for s in students:
        cursor.execute("SELECT count(*) FROM attendance WHERE attended=0 AND study_year=? AND study_week<=? AND student_id=? AND class_id=?",(study_year,current_week,s[0],class_id))
        absent=cursor.fetchone()[0]
        cursor.execute("SELECT grade FROM student_result WHERE student_id=? AND class_id=? AND study_year=? AND study_week<=? AND result_status=N'Đã chấm'",(s[0],class_id,study_year,current_week))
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
        "material_link":material_link
    }
    cursor.execute("SELECT day_of_week, start_time, end_time, start_date, end_date FROM fixed_class_schedule WHERE class_id=? AND study_year=? ORDER BY schedule_status, day_of_week, start_time", (class_id, study_year))
    schedules = cursor.fetchall()
    class_schedules = []
    for sc in schedules:
        class_schedules.append({
            "day_of_week": day_name(sc[0]),
            "start_time": sc[1],
            "end_time": sc[2],
            "start_date": sc[3],
            "end_date": sc[4]
        })
    conn.close()
    return render_template("admin_class_info.html",class_info=class_info,class_student_info=class_student_info,class_schedules=class_schedules)

@admin.route("/admin_teacher_info")
@role_required("admin")
def admin_teacher_info_page():
    teacher_id=request.args.get('teacher_id',type=int)
    study_year=get_study_year()
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT * FROM teacher WHERE teacher_id=?",(teacher_id,))
    t=cursor.fetchone()
    if not t:
        conn.close()
        flash("Giáo viên không tồn tại","warning")
        return redirect(url_for("admin.admin_teacher_page"))
    start_year=t[6]
    teaching_year=datetime.now().year-start_year if start_year else None

    teacher={
        "teacher_id":t[0],
        "teacher_name":t[1],
        "dob":t[2],
        "gender":t[3],
        "phone_number":t[4],
        "email":t[5],
        "start_year":start_year,
        "teaching_year":teaching_year,
        "teacher_acc":t[7],
        "teacher_status":t[8],
        "teacher_level_rank":t[9],
        "teacher_level_name":level_name(t[9])
    }
    teacher_schedules = []
    cursor.execute("SELECT c.class_name, f.day_of_week, f.start_time, f.end_time, f.start_date, f.end_date FROM fixed_class_schedule f JOIN clazz c ON f.class_id = c.class_id WHERE f.teacher_id=? AND f.study_year=? AND f.schedule_status=N'Đang áp dụng' ORDER BY f.day_of_week, f.start_time", (teacher_id, study_year))
    schedules = cursor.fetchall()
    for sc in schedules:
        teacher_schedules.append({
            "class_name": sc[0],
            "day_of_week": day_name(sc[1]),
            "start_time": sc[2],
            "end_time": sc[3],
            "start_date": sc[4],
            "end_date": sc[5]
        })
    conn.close()
    return render_template("admin_teacher_info.html",t=teacher,teacher_schedules=teacher_schedules)

@admin.route("/add_fixed_schedule",methods=["POST"])
@role_required("admin")
def add_fixed_schedule():
    class_id=request.form.get("class_id",type=int)
    teacher_id=request.form.get("teacher_id",type=int)
    day_of_week=request.form.get("day_of_week",type=int)
    start_time=request.form.get("start_time")
    end_time=request.form.get("end_time")
    study_year=get_study_year()
    study_year_info=get_study_year_info()

    start_date=request.form.get("start_date") or study_year_info["start_date"]
    end_date=request.form.get("end_date") or study_year_info["end_date"]

    if class_id is None or teacher_id is None or day_of_week is None or not start_time or not end_time:
        flash("Vui lòng nhập đầy đủ thông tin lịch học","warning")
        return redirect(url_for("admin.admin_class_page"))

    if day_of_week < 1 or day_of_week > 7:
        flash("Thứ trong tuần không hợp lệ","warning")
        return redirect(url_for("admin.admin_class_page"))
    start_date_obj = to_date(start_date)
    end_date_obj = to_date(end_date)
    start_time_obj = parse_time(start_time)
    end_time_obj = parse_time(end_time)
    if start_time_obj >= end_time_obj:
        flash("Giờ bắt đầu phải nhỏ hơn giờ kết thúc","warning")
        return redirect(url_for("admin.admin_class_page"))

    if start_date_obj > end_date_obj:
        flash("Ngày bắt đầu không được sau ngày kết thúc","warning")
        return redirect(url_for("admin.admin_class_page"))

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT class_id,class_name,class_level_rank,class_status,teacher_id FROM clazz WHERE class_id=?",(class_id,))
    clazz=cursor.fetchone()

    if not clazz:
        conn.close()
        flash("Lớp không tồn tại","warning")
        return redirect(url_for("admin.admin_class_page"))

    if clazz.class_status != "Đang diễn ra":
        conn.close()
        flash("Chỉ thêm lịch cho lớp đang diễn ra","warning")
        return redirect(url_for("admin.admin_class_page"))

    if clazz.teacher_id is not None and clazz.teacher_id != teacher_id:
        conn.close()
        flash("Lớp này đã có giáo viên khác. Nếu muốn đổi giáo viên, hãy dùng chức năng đổi giáo viên.","warning")
        return redirect(url_for("admin.admin_class_page"))

    cursor.execute("SELECT teacher_id,teacher_name,teacher_level_rank,teacher_status FROM teacher WHERE teacher_id=?",(teacher_id,))
    teacher=cursor.fetchone()

    if not teacher:
        conn.close()
        flash("Giáo viên không tồn tại","warning")
        return redirect(url_for("admin.admin_class_page"))

    if teacher.teacher_status != "Đang làm việc":
        conn.close()
        flash("Giáo viên này không còn đang làm việc","warning")
        return redirect(url_for("admin.admin_class_page"))

    if teacher.teacher_level_rank < clazz.class_level_rank:
        conn.close()
        flash("Giáo viên không đủ bậc để dạy lớp này","warning")
        return redirect(url_for("admin.admin_class_page"))

    cursor.execute("SELECT fixed_schedule_id FROM fixed_class_schedule WHERE class_id=? AND day_of_week=? AND study_year=? AND schedule_status=N'Đang áp dụng' AND NOT (end_time<=? OR start_time>=?) AND NOT ( ISNULL(end_date, '9999-12-31') < ? OR ISNULL(start_date, '1900-01-01') > ? )",(class_id,day_of_week,study_year,start_time,end_time,start_date,end_date))
    if cursor.fetchone():
        conn.close()
        flash("Lớp này đã có lịch cố định trùng giờ","warning")
        return redirect(url_for("admin.admin_class_page"))

    cursor.execute("SELECT fixed_schedule_id FROM fixed_class_schedule WHERE teacher_id=? AND day_of_week=? AND study_year=? AND schedule_status=N'Đang áp dụng' AND NOT (end_time<=? OR start_time>=?) AND NOT ( ISNULL(end_date, '9999-12-31') < ? OR ISNULL(start_date, '1900-01-01') > ? )",(teacher_id,day_of_week,study_year,start_time,end_time,start_date,end_date))
    if cursor.fetchone():
        conn.close()
        flash("Giáo viên đã có lịch dạy trùng giờ","warning")
        return redirect(url_for("admin.admin_class_page"))

    cursor.execute("INSERT INTO fixed_class_schedule (class_id,teacher_id,day_of_week,start_time,end_time,start_date,end_date,study_year,schedule_status) VALUES (?,?,?,?,?,?,?,?,N'Đang áp dụng')",(class_id,teacher_id,day_of_week,start_time,end_time,start_date,end_date,study_year))

    if clazz.teacher_id is None:
        cursor.execute("UPDATE clazz SET teacher_id=? WHERE class_id=?",(teacher_id,class_id))
    from_date = start_date_obj
    to_date_fill = min(date.today(), end_date_obj)

    current = from_date
    while current <= to_date_fill:
        if current.weekday() + 1 == day_of_week:
            ensure_session_records(cursor, class_id, teacher_id, current, start_time_obj, end_time_obj)
        current += timedelta(days=1)
    conn.commit()
    conn.close()

    flash("Thêm lịch cố định thành công","success")
    return redirect(url_for("admin.admin_class_page"))

@admin.route("/change_class_teacher",methods=["POST"])
@role_required("admin")
def change_class_teacher():
    class_id=request.form.get("class_id",type=int)
    teacher_id=request.form.get("teacher_id",type=int)
    change_date=request.form.get("change_date")
    study_year=get_study_year()

    if class_id is None or teacher_id is None:
        flash("Vui lòng chọn lớp và giáo viên","warning")
        return redirect(url_for("admin.admin_class_page"))

    if not change_date:
        change_date=date.today()
    else:
        change_date = to_date(change_date)

    old_end_date=change_date-timedelta(days=1)
    change_date_str = change_date.strftime("%Y-%m-%d")
    old_end_date_str = old_end_date.strftime("%Y-%m-%d")

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT class_id,class_level_rank,class_status FROM clazz WHERE class_id=?",(class_id,))
    clazz=cursor.fetchone()
    if not clazz:
        conn.close()
        flash("Lớp không tồn tại","warning")
        return redirect(url_for("admin.admin_class_page"))

    if clazz[2]!="Đang diễn ra":
        conn.close()
        flash("Chỉ đổi giáo viên cho lớp đang diễn ra","warning")
        return redirect(url_for("admin.admin_class_page"))

    cursor.execute("SELECT teacher_id,teacher_level_rank,teacher_status FROM teacher WHERE teacher_id=?",(teacher_id,))
    teacher=cursor.fetchone()
    if not teacher:
        conn.close()
        flash("Giáo viên không tồn tại","warning")
        return redirect(url_for("admin.admin_class_page"))

    if teacher[2]!="Đang làm việc":
        conn.close()
        flash("Giáo viên này không còn đang làm việc","warning")
        return redirect(url_for("admin.admin_class_page"))

    if teacher[1] < clazz[1]:
        conn.close()
        flash("Giáo viên không đủ bậc để dạy lớp này","warning")
        return redirect(url_for("admin.admin_class_page"))

    cursor.execute("SELECT fixed_schedule_id,teacher_id,day_of_week,start_time,end_time,start_date,end_date FROM fixed_class_schedule WHERE class_id=? AND study_year=? AND schedule_status=N'Đang áp dụng'",(class_id,study_year))
    schedules=cursor.fetchall()
    if not schedules:
        conn.close()
        flash("Lớp này chưa có lịch cố định để đổi giáo viên","warning")
        return redirect(url_for("admin.admin_class_page"))
    changed=False
    for sc in schedules:
        fixed_schedule_id=sc[0]
        day_of_week=sc[2]
        start_time=sc[3]
        end_time=sc[4]
        start_date=sc[5]
        end_date=sc[6]

        start_date = to_date(start_date)
        end_date = to_date(end_date)

        if end_date < change_date:
            continue
        new_start_date = max(start_date, change_date)
        new_end_date = end_date

        new_start_date_str = new_start_date.strftime("%Y-%m-%d")
        new_end_date_str = new_end_date.strftime("%Y-%m-%d")
        end_date_str = end_date.strftime("%Y-%m-%d")
        cursor.execute("""
            SELECT fixed_schedule_id
            FROM fixed_class_schedule
            WHERE teacher_id=?
            AND study_year=?
            AND schedule_status=N'Đang áp dụng'
            AND day_of_week=?
            AND NOT (end_time<=? OR start_time>=?)
            AND NOT (
                ISNULL(end_date, '9999-12-31') < ?
                OR ISNULL(start_date, '1900-01-01') > ?
            )
            AND class_id<>?
        """, (
            teacher_id,
            study_year,
            day_of_week,
            start_time,
            end_time,
            new_start_date_str,
            new_end_date_str,
            class_id
        ))

        if cursor.fetchone():
            conn.close()
            flash("Giáo viên mới bị trùng lịch ở một buổi cố định khác", "warning")
            return redirect(url_for("admin.admin_class_page"))
        if start_date >= change_date:
            cursor.execute("UPDATE fixed_class_schedule SET teacher_id=? WHERE fixed_schedule_id=?",(teacher_id,fixed_schedule_id))
            changed=True
        else:
            cursor.execute("UPDATE fixed_class_schedule SET end_date=? WHERE fixed_schedule_id=?",(old_end_date_str,fixed_schedule_id))
            cursor.execute("INSERT INTO fixed_class_schedule (class_id,teacher_id,day_of_week,start_time,end_time,start_date,end_date,study_year,schedule_status) VALUES (?,?,?,?,?,?,?,?,N'Đang áp dụng')",(class_id,teacher_id,day_of_week,start_time,end_time,change_date_str,end_date_str,study_year))
            changed=True
        backfill_start = new_start_date
        backfill_end = min(date.today(), new_end_date)

        if backfill_start <= backfill_end:
            current = backfill_start
            while current <= backfill_end:
                if current.weekday() + 1 == day_of_week:
                    ensure_session_records(
                        cursor,
                        class_id,
                        teacher_id,
                        current,
                        start_time,
                        end_time
                    )
                current += timedelta(days=1)
    if not changed:
        conn.close()
        flash("Ngày đổi giáo viên không nằm trong thời gian áp dụng của lịch cố định","warning")
        return redirect(url_for("admin.admin_class_page"))
    cursor.execute("UPDATE clazz SET teacher_id=? WHERE class_id=?",(teacher_id,class_id))

    conn.commit()
    conn.close()

    flash("Đổi giáo viên thành công","success")
    return redirect(url_for("admin.admin_class_page"))

@admin.route("/admin_open_class")
@role_required("admin")
def admin_open_class_page():
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT r.request_id,r.request_date,r.start_time,r.end_time,r.reason,r.request_status,r.open_until,c.class_id,c.class_name,t.teacher_name,sub.teacher_name AS substitute_name FROM schedule_request r JOIN clazz c ON r.class_id=c.class_id JOIN teacher t ON r.absent_teacher_id=t.teacher_id LEFT JOIN teacher sub ON r.substitute_teacher_id=sub.teacher_id WHERE r.request_status IN (N'Chờ duyệt',N'Đã mở quest',N'Đã nhận dạy thay') ORDER BY r.request_date")
    requests=cursor.fetchall()

    today = date.today()
    req=[]
    for r in requests:
        expired = (
            r.request_status in ["Chờ duyệt","Đã mở quest", "Đã nhận dạy thay"]
            and r.open_until is not None
            and to_date(r.open_until) < today
        )
        req.append({
            "request_id": r.request_id,
            "request_date": r.request_date,
            "start_time": r.start_time,
            "end_time": r.end_time,
            "reason": r.reason,
            "request_status": r.request_status,
            "open_until": r.open_until,
            "class_id": r.class_id,
            "class_name": r.class_name,
            "teacher_name": r.teacher_name,
            "substitute_name": r.substitute_name,
            "expired": expired
        })
    conn.close()
    return render_template("admin_open_class.html",requests=req)

@admin.route("/admin_open_quest/<int:request_id>",methods=["POST"])
@role_required("admin")
def admin_open_quest(request_id):
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("UPDATE schedule_request SET request_status=N'Đã mở quest' WHERE request_id=? AND request_status=N'Chờ duyệt'",(request_id,))
    if cursor.rowcount==0:
        conn.close()
        flash("Không tìm thấy đơn chờ duyệt hợp lệ","warning")
        return redirect(url_for("admin.admin_open_class_page"))
    conn.commit()
    conn.close()

    flash("Đã mở quest lớp trống","success")
    return redirect(url_for("admin.admin_open_class_page"))

@admin.route("/admin_approve_substitute/<int:request_id>",methods=["POST"])
@role_required("admin")
def admin_approve_substitute(request_id):
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT fixed_schedule_id,class_id,absent_teacher_id,substitute_teacher_id,request_date,start_time,end_time FROM schedule_request WHERE request_id=? AND request_status=N'Đã nhận dạy thay'",(request_id,))
    r=cursor.fetchone()

    if not r:
        flash("Không tìm thấy đơn hợp lệ","error")
        conn.close()
        return redirect(url_for("admin.admin_open_class_page"))
    
    cursor.execute("SELECT c.class_level_rank,t.teacher_level_rank FROM clazz c JOIN teacher t ON t.teacher_id=? WHERE c.class_id=?",(r.substitute_teacher_id,r.class_id))
    rank_check=cursor.fetchone()

    if not rank_check or rank_check[1] < rank_check[0]:
        flash("Giáo viên dạy thay không đủ bậc cho lớp này","warning")
        conn.close()
        return redirect(url_for("admin.admin_open_class_page"))

    cursor.execute("SELECT temp_schedule_id FROM temp_class_schedule WHERE fixed_schedule_id=? AND schedule_date=? AND schedule_type IN (N'Nghỉ',N'Dạy thay')",(r.fixed_schedule_id,r.request_date))
    if cursor.fetchone():
        conn.close()
        flash("Buổi này đã được xử lý trước đó","warning")
        return redirect(url_for("admin.admin_open_class_page"))
    cursor.execute("INSERT INTO temp_class_schedule(fixed_schedule_id,class_id,teacher_id,schedule_date,start_time,end_time,schedule_type,reason) VALUES (?,?,?,?,NULL,NULL,N'Nghỉ',N'Có giáo viên dạy thay')",(r.fixed_schedule_id,r.class_id,r.absent_teacher_id,r.request_date))

    cursor.execute("INSERT INTO temp_class_schedule(fixed_schedule_id,class_id,teacher_id,schedule_date,start_time,end_time,schedule_type,reason) VALUES (?,?,?,?,?,?,N'Dạy thay',N'Dạy thay giáo viên nghỉ')",(r.fixed_schedule_id,r.class_id,r.substitute_teacher_id,r.request_date,r.start_time,r.end_time))
    ensure_session_records(cursor,r.class_id,r.substitute_teacher_id,r.request_date,r.start_time,r.end_time)
    cursor.execute("UPDATE schedule_request SET request_status=N'Đã duyệt dạy thay' WHERE request_id=?",(request_id,))

    conn.commit()
    conn.close()

    flash("Đã duyệt dạy thay","success")
    return redirect(url_for("admin.admin_open_class_page"))

@admin.route("/admin_reject_absence/<int:request_id>",methods=["POST"])
@role_required("admin")
def admin_reject_absence(request_id):
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("UPDATE schedule_request SET request_status=N'Từ chối' WHERE request_id=? AND request_status IN (N'Chờ duyệt',N'Đã mở quest',N'Đã nhận dạy thay')",(request_id,))
    if cursor.rowcount==0:
        conn.close()
        flash("Không tìm thấy đơn hợp lệ để từ chối","warning")
        return redirect(url_for("admin.admin_open_class_page"))
    conn.commit()
    conn.close()

    flash("Đã từ chối đơn","success")
    return redirect(url_for("admin.admin_open_class_page"))

@admin.route("/admin_expire_open_class/<int:request_id>",methods=["POST"])
@role_required("admin")
def admin_expire_open_class(request_id):
    makeup_date = request.form.get("makeup_date")
    makeup_start_time = request.form.get("makeup_start_time")
    makeup_end_time = request.form.get("makeup_end_time")

    if not makeup_date or not makeup_start_time or not makeup_end_time:
        flash("Vui lòng chọn lịch bù trước khi duyệt nghỉ", "warning")
        return redirect(url_for("admin.admin_open_class_page"))
    makeup_date_obj = to_date(makeup_date)
    makeup_start_time_obj = parse_time(makeup_start_time)
    makeup_end_time_obj = parse_time(makeup_end_time)

    makeup_date_str = makeup_date_obj.strftime("%Y-%m-%d")
    makeup_start_time_str = makeup_start_time_obj.strftime("%H:%M:%S")
    makeup_end_time_str = makeup_end_time_obj.strftime("%H:%M:%S")
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT fixed_schedule_id,class_id,absent_teacher_id,request_date FROM schedule_request WHERE request_id=? AND request_status IN (N'Chờ duyệt', N'Đã mở quest', N'Đã nhận dạy thay')",(request_id,))
    r=cursor.fetchone()

    if not r:
        flash("Không tìm thấy đơn hợp lệ","error")
        conn.close()
        return redirect(url_for("admin.admin_open_class_page"))

    cursor.execute("SELECT temp_schedule_id FROM temp_class_schedule WHERE fixed_schedule_id=? AND schedule_date=? AND schedule_type=N'Nghỉ'",(r.fixed_schedule_id,r.request_date))
    if cursor.fetchone():
        conn.close()
        flash("Buổi này đã được xử lý trước đó","warning")
        return redirect(url_for("admin.admin_open_class_page"))
    cursor.execute("INSERT INTO temp_class_schedule(fixed_schedule_id,class_id,teacher_id,schedule_date,start_time,end_time,schedule_type,reason) VALUES (?,?,?,?,NULL,NULL,N'Nghỉ',N'Không có giáo viên dạy thay')",(r.fixed_schedule_id,r.class_id,r.absent_teacher_id,r.request_date))
    cursor.execute("""
        INSERT INTO temp_class_schedule
        (fixed_schedule_id,class_id,teacher_id,schedule_date,start_time,end_time,schedule_type,reason)
        VALUES (?,?,?,?,?,?,N'Lịch bù',N'Lịch bù cho buổi nghỉ')
    """, (
        r.fixed_schedule_id,
        r.class_id,
        r.absent_teacher_id,
        makeup_date_str,
        makeup_start_time_str,
        makeup_end_time_str
    ))
    cursor.execute("UPDATE schedule_request SET request_status=N'Đã duyệt nghỉ' WHERE request_id=? AND request_status IN (N'Chờ duyệt', N'Đã mở quest', N'Đã nhận dạy thay')",(request_id,))
    ensure_session_records(
        cursor,
        r.class_id,
        r.absent_teacher_id,
        makeup_date_str,
        makeup_start_time_str,
        makeup_end_time_str
    )
    conn.commit()
    conn.close()

    flash("Đã duyệt nghỉ buổi học","success")
    return redirect(url_for("admin.admin_open_class_page"))

@admin.route("/admin_global_var")
@role_required("admin")
def admin_global_var_page():
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT var_name,var_value FROM global_variable ORDER BY var_name")
    rows=cursor.fetchall()

    global_vars={}
    for r in rows:
        global_vars[r.var_name]=r.var_value

    conn.close()
    return render_template("admin_global_var.html",global_vars=global_vars)
@admin.route("/update_global_var",methods=["POST"])
@role_required("admin")
def update_global_var():
    study_year=request.form.get("study_year")
    start_month=request.form.get("study_year_start_month")
    start_day=request.form.get("study_year_start_day")
    end_month=request.form.get("study_year_end_month")
    end_day=request.form.get("study_year_end_day")

    try:
        study_year=int(study_year)
        start_month=int(start_month)
        start_day=int(start_day)
        end_month=int(end_month)
        end_day=int(end_day)
    except:
        flash("Các giá trị phải là số","warning")
        return redirect(url_for("admin.admin_global_var_page"))

    if start_month < 1 or start_month > 12 or end_month < 1 or end_month > 12:
        flash("Tháng phải từ 1 đến 12","warning")
        return redirect(url_for("admin.admin_global_var_page"))

    if start_day < 1 or start_day > 31 or end_day < 1 or end_day > 31:
        flash("Ngày phải từ 1 đến 31","warning")
        return redirect(url_for("admin.admin_global_var_page"))

    conn=get_db()
    cursor=conn.cursor()

    updates={
        "study_year":study_year,
        "study_year_start_month":start_month,
        "study_year_start_day":start_day,
        "study_year_end_month":end_month,
        "study_year_end_day":end_day
    }

    for k,v in updates.items():
        cursor.execute("UPDATE global_variable SET var_value=? WHERE var_name=?",(str(v),k))

    conn.commit()
    conn.close()

    flash("Cập nhật cài đặt hệ thống thành công","success")
    return redirect(url_for("admin.admin_global_var_page"))

@admin.route("/update_class_status", methods=["POST"])
@role_required("admin")
def update_class_status():
    class_id=request.form.get("class_id",type=int)
    class_status=request.form.get("class_status")

    if class_status not in ["Đang diễn ra","Đã kết thúc"]:
        flash("Trạng thái lớp không hợp lệ","warning")
        return redirect(url_for("admin.admin_class_page"))

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("UPDATE clazz SET class_status=? WHERE class_id=?",(class_status,class_id))

    if class_status=="Đã kết thúc":
        cursor.execute("UPDATE fixed_class_schedule SET schedule_status=N'Đã kết thúc' WHERE class_id=? AND schedule_status=N'Đang áp dụng'",(class_id,))

    conn.commit()
    conn.close()

    flash("Cập nhật trạng thái lớp thành công","success")
    return redirect(url_for("admin.admin_class_page"))

@admin.route("/update_student_status", methods=["POST"])
@role_required("admin")
def update_student_status():
    student_id=request.form.get("student_id",type=int)
    student_status=request.form.get("student_status")

    if student_status not in ["Đang học","Đã nghỉ"]:
        flash("Trạng thái học sinh không hợp lệ","warning")
        return redirect(url_for("admin.admin_student_page"))

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT class_id,student_acc FROM student WHERE student_id=?",(student_id,))
    s=cursor.fetchone()

    if not s:
        conn.close()
        flash("Học sinh không tồn tại","warning")
        return redirect(url_for("admin.admin_student_page"))

    old_class_id=s.class_id
    student_acc=s.student_acc

    if student_status=="Đã nghỉ":
        if old_class_id is not None:
            cursor.execute("UPDATE clazz SET number_of_student=number_of_student-1 WHERE class_id=? AND number_of_student>0",(old_class_id,))
        cursor.execute("UPDATE student SET student_status=N'Đã nghỉ',class_id=NULL WHERE student_id=?",(student_id,))
        cursor.execute("UPDATE account SET account_status=N'Khóa' WHERE account_id=?",(student_acc,))
    else:
        cursor.execute("UPDATE student SET student_status=N'Đang học' WHERE student_id=?",(student_id,))
        cursor.execute("UPDATE account SET account_status=N'Hoạt động' WHERE account_id=?",(student_acc,))

    conn.commit()
    conn.close()

    flash("Cập nhật trạng thái học sinh thành công","success")
    return redirect(url_for("admin.admin_student_page"))

@admin.route("/update_teacher_status", methods=["POST"])
@role_required("admin")
def update_teacher_status():
    teacher_id=request.form.get("teacher_id",type=int)
    teacher_status=request.form.get("teacher_status")

    if teacher_status not in ["Đang làm việc","Đã nghỉ"]:
        flash("Trạng thái giáo viên không hợp lệ","warning")
        return redirect(url_for("admin.admin_teacher_page"))

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT teacher_acc FROM teacher WHERE teacher_id=?",(teacher_id,))
    t=cursor.fetchone()

    if not t:
        conn.close()
        flash("Giáo viên không tồn tại","warning")
        return redirect(url_for("admin.admin_teacher_page"))

    cursor.execute("UPDATE teacher SET teacher_status=? WHERE teacher_id=?",(teacher_status,teacher_id))

    if teacher_status=="Đã nghỉ":
        cursor.execute("UPDATE fixed_class_schedule SET schedule_status=N'Đã kết thúc' WHERE teacher_id=? AND schedule_status=N'Đang áp dụng'",(teacher_id,))
        cursor.execute("UPDATE clazz SET teacher_id=NULL WHERE teacher_id=? AND class_status=N'Đang diễn ra'",(teacher_id,))
        cursor.execute("UPDATE account SET account_status=N'Khóa' WHERE account_id=?",(t.teacher_acc,))
    else:
        cursor.execute("UPDATE account SET account_status=N'Hoạt động' WHERE account_id=?",(t.teacher_acc,))

    conn.commit()
    conn.close()

    flash("Cập nhật trạng thái giáo viên thành công","success")
    return redirect(url_for("admin.admin_teacher_page"))

@admin.route("/update_account_status", methods=["POST"])
@role_required("admin")
def update_account_status():
    account_id=request.form.get("account_id",type=int)
    account_status=request.form.get("account_status")

    if account_status not in ["Hoạt động","Khóa"]:
        flash("Trạng thái tài khoản không hợp lệ","warning")
        return redirect(url_for("admin.account_list_page"))

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("UPDATE account SET account_status=? WHERE account_id=?",(account_status,account_id))

    conn.commit()
    conn.close()

    flash("Cập nhật trạng thái tài khoản thành công","success")
    return redirect(url_for("admin.account_list_page"))

@admin.route("/admin_reject_substitute/<int:request_id>", methods=["POST"])
@role_required("admin")
def admin_reject_substitute(request_id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE schedule_request
        SET request_status=N'Đã mở quest',
            substitute_teacher_id=NULL
        WHERE request_id=?
          AND request_status=N'Đã nhận dạy thay'
    """, (request_id,))

    if cursor.rowcount == 0:
        conn.close()
        flash("Không tìm thấy đơn đã nhận dạy thay hợp lệ", "warning")
        return redirect(url_for("admin.admin_open_class_page"))

    conn.commit()
    conn.close()

    flash("Đã từ chối giáo viên dạy thay và mở lại quest", "success")
    return redirect(url_for("admin.admin_open_class_page"))
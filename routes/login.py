from flask import Blueprint,render_template,request,redirect,url_for,flash
from database.db_connection import get_db
from werkzeug.security import check_password_hash
from flask import session

login=Blueprint("login",__name__)

@login.route("/")
def login_page():
    return render_template("login.html")

@login.route("/", methods=["POST"])
def acc_login():
    username=request.form.get("username")
    password=request.form.get("password")

    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT * FROM account WHERE username=? and account_status LIKE N'Hoạt động'",(username,))

    user=cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[2],password):
        account_type=user[3]
        session["username"]=username
        assigned=user[4]
        session['role']=account_type
        if(account_type=='admin'):
            return redirect(url_for("admin.admin_page"))
        elif(account_type=='teacher'):
            session["teacher_id"]=assigned
            return redirect(url_for("teacher.teacher_page"))
        else:
            session["student_id"]=assigned
            return redirect(url_for("student.student_page"))
    else:
        flash("Sai tên hoặc mật khẩu","error")
        return redirect(url_for("login.login_page"))
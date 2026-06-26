from flask import Blueprint,render_template,request,redirect,url_for,flash
from database.db_connection import get_db
from werkzeug.security import check_password_hash
from flask import session
from werkzeug.security import generate_password_hash
from routes.auth import role_required,get_home_page

edit=Blueprint("edit",__name__)

@edit.route("/edit_password")
@role_required("admin", "teacher", "student")
def edit_password_page():
    next_url = request.args.get("next") or get_home_page()
    return render_template("edit_password.html",next=next_url)

@edit.route("/edit_password", methods=["POST"])
@role_required("admin", "teacher", "student")
def edit_password():
    cur_password=request.form.get("cur_password")
    new_password=request.form.get("new_password")

    next_url=request.args.get("next") or get_home_page()
    if not cur_password or not new_password:
        flash("Vui lòng điền đủ thông tin","warning")
        return redirect(url_for("edit.edit_password_page",next=next_url))
    conn=get_db()
    cursor=conn.cursor()

    cursor.execute("SELECT * FROM account WHERE username=?",(session["username"],))

    user=cursor.fetchone()

    if user:
        accept=check_password_hash(user[2],cur_password)
        if accept==False:
            flash("Mật khẩu cũ chưa chính xác","error")
            conn.close()
            return redirect(url_for("edit.edit_password_page",next=next_url))
    
        new_password=new_password.strip()
        if len(new_password)<6 or len(new_password)>50:
            flash("Mật khẩu mới không hợp lệ","error")
            conn.close()
            return redirect(url_for("edit.edit_password_page",next=next_url))
        password=generate_password_hash(new_password)
        cursor.execute("UPDATE account SET password=? WHERE username=?",(password,session["username"]))
        conn.commit()
        conn.close()
        flash("Thay đổi mật khẩu thành công","success")
        return redirect(next_url)
    else:
        flash("Không tìm thấy tài khoản","error")
        conn.close()
        return redirect(url_for("edit.edit_password_page",next=next_url))
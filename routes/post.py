from flask import Blueprint,render_template, request,redirect,url_for,flash
from database.db_connection import get_db
from routes.auth import role_required,get_home_page

post=Blueprint("post",__name__)

@post.route("/post/<int:post_id>")
@role_required("admin", "teacher", "student")
def post_page(post_id):
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT * FROM admin_post WHERE post_id=?",(post_id,))
    p=cursor.fetchone()

    if(p==None):
        flash("Thông báo không tồn tại","error")
        conn.close()
        return redirect(get_home_page())
    
    conn.close()
    return render_template("post.html",p=p)
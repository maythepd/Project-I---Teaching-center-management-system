from functools import wraps
from flask import session, redirect, url_for, flash

def role_required(*roles):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if "username" not in session:
                flash("Vui lòng đăng nhập trước", "warning")
                return redirect(url_for("login.login_page"))

            if session.get("role") not in roles:
                flash("Bạn không có quyền truy cập trang này", "error")
                return redirect(url_for("login.login_page"))

            return func(*args, **kwargs)
        return wrapper
    return decorator
def get_home_page():
    role=session.get("role")
    if role=="admin":
        return url_for("admin.admin_page")
    elif role=="teacher":
        return url_for("teacher.teacher_page")
    elif role=="student":
        return url_for("student.student_page")
    else:
        return url_for("login.login_page")
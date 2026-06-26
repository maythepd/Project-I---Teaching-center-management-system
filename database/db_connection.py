import pyodbc
secret_key="123"
from datetime import date, datetime

def get_current_week():
    info = get_study_year_info()

    start_date = datetime.strptime(info["start_date"], "%Y-%m-%d").date()
    end_date = datetime.strptime(info["end_date"], "%Y-%m-%d").date()
    today = date.today()

    if today < start_date:
        return 0

    if today > end_date:
        today = end_date

    return ((today - start_date).days // 7) + 1
def get_db():
    conn = pyodbc.connect(
        "DRIVER={SQL Server};"
        "SERVER=DESKTOP-0CJM32T\\SQLEXPRESS;"
        "DATABASE=CenterDB;"
        "Trusted_Connection=yes;"
    )
    return conn

def get_global_var(name):
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT var_value FROM global_variable WHERE var_name=?",(name,))
    row=cursor.fetchone()
    conn.close()
    return row[0] if row else None
def get_study_year():
    study_year=int(get_global_var("study_year"))
    return study_year

def get_study_year_info():
    conn=get_db()
    cursor=conn.cursor()
    cursor.execute("SELECT var_name,var_value FROM global_variable")
    gv={}
    for name,value in cursor.fetchall():
        gv[name]=value
    conn.close()
    study_year=int(gv["study_year"])
    return {
        "study_year":study_year,
        "start_year":study_year,
        "end_year":study_year+1,
        "start_month":int(gv["study_year_start_month"]),
        "end_month":int(gv["study_year_end_month"]),
        "start_day":int(gv["study_year_start_day"]),
        "end_day":int(gv["study_year_end_day"]),
        "start_date":f"{study_year}-{int(gv["study_year_start_month"]):02d}-{int(gv["study_year_start_day"]):02d}",
        "end_date":f"{study_year+1}-{int(gv["study_year_end_month"]):02d}-{int(gv["study_year_end_day"]):02d}"
    }

def get_study_week_by_date(study_date):
    info = get_study_year_info()

    start_date = datetime.strptime(info["start_date"], "%Y-%m-%d").date()

    if isinstance(study_date, str):
        study_date = datetime.strptime(study_date, "%Y-%m-%d").date()

    return ((study_date - start_date).days // 7) + 1
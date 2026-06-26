from flask import Flask,session
from database.db_connection import secret_key
from routes.login import login
from routes.admin import admin
from routes.teacher import teacher
from routes.student import student
from routes.logout import logout
from routes.post import post
from routes.export import export
from routes.edit import edit

app = Flask(__name__)
app.secret_key=secret_key

@app.context_processor
def inject_user():
    return dict(username=session.get("username"))

app.register_blueprint(login)
app.register_blueprint(admin)
app.register_blueprint(teacher)
app.register_blueprint(student)
app.register_blueprint(logout)
app.register_blueprint(post)
app.register_blueprint(export)
app.register_blueprint(edit)

if __name__ == "__main__":
    app.run(debug=True)
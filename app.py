from flask import Flask, render_template, request, redirect, url_for, session
import pandas as pd
import sqlite3
from sklearn.ensemble import RandomForestClassifier

app = Flask(__name__)
app.secret_key = "supersecretkey"

# =========================
# DATABASE FUNCTION
# =========================

def get_db_connection():
    conn = sqlite3.connect("patients.db")
    conn.row_factory = sqlite3.Row
    return conn


# =========================
# CREATE TABLES
# =========================

conn = get_db_connection()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    fever INTEGER,
    cough INTEGER,
    headache INTEGER,
    fatigue INTEGER,
    nausea INTEGER,
    prediction TEXT,
    confidence REAL
)
""")

conn.commit()
conn.close()

# Create default admin
conn = get_db_connection()
cursor = conn.cursor()
try:
    cursor.execute("INSERT INTO users (username,password,role) VALUES (?,?,?)",
                   ("admin", "admin123", "admin"))
    conn.commit()
except:
    pass
conn.close()


# =========================
# ML MODEL
# =========================

data = pd.read_csv("dataset.csv")
X = data.drop("disease", axis=1)
y = data["disease"]

model = RandomForestClassifier(n_estimators=100)
model.fit(X, y)


# =========================
# ROUTES
# =========================

@app.route("/")
def home():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("index.html", user=session["user"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=? AND password=?",
                       (username, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            session["user"] = username
            session["role"] = user["role"]
            return redirect(url_for("home"))
        else:
            return "Invalid Credentials"

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username,password,role) VALUES (?,?,?)",
                           (username, password, "user"))
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except:
            conn.close()
            return "Username already exists"

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/predict", methods=["POST"])
def predict():

    if "user" not in session:
        return redirect(url_for("login"))

    fever = 1 if request.form.get("fever") == "Yes" else 0
    cough = 1 if request.form.get("cough") == "Yes" else 0
    headache = 1 if request.form.get("headache") == "Yes" else 0
    fatigue = 1 if request.form.get("fatigue") == "Yes" else 0
    nausea = 1 if request.form.get("nausea") == "Yes" else 0

    input_data = pd.DataFrame([[fever, cough, headache, fatigue, nausea]],
                              columns=["fever", "cough", "headache", "fatigue", "nausea"])

    prediction = model.predict(input_data)[0]
    probability = model.predict_proba(input_data)[0]
    confidence = round(max(probability) * 100, 2)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO history 
        (username, fever, cough, headache, fatigue, nausea, prediction, confidence)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (session["user"], fever, cough, headache, fatigue, nausea, prediction, confidence))

    conn.commit()
    conn.close()

    return render_template("index.html",
                           result=prediction,
                           confidence=confidence,
                           user=session["user"])


@app.route("/history")
def history():

    if "user" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM history WHERE username=?",
                   (session["user"],))
    records = cursor.fetchall()
    conn.close()

    return render_template("history.html", records=records)


@app.route("/admin")
def admin():

    if session.get("role") != "admin":
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM history")
    records = cursor.fetchall()
    conn.close()

    return render_template("admin.html", records=records)


if __name__ == "__main__":
    app.run(debug=True)
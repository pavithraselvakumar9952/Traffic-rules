from flask import Flask, render_template, request, redirect, url_for, send_file
from flask_sqlalchemy import SQLAlchemy
import os
import io
import qrcode
from werkzeug.utils import secure_filename

app = Flask(__name__)

# -----------------------------
# Database Configuration
# -----------------------------
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///traffic.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# -----------------------------
# Photo Upload Configuration
# -----------------------------
UPLOAD_FOLDER = "static/uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)


# -----------------------------
# Database Model
# -----------------------------
class Violation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vehicle_number = db.Column(db.String(20), nullable=False)
    violation_type = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    date = db.Column(db.String(20), nullable=False)
    fine_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="Unpaid")
    photo = db.Column(db.String(200), nullable=True)


# -----------------------------
# Home / Violation History
# -----------------------------
@app.route("/")
def home():

    search = request.args.get("search", "")
    date_filter = request.args.get("date", "")
    status_filter = request.args.get("status", "")
    type_filter = request.args.get("type", "")

    query = Violation.query

    if search:
        query = query.filter(
            Violation.vehicle_number.contains(search)
        )

    if date_filter:
        query = query.filter(
            Violation.date == date_filter
        )

    if status_filter:
        query = query.filter(
            Violation.status == status_filter
        )

    if type_filter:
        query = query.filter(
            Violation.violation_type == type_filter
        )

    violations = query.all()

    return render_template(
        "index.html",
        violations=violations
    )


# -----------------------------
# Add Violation
# -----------------------------
@app.route("/add", methods=["GET", "POST"])
def add_violation():

    if request.method == "POST":

        # Get uploaded photo
        photo = request.files.get("photo")

        filename = None

        if photo and photo.filename:

            filename = secure_filename(photo.filename)

            photo_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                filename
            )

            photo.save(photo_path)

        # Create violation record
        violation = Violation(
            vehicle_number=request.form["vehicle_number"],
            violation_type=request.form["violation_type"],
            location=request.form["location"],
            date=request.form["date"],
            fine_amount=float(request.form["fine_amount"]),
            status="Unpaid",
            photo=filename
        )

        db.session.add(violation)
        db.session.commit()

        return redirect(url_for("home"))

    return render_template("add_violation.html")


# -----------------------------
# Update Payment Status
# -----------------------------
@app.route("/update_status/<int:id>", methods=["POST"])
def update_status(id):

    violation = Violation.query.get_or_404(id)

    new_status = request.form.get("status")

    if new_status in ["Paid", "Unpaid"]:
        violation.status = new_status
        db.session.commit()

    return redirect(url_for("home"))


# -----------------------------
# Delete Violation
# -----------------------------
@app.route("/delete/<int:id>", methods=["POST"])
def delete_violation(id):

    violation = Violation.query.get_or_404(id)

    # Delete uploaded photo also
    if violation.photo:

        photo_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            violation.photo
        )

        if os.path.exists(photo_path):
            os.remove(photo_path)

    db.session.delete(violation)
    db.session.commit()

    return redirect(url_for("home"))


# -----------------------------
# Edit Violation
# -----------------------------
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_violation(id):

    violation = Violation.query.get_or_404(id)

    if request.method == "POST":

        violation.vehicle_number = request.form["vehicle_number"]
        violation.violation_type = request.form["violation_type"]
        violation.location = request.form["location"]
        violation.date = request.form["date"]
        violation.fine_amount = float(request.form["fine_amount"])

        # New photo
        photo = request.files.get("photo")

        if photo and photo.filename:

            # Delete old photo
            if violation.photo:

                old_photo_path = os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    violation.photo
                )

                if os.path.exists(old_photo_path):
                    os.remove(old_photo_path)

            # Save new photo
            filename = secure_filename(photo.filename)

            photo_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                filename
            )

            photo.save(photo_path)

            violation.photo = filename

        db.session.commit()

        return redirect(url_for("home"))

    return render_template(
        "edit_violation.html",
        violation=violation
    )


# -----------------------------
# Public Violation Status Page
# -----------------------------
@app.route("/status/<int:id>")
def public_status(id):

    violation = Violation.query.get_or_404(id)

    return render_template(
        "violation.html",
        violation=violation
    )


# -----------------------------
# Generate QR Code
# -----------------------------
@app.route("/qr/<int:id>")
def generate_qr(id):

    violation = Violation.query.get_or_404(id)

    status_url = url_for(
        "public_status",
        id=violation.id,
        _external=True
    )

    qr = qrcode.QRCode(
        version=1,
        box_size=10,
        border=4
    )

    qr.add_data(status_url)
    qr.make(fit=True)

    image = qr.make_image(fill_color="black", back_color="white")

    img_io = io.BytesIO()
    image.save(img_io, "PNG")
    img_io.seek(0)

    return send_file(
        img_io,
        mimetype="image/png"
    )


# -----------------------------
# Create Database
# -----------------------------
if __name__ == "__main__":

  with app.app_context():
    db.session.commit()
    db.create_all()

    app.run(debug=True)
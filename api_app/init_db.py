import os
import re
from app import create_app
from app.extensions import db
from app.models import Employee

app = create_app()


def valid_email(value):
    return bool(value and re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value))


with app.app_context():
    db.create_all()
    email = os.getenv("ADMIN_EMAIL")
    password = os.getenv("ADMIN_PASSWORD")
    if email and password and valid_email(email):
        existing = Employee.query.filter_by(email=email.lower()).first()
        if not existing:
            admin = Employee(full_name="System Administrator", email=email.lower(), role="Admin")
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
            print("Admin account created.")
        else:
            print("Admin account already exists.")
    else:
        print("Database initialized. Set a valid ADMIN_EMAIL and ADMIN_PASSWORD to create an admin.")

    employee_email = os.getenv("DEMO_EMPLOYEE_EMAIL")
    employee_password = os.getenv("DEMO_EMPLOYEE_PASSWORD")
    if employee_email and employee_password and valid_email(employee_email):
        existing = Employee.query.filter_by(email=employee_email.lower()).first()
        if not existing:
            employee = Employee(
                full_name=os.getenv("DEMO_EMPLOYEE_NAME", "Demo Employee"),
                email=employee_email.lower(),
                role="Employee",
            )
            employee.set_password(employee_password)
            db.session.add(employee)
            db.session.commit()
            print("Demo employee account created.")
        else:
            print("Demo employee account already exists.")

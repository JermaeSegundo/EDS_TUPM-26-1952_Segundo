from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Account record (continued from Laboratory Activity 10).

    The columns are unchanged from Activity 10 so an existing instance/app.db
    keeps working. Passwords are stored only as salted hashes.
    """
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='viewer')
    display_name = db.Column(db.String(100))
    image_filename = db.Column(db.String(255))

    def __repr__(self):
        return f'<User {self.email}>'

from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import Email, EqualTo, InputRequired, Length, ValidationError


class RegisterForm(FlaskForm):
    email = StringField('Email', validators=[
        InputRequired(message='Please enter your email address.'),
        Email(message='Enter a valid email address, e.g. name@example.com.'),
        Length(max=150),
    ])
    password = PasswordField('Password', validators=[
        InputRequired(message='Please choose a password.'),
        Length(min=8, max=128, message='Use at least 8 characters.'),
    ])
    confirm_password = PasswordField('Confirm password', validators=[
        InputRequired(message='Please type the password again.'),
        EqualTo('password', message='The two passwords do not match.'),
    ])
    submit = SubmitField('Create account')

    def validate_password(self, field):
        value = field.data or ''
        if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
            raise ValidationError('Include at least one letter and one number.')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[
        InputRequired(message='Please enter your email address.'),
        Email(message='Enter a valid email address.'),
    ])
    password = PasswordField('Password', validators=[
        InputRequired(message='Please enter your password.'),
    ])
    submit = SubmitField('Sign in')

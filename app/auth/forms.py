from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length


class RegistrationForm(FlaskForm):
    username = StringField("Ім'я користувача", validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField("Електронна пошта", validators=[DataRequired(), Email(), Length(max=254)])
    password = PasswordField("Пароль", validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField("Повторіть пароль", validators=[DataRequired(), EqualTo("password")])
    submit = SubmitField("Створити профіль")


class LoginForm(FlaskForm):
    email = StringField("Електронна пошта", validators=[DataRequired(), Email()])
    password = PasswordField("Пароль", validators=[DataRequired()])
    remember = BooleanField("Запам'ятати мене")
    submit = SubmitField("Увійти")

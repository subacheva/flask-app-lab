from flask_wtf import FlaskForm
from wtforms import BooleanField, FileField, StringField, SubmitField, TextAreaField
from wtforms.validators import Length, Optional


class ProfileForm(FlaskForm):
    display_name = StringField("Ім'я в клубі", validators=[Length(max=100)])
    bio = TextAreaField("Коротко про себе", validators=[Length(max=500)])
    favorite_genres = StringField("Улюблені жанри", validators=[Length(max=300)])
    favorite_authors = StringField("Улюблені автори", validators=[Length(max=300)])
    avatar = FileField("Аватар")
    email_notifications = BooleanField("Отримувати листи про активність")
    submit = SubmitField("Зберегти профіль")


class ReportForm(FlaskForm):
    reason = TextAreaField("Причина скарги", validators=[Length(min=5, max=500)])
    submit = SubmitField("Надіслати скаргу")

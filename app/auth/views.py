from flask import flash, redirect, render_template, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import select

from app.auth import auth_bp
from app.auth.forms import LoginForm, RegistrationForm
from app.extensions import db
from app.models import User
from app.models import Profile


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("social.feed"))
    form = RegistrationForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()
        if db.session.scalar(select(User.id).where(db.func.lower(User.username) == username.lower())):
            form.username.errors.append("Це ім'я вже зайняте.")
        elif db.session.scalar(select(User.id).where(User.email == email)):
            form.email.errors.append("Ця адреса вже зареєстрована.")
        else:
            user = User(username=username, email=email)
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()
            db.session.add(Profile(user_id=user.id, display_name=username))
            award_if_eligible(user)
            db.session.commit()
            login_user(user)
            from app.api.views import send_email_notice
            send_email_notice(user, "Вітаємо у Книжковому колі", "Ваш профіль створено. На вас чекають книжкові справи та теорії клубу.")
            flash("Раді бачити у Книжковому колі!", "success")
            return redirect(url_for("social.feed"))
    return render_template("auth/register.html", form=form, title="Реєстрація")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("social.feed"))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(select(User).where(User.email == form.email.data.strip().lower()))
        if user and not user.is_blocked and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            return redirect(url_for("social.feed"))
        flash("Не вдалося увійти. Перевірте пошту та пароль.", "error")
    return render_template("auth/login.html", form=form, title="Вхід")


@auth_bp.post("/logout")
def logout():
    logout_user()
    flash("Ви вийшли з облікового запису.", "info")
    return redirect(url_for("home"))


def award_if_eligible(user):
    from app.models import Achievement, UserAchievement
    novice = db.session.scalar(select(Achievement).where(Achievement.code == "novice"))
    if novice is None:
        novice = Achievement(code="novice", name="Новачок", description="Приєднався до Книжкового кола")
        db.session.add(novice)
        db.session.flush()
    db.session.add(UserAchievement(user_id=user.id, achievement_id=novice.id))

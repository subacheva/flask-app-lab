from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc, func, select

from app.admin import admin_bp
from app.extensions import db
from app.models import Comment, Report, User
from app.posts.models import Post


def admin_required():
    if not current_user.is_authenticated or not current_user.is_admin:
        abort(403)


@admin_bp.get("/")
@login_required
def dashboard():
    admin_required()
    reports = db.session.scalars(select(Report).order_by(desc(Report.created_at))).all()
    stats = {"users": db.session.query(User).count(), "cases": db.session.query(Post).count(), "solved": db.session.query(Post).filter_by(status="solved").count(), "comments": db.session.query(Comment).count(), "reports": db.session.query(Report).filter_by(status="open").count()}
    users = db.session.scalars(select(User).order_by(User.username)).all()
    cases = db.session.scalars(select(Post).order_by(desc(Post.posted)).limit(50)).all()
    comments = db.session.scalars(select(Comment).order_by(desc(Comment.created_at)).limit(50)).all()
    return render_template("admin/dashboard.html", title="Панель куратора", users=users, reports=reports, stats=stats, cases=cases, comments=comments)


@admin_bp.post("/users/<int:user_id>/update")
@login_required
def update_user(user_id):
    admin_required()
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("Не можна змінити власні права тут.", "warning")
    else:
        action = request.form.get("action")
        if action == "block":
            user.is_blocked = True
        elif action == "unblock":
            user.is_blocked = False
        elif action == "admin":
            user.is_admin = not user.is_admin
        db.session.commit()
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/reports/<int:report_id>/status")
@login_required
def update_report(report_id):
    admin_required()
    report = db.get_or_404(Report, report_id)
    report.status = request.form.get("status", "reviewed")
    if report.status not in {"open", "reviewed", "dismissed"}:
        abort(400)
    db.session.commit()
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/cases/<int:post_id>/remove")
@login_required
def remove_case(post_id):
    admin_required()
    post = db.get_or_404(Post, post_id)
    db.session.delete(post)
    db.session.commit()
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/comments/<int:comment_id>/remove")
@login_required
def remove_comment(comment_id):
    admin_required()
    comment = db.get_or_404(Comment, comment_id)
    if comment.post.solved_comment_id == comment.id:
        comment.post.solved_comment_id = None
        comment.post.status = "open"
    db.session.delete(comment)
    db.session.commit()
    return redirect(url_for("admin.dashboard"))

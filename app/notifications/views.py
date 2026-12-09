from flask import abort, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc, select

from app.extensions import db
from app.models import Notification
from app.notifications import notifications_bp


@notifications_bp.get("/")
@login_required
def index():
    page = db.paginate(select(Notification).where(Notification.user_id == current_user.id).order_by(desc(Notification.created_at)), page=1, per_page=30, error_out=False)
    return render_template("notifications/index.html", title="Сповіщення", notifications=page.items)


@notifications_bp.post("/<int:notification_id>/read")
@login_required
def mark_read(notification_id):
    item = db.get_or_404(Notification, notification_id)
    if item.user_id != current_user.id:
        abort(403)
    item.is_read = True
    db.session.commit()
    if item.post_id:
        return redirect(url_for("posts.detail_post", post_id=item.post_id))
    if item.actor_id:
        from app.models import User
        actor = db.session.get(User, item.actor_id)
        if actor:
            return redirect(url_for("social.profile", username=actor.username))
    return redirect(url_for("notifications.index"))


@notifications_bp.post("/read-all")
@login_required
def mark_all_read():
    db.session.query(Notification).filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return redirect(url_for("notifications.index"))

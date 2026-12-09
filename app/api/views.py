from flask import abort, jsonify, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from app.api import api_bp
from app.extensions import db, socketio
from app.models import Bookmark, Comment, CommentLike, Follow, Like, Notification, Report, User
from app.posts.models import Post
from app.posts.views import clean_content, make_notification, notification_payload


def response_error(message, status):
    return jsonify(error=message), status


@api_bp.post("/users/<int:user_id>/follow")
@login_required
def toggle_follow(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        return response_error("Не можна підписатися на себе.", 400)
    follow = db.session.scalar(select(Follow).where(Follow.follower_id == current_user.id, Follow.followed_id == user.id))
    if follow:
        db.session.delete(follow)
        following = False
    else:
        follow = Follow(follower_id=current_user.id, followed_id=user.id)
        db.session.add(follow)
        notification = make_notification(user.id, current_user.id, "follow", f"{current_user.username} підписався на вас.")
        following = True
    db.session.commit()
    if following and notification:
        socketio.emit("notification", notification_payload(notification), to=f"user:{user.id}")
    return jsonify(following=following, followers=db.session.query(Follow).filter_by(followed_id=user.id).count())


@api_bp.post("/cases/<int:post_id>/like")
@login_required
def toggle_like(post_id):
    post = db.get_or_404(Post, post_id)
    like = db.session.scalar(select(Like).where(Like.user_id == current_user.id, Like.post_id == post.id))
    if like:
        db.session.delete(like)
        liked = False
        notification = None
    else:
        db.session.add(Like(user_id=current_user.id, post_id=post.id))
        notification = make_notification(post.author_id, current_user.id, "like", f"{current_user.username} вподобав вашу справу «{post.title}».", post.id)
        liked = True
    db.session.commit()
    if notification:
        socketio.emit("notification", notification_payload(notification), to=f"user:{notification.user_id}")
    return jsonify(liked=liked, count=db.session.query(Like).filter_by(post_id=post.id).count())


@api_bp.post("/cases/<int:post_id>/bookmark")
@login_required
def toggle_bookmark(post_id):
    post = db.get_or_404(Post, post_id)
    bookmark = db.session.scalar(select(Bookmark).where(Bookmark.user_id == current_user.id, Bookmark.post_id == post.id))
    if bookmark:
        db.session.delete(bookmark)
        saved = False
    else:
        db.session.add(Bookmark(user_id=current_user.id, post_id=post.id))
        saved = True
    db.session.commit()
    return jsonify(saved=saved)


@api_bp.post("/cases/<int:post_id>/comments")
@login_required
def add_case_comment(post_id):
    post = db.get_or_404(Post, post_id)
    if post.status == "solved":
        return response_error("Цю справу вже розкрито.", 409)
    payload = request.get_json(silent=True) or {}
    content = payload.get("content", "").strip()
    if not 2 <= len(content) <= 3000:
        return response_error("Теорія має містити від 2 до 3000 символів.", 400)
    parent = None
    if payload.get("parent_id"):
        try:
            parent_id = int(payload["parent_id"])
        except (TypeError, ValueError):
            return response_error("Некоректне посилання на теорію.", 400)
        parent = db.get_or_404(Comment, parent_id)
        if parent.post_id != post.id:
            return response_error("Відповідь має належати цій справі.", 400)
    comment = Comment(post_id=post.id, author_id=current_user.id, parent=parent, content=clean_content(content))
    db.session.add(comment)
    db.session.flush()
    from app.achievements import award_for_activity
    award_for_activity(current_user)
    target_id = parent.author_id if parent else post.author_id
    notification = make_notification(target_id, current_user.id, "reply" if parent else "comment", f"{current_user.username} додав теорію до справи «{post.title}».", post.id, comment.id)
    db.session.commit()
    if notification:
        socketio.emit("notification", notification_payload(notification), to=f"user:{notification.user_id}")
        recipient = db.session.get(User, notification.user_id)
        if recipient:
            send_email_notice(recipient, "Нова теорія у справі", notification.message)
    html = render_template("posts/_comment.html", comment=comment, post=post)
    socketio.emit("comment_added", {"id": comment.id, "parent_id": comment.parent_id, "html": html}, to=f"case:{post.id}")
    return jsonify(id=comment.id, parent_id=comment.parent_id, html=html), 201


@api_bp.post("/comments/<int:comment_id>/edit")
@login_required
def edit_comment(comment_id):
    comment = db.get_or_404(Comment, comment_id)
    if comment.author_id != current_user.id and not current_user.is_admin:
        abort(403)
    content = (request.get_json(silent=True) or {}).get("content", "").strip()
    if not 2 <= len(content) <= 3000:
        return response_error("Теорія має містити від 2 до 3000 символів.", 400)
    comment.content = clean_content(content)
    db.session.commit()
    socketio.emit("comment_changed", {"id": comment.id, "html": clean_content(comment.content)}, to=f"case:{comment.post_id}")
    return jsonify(id=comment.id, content=comment.content)


@api_bp.post("/comments/<int:comment_id>/delete")
@login_required
def delete_comment(comment_id):
    comment = db.get_or_404(Comment, comment_id)
    if comment.author_id != current_user.id and not current_user.is_admin:
        abort(403)
    post_id = comment.post_id
    if comment.post.solved_comment_id == comment.id:
        comment.post.solved_comment_id = None
        comment.post.status = "open"
    db.session.delete(comment)
    db.session.commit()
    socketio.emit("comment_deleted", {"id": comment_id}, to=f"case:{post_id}")
    return jsonify(deleted=True)


@api_bp.post("/comments/<int:comment_id>/solution")
@login_required
def choose_solution(comment_id):
    comment = db.get_or_404(Comment, comment_id)
    post = comment.post
    if post.author_id != current_user.id and not current_user.is_admin:
        abort(403)
    if post.solved_comment_id == comment.id:
        post.solved_comment_id = None
        post.status = "open"
        solved = False
    else:
        post.solved_comment_id = comment.id
        post.status = "solved"
        solved = True
    db.session.flush()
    if solved:
        from app.achievements import award_for_activity
        award_for_activity(comment.author)
    notification = make_notification(comment.author_id, current_user.id, "solution", f"Вашу теорію позначено розгадкою у справі «{post.title}».", post.id, comment.id) if solved else None
    db.session.commit()
    if notification:
        socketio.emit("notification", notification_payload(notification), to=f"user:{notification.user_id}")
        send_email_notice(comment.author, "Вашу теорію розгадано", notification.message)
    socketio.emit("case_status", {"post_id": post.id, "status": post.status, "solution_id": post.solved_comment_id}, to=f"case:{post.id}")
    return jsonify(solved=solved, status=post.status, solution_id=post.solved_comment_id)


@api_bp.post("/comments/<int:comment_id>/like")
@login_required
def toggle_comment_like(comment_id):
    comment = db.get_or_404(Comment, comment_id)
    like = db.session.scalar(select(CommentLike).where(CommentLike.user_id == current_user.id, CommentLike.comment_id == comment.id))
    if like:
        db.session.delete(like)
        liked = False
    else:
        db.session.add(CommentLike(user_id=current_user.id, comment_id=comment.id))
        notification = make_notification(comment.author_id, current_user.id, "comment_like", f"{current_user.username} вподобав вашу теорію.", comment.post_id, comment.id)
        liked = True
    db.session.commit()
    if liked and notification:
        socketio.emit("notification", {"id": notification.id, "message": notification.message, "url": url_for("posts.detail_post", post_id=comment.post_id), "unread": True}, to=f"user:{notification.user_id}")
    return jsonify(liked=liked, count=db.session.query(CommentLike).filter_by(comment_id=comment.id).count())


@api_bp.post("/cases/<int:post_id>/report")
@login_required
def report_case(post_id):
    post = db.get_or_404(Post, post_id)
    reason = (request.get_json(silent=True) or {}).get("reason", "").strip()
    if len(reason) < 5 or len(reason) > 500:
        return response_error("Вкажіть причину скарги (5–500 символів).", 400)
    db.session.add(Report(reporter_id=current_user.id, post_id=post.id, reason=reason))
    db.session.commit()
    return jsonify(reported=True), 201


@api_bp.post("/comments/<int:comment_id>/report")
@login_required
def report_comment(comment_id):
    comment = db.get_or_404(Comment, comment_id)
    reason = (request.get_json(silent=True) or {}).get("reason", "").strip()
    if len(reason) < 5 or len(reason) > 500:
        return response_error("Вкажіть причину скарги (5–500 символів).", 400)
    db.session.add(Report(reporter_id=current_user.id, comment_id=comment.id, reason=reason))
    db.session.commit()
    return jsonify(reported=True), 201


@api_bp.get("/notifications/unread-count")
@login_required
def unread_count():
    count = db.session.query(Notification).filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify(count=count)


@api_bp.post("/notifications/<int:notification_id>/read")
@login_required
def read_notification(notification_id):
    notification = db.get_or_404(Notification, notification_id)
    if notification.user_id != current_user.id:
        abort(403)
    notification.is_read = True
    db.session.commit()
    return jsonify(read=True)


def send_email_notice(user, subject, body):
    from flask import current_app
    from flask_mail import Message
    from app.extensions import mail
    if not user.email_notifications:
        return
    if current_app.config.get("MAIL_SERVER") and current_app.config.get("MAIL_DEFAULT_SENDER"):
        try:
            mail.send(Message(subject=subject, recipients=[user.email], body=body))
            return
        except Exception:
            current_app.logger.exception("Email delivery failed")
    current_app.logger.info("Email test mode recipient=%s subject=%s body=%s", user.email, subject, body)

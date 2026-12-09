import re
import uuid
from pathlib import Path

import bleach
from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from PIL import Image, UnidentifiedImageError
from sqlalchemy import desc, func, select
from werkzeug.utils import secure_filename

from app.extensions import db, socketio
from app.models import Bookmark, Comment, Follow, Like, Notification, User
from app.posts import posts_bp
from app.posts.forms import CommentForm, DeletePostForm, PostForm
from app.posts.models import POST_CATEGORIES, Post, Tag


ALLOWED_TAGS = ["p", "br", "strong", "b", "em", "i", "ul", "ol", "li", "blockquote", "h2", "h3", "a"]
ALLOWED_ATTRIBUTES = {"a": ["href", "title", "rel"]}


def clean_content(content):
    return bleach.clean(content, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, protocols=["http", "https", "mailto"], strip=True)


def store_image(upload):
    if not upload or not upload.filename:
        return None
    safe = secure_filename(upload.filename)
    if not safe:
        raise ValueError("Некоректна назва файлу.")
    try:
        source = Image.open(upload.stream)
        image_format = source.format
        source.verify()
        upload.stream.seek(0)
        image = Image.open(upload.stream).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise ValueError("Файл має бути справжнім зображенням JPEG, PNG або WebP.")
    if image.width > 6000 or image.height > 6000 or image.width * image.height > 24000000:
        raise ValueError("Зображення має надто велику роздільність.")
    extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}.get(image_format)
    if extension is None:
        raise ValueError("Підтримуються JPEG, PNG та WebP.")
    filename = f"{uuid.uuid4().hex}{extension}"
    path = Path(current_app.config["CASE_UPLOAD_FOLDER"]) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    image.thumbnail((1800, 1800))
    image.save(path, quality=86, optimize=True)
    return filename


def make_notification(user_id, actor_id, kind, message, post_id=None, comment_id=None):
    if not user_id or user_id == actor_id:
        return None
    notification = Notification(user_id=user_id, actor_id=actor_id, kind=kind, message=message, post_id=post_id, comment_id=comment_id)
    db.session.add(notification)
    return notification


@posts_bp.route("/post/create", methods=["GET", "POST"])
@login_required
def create_post():
    form = PostForm()
    if form.validate_on_submit():
        try:
            filename = store_image(form.image.data)
        except ValueError as error:
            form.image.errors.append(str(error))
            return render_template("posts/add_post.html", title="Нова справа", form=form, heading="Нова справа")
        post = Post(title=form.title.data.strip(), book_title=form.book_title.data.strip(), book_author=form.book_author.data.strip(), content=clean_content(form.content.data), category=form.category.data, difficulty=form.difficulty.data, has_spoilers=form.has_spoilers.data, image_filename=filename, author=current_user.username[:80], author_id=current_user.id)
        db.session.add(post)
        db.session.flush()
        sync_tags(post, form.tags.data)
        from app.achievements import award_for_activity
        award_for_activity(current_user)
        db.session.commit()
        flash("Справу відкрито. Нехай почнеться розслідування.", "success")
        return redirect(url_for("posts.detail_post", post_id=post.id))
    return render_template("posts/add_post.html", title="Нова справа", form=form, heading="Відкрити справу")


def sync_tags(post, raw_tags):
    tags = []
    for name in dict.fromkeys(item.strip().lstrip("#")[:50] for item in (raw_tags or "").split(",") if item.strip()):
        tag = db.session.scalar(select(Tag).where(func.lower(Tag.name) == name.lower()))
        if tag is None:
            tag = Tag(name=name)
            db.session.add(tag)
        tags.append(tag)
    post.tags = tags


@posts_bp.get("/post")
def all_posts():
    query = select(Post).where(Post.is_active.is_(True))
    term = request.args.get("q", "").strip()[:100]
    genre = request.args.get("genre", "")
    difficulty = request.args.get("difficulty", "")
    status = request.args.get("status", "")
    sort = request.args.get("sort", "new")
    if term:
        pattern = f"%{term}%"
        query = query.where((Post.title.ilike(pattern)) | (Post.book_title.ilike(pattern)) | (Post.book_author.ilike(pattern)) | (Post.content.ilike(pattern)))
    if genre in POST_CATEGORIES:
        query = query.where(Post.category == genre)
    if difficulty in {"Легка", "Середня", "Складна"}:
        query = query.where(Post.difficulty == difficulty)
    if status in {"open", "solved"}:
        query = query.where(Post.status == status)
    if sort == "popular":
        query = query.outerjoin(Like, Like.post_id == Post.id).group_by(Post.id).order_by(desc(func.count(Like.id)), desc(Post.posted), desc(Post.id))
    elif sort == "discussed":
        query = query.outerjoin(Comment, Comment.post_id == Post.id).group_by(Post.id).order_by(desc(func.count(Comment.id)), desc(Post.posted), desc(Post.id))
    else:
        query = query.order_by(desc(Post.posted), desc(Post.id))
    page = db.paginate(query, page=request.args.get("page", 1, type=int), per_page=9, error_out=False)
    return render_template("posts/posts.html", title="Книжкові справи", posts=page.items, pagination=page, term=term, genre=genre, difficulty=difficulty, status=status, sort=sort, categories=POST_CATEGORIES)


@posts_bp.get("/post/<int:post_id>")
def detail_post(post_id):
    post = db.get_or_404(Post, post_id)
    comments = db.session.scalars(select(Comment).where(Comment.post_id == post.id, Comment.parent_id.is_(None)).order_by(Comment.created_at.asc())).all()
    form = CommentForm()
    return render_template("posts/detail_post.html", title=post.title, post=post, comments=comments, form=form)


@posts_bp.route("/post/<int:post_id>/update", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.author_id != current_user.id and not current_user.is_admin:
        abort(403)
    form = PostForm(obj=post)
    if request.method == "GET":
        form.tags.data = ", ".join(tag.name for tag in post.tags)
    if form.validate_on_submit():
        post.title = form.title.data.strip()
        post.book_title = form.book_title.data.strip()
        post.book_author = form.book_author.data.strip()
        post.content = clean_content(form.content.data)
        post.category = form.category.data
        post.difficulty = form.difficulty.data
        post.has_spoilers = form.has_spoilers.data
        if form.image.data:
            try:
                post.image_filename = store_image(form.image.data)
            except ValueError as error:
                form.image.errors.append(str(error))
                return render_template("posts/add_post.html", title="Редагування справи", form=form, heading="Редагувати справу")
        sync_tags(post, form.tags.data)
        db.session.commit()
        return redirect(url_for("posts.detail_post", post_id=post.id))
    return render_template("posts/add_post.html", title="Редагування справи", form=form, heading="Редагувати справу")


@posts_bp.route("/post/<int:post_id>/delete", methods=["GET", "POST"])
@login_required
def delete_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.author_id != current_user.id and not current_user.is_admin:
        abort(403)
    form = DeletePostForm()
    if form.validate_on_submit():
        db.session.delete(post)
        db.session.commit()
        return redirect(url_for("posts.all_posts"))
    return render_template("posts/delete_confirm.html", title="Видалення справи", post=post, form=form)


@posts_bp.post("/post/<int:post_id>/comments")
@login_required
def create_comment(post_id):
    post = db.get_or_404(Post, post_id)
    form = CommentForm()
    if form.validate_on_submit():
        parent = None
        if form.parent_id.data:
            parent = db.get_or_404(Comment, int(form.parent_id.data))
            if parent.post_id != post.id:
                abort(400)
        if post.status == "solved":
            abort(409)
        comment = Comment(post_id=post.id, author_id=current_user.id, parent=parent, content=clean_content(form.content.data))
        db.session.add(comment)
        db.session.flush()
        from app.achievements import award_for_activity
        award_for_activity(current_user)
        target_id = parent.author_id if parent else post.author_id
        notification = make_notification(target_id, current_user.id, "reply" if parent else "comment", f"{current_user.username} додав теорію до справи «{post.title}».", post.id, comment.id)
        db.session.commit()
        if notification:
            socketio.emit("notification", notification_payload(notification), to=f"user:{notification.user_id}")
            from app.api.views import send_email_notice
            recipient = db.session.get(User, notification.user_id)
            if recipient:
                send_email_notice(recipient, "Нова теорія у справі", notification.message)
        socketio.emit("comment_added", {"id": comment.id, "html": render_template("posts/_comment.html", comment=comment, post=post)}, to=f"case:{post.id}")
        return redirect(url_for("posts.detail_post", post_id=post.id, _anchor=f"comment-{comment.id}"))
    flash("Перевірте текст теорії.", "error")
    return redirect(url_for("posts.detail_post", post_id=post.id))


def notification_payload(notification):
    return {"id": notification.id, "message": notification.message, "url": url_for("posts.detail_post", post_id=notification.post_id) if notification.post_id else url_for("notifications.index"), "unread": True}

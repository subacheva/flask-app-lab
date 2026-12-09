from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import desc, func, select

from app.extensions import db
from app.models import Achievement, Bookmark, Follow, Like, User, UserAchievement
from app.posts.models import Post
from app.social import social_bp
from app.social.forms import ProfileForm


@social_bp.get("/feed")
@login_required
def feed():
    mode = request.args.get("mode", "for-you")
    query = select(Post).where(Post.is_active.is_(True))
    following_ids = select(Follow.followed_id).where(Follow.follower_id == current_user.id)
    if mode == "following":
        query = query.where(Post.author_id.in_(following_ids))
    elif mode == "open":
        query = query.where(Post.status == "open")
    elif mode == "solved":
        query = query.where(Post.status == "solved")
    elif mode == "popular":
        query = query.outerjoin(Like, Like.post_id == Post.id).group_by(Post.id).order_by(desc(func.count(Like.id)), desc(Post.posted))
    else:
        genres = [item.strip().lower() for item in current_user.favorite_genres.split(",") if item.strip()]
        favored = func.lower(Post.category).in_(genres) if genres else Post.id == -1
        query = query.outerjoin(Like, Like.post_id == Post.id).group_by(Post.id).order_by(
            desc(Post.author_id.in_(following_ids)), desc(favored), desc(func.count(Like.id)), desc(Post.posted)
        )
    page = db.paginate(query, page=request.args.get("page", 1, type=int), per_page=8, error_out=False)
    return render_template("social/feed.html", title="Стрічка", posts=page.items, pagination=page, mode=mode)


@social_bp.get("/u/<string:username>")
def profile(username):
    from app.models import Profile
    user = db.session.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if user is None:
        abort(404)
    posts = db.paginate(select(Post).where(Post.author_id == user.id, Post.is_active.is_(True)).order_by(desc(Post.posted)), page=request.args.get("page", 1, type=int), per_page=6, error_out=False)
    following = current_user.is_authenticated and db.session.scalar(select(Follow.id).where(Follow.follower_id == current_user.id, Follow.followed_id == user.id)) is not None
    follower_count = db.session.query(Follow).filter_by(followed_id=user.id).count()
    following_count = db.session.query(Follow).filter_by(follower_id=user.id).count()
    achievements = db.session.scalars(select(Achievement).join(UserAchievement).where(UserAchievement.user_id == user.id)).all()
    profile_data = db.session.scalar(select(Profile).where(Profile.user_id == user.id))
    display_name = profile_data.display_name if profile_data else user.username
    return render_template("social/profile.html", title=user.username, profile_user=user, display_name=display_name, posts=posts, following=following, follower_count=follower_count, following_count=following_count, achievements=achievements)


@social_bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    from app.models import Profile
    form = ProfileForm()
    profile = db.session.scalar(select(Profile).where(Profile.user_id == current_user.id))
    if profile is None:
        profile = Profile(user_id=current_user.id, display_name=current_user.username)
        db.session.add(profile)
    if request.method == "GET":
        form.display_name.data = profile.display_name
        form.bio.data = current_user.bio
        form.favorite_genres.data = current_user.favorite_genres
        form.favorite_authors.data = current_user.favorite_authors
        form.email_notifications.data = current_user.email_notifications
    if form.validate_on_submit():
        profile.display_name = form.display_name.data.strip() or current_user.username
        current_user.bio = form.bio.data.strip()
        current_user.favorite_genres = form.favorite_genres.data.strip()
        current_user.favorite_authors = form.favorite_authors.data.strip()
        current_user.email_notifications = form.email_notifications.data
        if form.avatar.data:
            from app.posts.views import store_image
            try:
                current_user.avatar_filename = store_image(form.avatar.data)
            except ValueError as error:
                form.avatar.errors.append(str(error))
                return render_template("social/profile_edit.html", title="Профіль", form=form)
        db.session.commit()
        flash("Профіль оновлено.", "success")
        return redirect(url_for("social.profile", username=current_user.username))
    return render_template("social/profile_edit.html", title="Редагування профілю", form=form)


@social_bp.get("/search")
def search():
    term = request.args.get("q", "").strip()[:100]
    users_page = None
    posts_page = None
    if term:
        pattern = f"%{term}%"
        users_page = db.paginate(select(User).where(User.username.ilike(pattern), User.is_blocked.is_(False)).order_by(User.username), page=request.args.get("users_page", 1, type=int), per_page=6, error_out=False)
        posts_query = select(Post).where(Post.is_active.is_(True), (Post.title.ilike(pattern)) | (Post.book_title.ilike(pattern)) | (Post.book_author.ilike(pattern)) | (Post.content.ilike(pattern))).order_by(desc(Post.posted))
        posts_page = db.paginate(posts_query, page=request.args.get("posts_page", 1, type=int), per_page=8, error_out=False)
    return render_template("social/search.html", title="Пошук", term=term, users_page=users_page, posts_page=posts_page)


@social_bp.get("/bookmarks")
@login_required
def bookmarks():
    query = select(Post).join(Bookmark, Bookmark.post_id == Post.id).where(Bookmark.user_id == current_user.id, Post.is_active.is_(True)).order_by(desc(Bookmark.created_at))
    page = db.paginate(query, page=request.args.get("page", 1, type=int), per_page=9, error_out=False)
    return render_template("social/bookmarks.html", title="Збережені справи", posts=page.items, pagination=page)


@social_bp.get("/detectives")
def detectives():
    users = db.session.scalars(select(User).where(User.is_blocked.is_(False))).all()
    users.sort(key=lambda user: (user.resolved_count, len(user.posts), user.username), reverse=True)
    return render_template("social/detectives.html", title="Рейтинг детективів", users=users[:30])


@social_bp.get("/users/<int:user_id>/connections/<kind>")
def connections(user_id, kind):
    user = db.get_or_404(User, user_id)
    if kind == "followers":
        people = db.session.scalars(select(User).join(Follow, Follow.follower_id == User.id).where(Follow.followed_id == user.id)).all()
    elif kind == "following":
        people = db.session.scalars(select(User).join(Follow, Follow.followed_id == User.id).where(Follow.follower_id == user.id)).all()
    else:
        abort(404)
    return render_template("social/connections.html", title="Читацьке коло", profile_user=user, people=people, kind=kind)

from io import BytesIO
from http.cookies import SimpleCookie
from flask import session
from flask_login import login_user

from PIL import Image

from app import db
from app.models import Bookmark, Comment, Follow, Like, Notification, Report, User
from app.posts.models import Post
from tests.conftest import login


def case_form(title="The Locked Study"):
    return {"title": title, "book_title": "The Quiet Library", "book_author": "A. Writer", "category": "Детектив", "difficulty": "Середня", "content": "<p>A locked room and a window untouched by the rain. What detail did the witness miss?</p>", "tags": "locked room, clue"}


def add_case(client, title="The Locked Study"):
    return client.post("/post/create", data=case_form(title), follow_redirects=False)


def test_home_archive_and_search_render(client, app):
    with app.app_context():
        post = Post(title="The Silver Key", book_title="Silent House", book_author="A. Writer", author="Legacy", content="A key left in the library.")
        db.session.add(post)
        db.session.commit()
    assert client.get("/").status_code == 200
    assert client.get("/post").status_code == 200
    assert client.get("/search?q=Silver").status_code == 200


def test_archive_filters_search_and_pagination(client, app):
    with app.app_context():
        for index in range(11):
            db.session.add(Post(title=f"Archive clue {index}", book_title="The Same Novel", book_author="A. Writer", category="Детектив", difficulty="Легка", content=f"A separate clue number {index} with enough searchable detail."))
        db.session.commit()
    first = client.get("/post?genre=%D0%94%D0%B5%D1%82%D0%B5%D0%BA%D1%82%D0%B8%D0%B2&page=1")
    second = client.get("/post?genre=%D0%94%D0%B5%D1%82%D0%B5%D0%BA%D1%82%D0%B8%D0%B2&page=2")
    result = client.get("/post?q=Archive+clue+10")
    assert b"page=2" in first.data
    assert b"Archive clue 0" in second.data
    assert b"Archive clue 10" in result.data


def test_registration_and_login(client, app):
    response = client.post("/auth/register", data={"username": "new_reader", "email": "new@example.com", "password": "strong-pass-1", "confirm_password": "strong-pass-1"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.scalar(db.select(User).where(User.email == "new@example.com")) is not None


def test_create_edit_and_delete_case_with_authorization(client, app, users):
    login(client)
    response = add_case(client)
    assert response.status_code == 302
    with app.app_context():
        post = db.session.scalar(db.select(Post).where(Post.title == "The Locked Study"))
        assert post.author_id == users["detective"]
        case_id = post.id
        assert "<script>" not in post.content
    other = app.test_client()
    login(other, "reader@example.com", "secure-pass-2")
    assert other.get(f"/post/{case_id}/update").status_code == 403
    login(client)
    assert client.post(f"/post/{case_id}/update", data=case_form("Edited Study")).status_code == 302
    assert client.post(f"/post/{case_id}/delete").status_code == 302


def test_comment_reply_solution_and_notification(client, app, users):
    login(client)
    add_case(client)
    with app.app_context():
        post_id = db.session.scalar(db.select(Post.id)).__int__()
    other = app.test_client()
    login(other, "reader@example.com", "secure-pass-2")
    response = other.post(f"/post/{post_id}/comments", data={"content": "The witness had time to switch the key."})
    assert response.status_code == 302
    with app.app_context():
        comment = db.session.scalar(db.select(Comment))
        comment_id = comment.id
        assert db.session.query(Notification).filter_by(user_id=users["detective"], kind="comment").count() == 1
    login(client)
    assert client.post(f"/api/comments/{comment_id}/solution", json={}).json["status"] == "solved"
    with app.app_context():
        post = db.session.get(Post, post_id)
        assert post.solved_comment_id == comment_id
        assert db.session.query(Notification).filter_by(user_id=users["reader"], kind="solution").count() == 1
    assert client.post(f"/api/comments/{comment_id}/solution", json={}).json["status"] == "open"
    assert client.post(f"/api/comments/{comment_id}/solution", json={}).json["status"] == "solved"


def test_comment_edit_delete_and_owner_permissions(client, app, users):
    login(client)
    created_case = add_case(client)
    assert created_case.location and created_case.location.startswith("/post/"), created_case.location
    with app.app_context():
        post_id = db.session.scalar(db.select(Post.id))
    assert post_id is not None
    login(client, "reader@example.com", "secure-pass-2")
    created = client.post(f"/api/cases/{post_id}/comments", json={"content": "A clue hidden in the schedule."})
    assert created.status_code == 201, created.data
    comment_id = created.json["id"]
    edited = client.post(f"/api/comments/{comment_id}/edit", json={"content": "<script>alert(1)</script><p>The timeline is inconsistent.</p>"})
    assert edited.status_code == 200
    assert "<script>" not in edited.json["content"]
    login(client)
    assert client.post(f"/api/comments/{comment_id}/edit", json={"content": "Unauthorized edit attempt."}).status_code == 403
    login(client, "reader@example.com", "secure-pass-2")
    assert client.post(f"/api/comments/{comment_id}/delete", json={}).json["deleted"] is True


def test_like_follow_bookmark_and_duplicate_protection(client, app, users):
    login(client)
    add_case(client)
    with app.app_context():
        post_id = db.session.scalar(db.select(Post.id))
    assert client.post(f"/api/cases/{post_id}/like", json={}).json["count"] == 1
    assert client.post(f"/api/cases/{post_id}/like", json={}).json["count"] == 0
    assert client.post(f"/api/cases/{post_id}/bookmark", json={}).json["saved"] is True
    assert client.get("/bookmarks").status_code == 200
    assert client.post(f"/api/users/{users['reader']}/follow", json={}).json["following"] is True
    assert client.post(f"/api/users/{users['reader']}/follow", json={}).json["following"] is False


def test_report_and_admin_permissions(client, app, users):
    login(client)
    add_case(client)
    with app.app_context():
        post_id = db.session.scalar(db.select(Post.id))
    other = app.test_client()
    login(other, "reader@example.com", "secure-pass-2")
    assert other.post(f"/api/cases/{post_id}/report", json={"reason": "This case needs curator review."}).status_code == 201
    assert other.get("/admin/").status_code == 403
    curator = app.test_client()
    login(curator, "curator@example.com", "secure-pass-3")
    assert curator.get("/admin/").status_code == 200
    with app.app_context():
        assert db.session.query(Report).count() == 1


def test_image_upload_validates_real_image(client, app, users):
    login(client)
    image = Image.new("RGB", (32, 32), color="maroon")
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.seek(0)
    data = case_form()
    data["image"] = (stream, "cover.png")
    assert client.post("/post/create", data=data, content_type="multipart/form-data").status_code == 302
    fake = case_form("Fake Cover")
    fake["image"] = (BytesIO(b"not an image"), "cover.png")
    assert client.post("/post/create", data=fake, content_type="multipart/form-data").status_code == 200


def test_socket_rooms_only_allow_authenticated_users(app, client, users):
    with app.app_context():
        post = Post(title="Room Case", book_title="Book", book_author="Author", content="A sufficiently detailed mystery description.", author="detective", author_id=users["detective"])
        db.session.add(post)
        db.session.commit()
        post_id = post.id
    anon_socket = app.extensions["socketio"].test_client(app)
    assert not anon_socket.is_connected()
    login(client)
    socket = app.extensions["socketio"].test_client(app, flask_test_client=client)
    assert socket.is_connected()
    socket.emit("join_case", {"case_id": post_id})
    client.post(f"/post/{post_id}/comments", data={"content": "A clue is hidden in the timeline."})
    events = socket.get_received()
    assert any(event["name"] == "comment_added" for event in events)


def test_socket_delivers_an_author_theory_to_another_authenticated_reader(app, users):
    with app.app_context():
        post = Post(title="Shared Room", book_title="The Book", book_author="A. Writer", content="A sufficiently detailed mystery description for readers to debate.", author="detective", author_id=users["detective"])
        db.session.add(post)
        db.session.commit()
        post_id = post.id

    def authenticated_cookie(email, password):
        http = app.test_client(use_cookies=False)
        with app.test_request_context("/"):
            with app.app_context():
                account = db.session.scalar(db.select(User).where(User.email == email))
            assert account and account.check_password(password)
            login_user(account)
            response = app.response_class()
            app.session_interface.save_session(app, session, response)
        cookie = SimpleCookie()
        cookie.load(response.headers.get("Set-Cookie", ""))
        return http, f"session={cookie['session'].value}"

    author_http, author_cookie = authenticated_cookie("detective@example.com", "secure-pass-1")
    _, reader_cookie = authenticated_cookie("reader@example.com", "secure-pass-2")
    reader_socket = app.extensions["socketio"].test_client(app, headers={"Cookie": reader_cookie})
    assert reader_socket.is_connected()
    reader_socket.emit("join_case", {"case_id": post_id})
    response = author_http.post(f"/api/cases/{post_id}/comments", json={"content": "The witness could not have seen the clock from that doorway."}, headers={"Cookie": author_cookie})
    assert response.status_code == 201
    events = reader_socket.get_received()
    assert any(event["name"] == "comment_added" for event in events)

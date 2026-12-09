from flask import request
from flask_login import current_user
from flask_socketio import join_room, leave_room

from app.extensions import socketio


def register_socket_events():
    @socketio.on("connect")
    def connect():
        if not current_user.is_authenticated or current_user.is_blocked:
            return False
        join_room(f"user:{current_user.id}")

    @socketio.on("join_case")
    def join_case(data):
        if not current_user.is_authenticated or current_user.is_blocked:
            return {"error": "authentication_required"}
        try:
            case_id = int((data or {}).get("case_id"))
        except (TypeError, ValueError):
            return {"error": "invalid_case"}
        from app.posts.models import Post
        from app.extensions import db
        post = db.session.get(Post, case_id)
        if post is None or not post.is_active:
            return {"error": "case_not_found"}
        join_room(f"case:{case_id}")
        return {"joined": case_id}

    @socketio.on("leave_case")
    def leave_case(data):
        if not current_user.is_authenticated:
            return
        try:
            case_id = int((data or {}).get("case_id"))
        except (TypeError, ValueError):
            return
        leave_room(f"case:{case_id}")

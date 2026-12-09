import os

from app import create_app

app = create_app(os.environ.get("APP_CONFIG", "development"))


if __name__ == "__main__":
    from app.extensions import socketio
    socketio.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8080")), debug=app.config.get("DEBUG", False), allow_unsafe_werkzeug=True)

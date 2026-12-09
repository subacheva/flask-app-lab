from flask import Blueprint

social_bp = Blueprint("social", __name__, template_folder="templates")

from app.social import views

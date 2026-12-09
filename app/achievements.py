from sqlalchemy import select

from app.extensions import db
from app.models import Achievement, UserAchievement
from app.models import Comment
from app.posts.models import Post


ACHIEVEMENTS = {
    "novice": ("Новачок", "Приєднався до клубу"),
    "reader": ("Уважний читач", "Відкрив першу книжкову справу"),
    "first_proof": ("Перший доказ", "Поділився першою теорією"),
    "experienced": ("Досвідчений детектив", "Розкрив чотири справи"),
    "master": ("Майстер розслідувань", "Розкрив вісім справ"),
}


def award_for_activity(user):
    counts = {
        "novice": True,
        "reader": db.session.scalar(select(Post.id).where(Post.author_id == user.id).limit(1)) is not None,
        "first_proof": db.session.scalar(select(Comment.id).where(Comment.author_id == user.id).limit(1)) is not None,
        "experienced": user.resolved_count >= 4,
        "master": user.resolved_count >= 8,
    }
    for code, eligible in counts.items():
        if not eligible:
            continue
        achievement = db.session.scalar(select(Achievement).where(Achievement.code == code))
        if achievement is None:
            name, description = ACHIEVEMENTS[code]
            achievement = Achievement(code=code, name=name, description=description)
            db.session.add(achievement)
            db.session.flush()
        exists = db.session.scalar(select(UserAchievement.id).where(UserAchievement.user_id == user.id, UserAchievement.achievement_id == achievement.id))
        if exists is None:
            db.session.add(UserAchievement(user_id=user.id, achievement_id=achievement.id))

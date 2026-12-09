from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Table, Text, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


POST_CATEGORIES = ("Детектив", "Трилер", "Кримінал", "Таємниця", "Інше")
COVER_CREDITS = {
    "demo-orient-express.png": ("КСД / Vivat", "https://vivat.com.ua/product/vbyvstvo-u-skhidnomu-ekspresi/"),
    "demo-sherlock-holmes.jpg": ("А-БА-БА-ГА-ЛА-МА-ГА", "https://store.ababahalamaha.com.ua/sherlock-holmes-volume-1"),
    "demo-surgeon.png": ("КСД / Vivat", "https://vivat.com.ua/product/khirurh/"),
}
case_tags = Table(
    "post_tags",
    db.metadata,
    Column("post_id", ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Post(db.Model):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    posted: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="Інше", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    author: Mapped[str] = mapped_column(String(80), nullable=False, default="Anonymous")
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    book_title: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    book_author: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    image_filename: Mapped[str | None] = mapped_column(String(255))
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="Середня", index=True)
    has_spoilers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    solved_comment_id: Mapped[int | None] = mapped_column(ForeignKey("comments.id", use_alter=True, name="fk_posts_solved_comment"), nullable=True)

    author_user: Mapped["User | None"] = relationship(back_populates="posts", foreign_keys=[author_id])
    comments: Mapped[list["Comment"]] = relationship(back_populates="post", foreign_keys="Comment.post_id", cascade="all, delete-orphan", order_by="Comment.created_at")
    likes: Mapped[list["Like"]] = relationship(back_populates="post", cascade="all, delete-orphan")
    bookmarks: Mapped[list["Bookmark"]] = relationship(back_populates="post", cascade="all, delete-orphan")
    tags: Mapped[list["Tag"]] = relationship(secondary=case_tags, back_populates="posts")
    solution: Mapped["Comment | None"] = relationship(foreign_keys=[solved_comment_id], post_update=True)

    @property
    def is_solved(self):
        return self.status == "solved"

    @property
    def cover_credit(self):
        return COVER_CREDITS.get(self.image_filename)

    def __repr__(self):
        return f"<Case {self.id}: {self.title!r}>"


class Tag(db.Model):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    posts: Mapped[list[Post]] = relationship(secondary=case_tags, back_populates="tags")

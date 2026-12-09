from flask_wtf import FlaskForm
from wtforms import BooleanField, FileField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional

from app.posts.models import POST_CATEGORIES


class PostForm(FlaskForm):
    title = StringField("Назва справи", validators=[DataRequired(), Length(max=150)])
    book_title = StringField("Книжка", validators=[DataRequired(), Length(max=180)])
    book_author = StringField("Автор книжки", validators=[DataRequired(), Length(max=120)])
    category = SelectField("Жанр", choices=[(item, item) for item in POST_CATEGORIES], validators=[DataRequired()])
    difficulty = SelectField("Складність", choices=[("Легка", "Легка"), ("Середня", "Середня"), ("Складна", "Складна")])
    content = TextAreaField("Опис загадки", validators=[DataRequired(), Length(min=30, max=12000)])
    tags = StringField("Теги", validators=[Optional(), Length(max=300)])
    image = FileField("Обкладинка або тематичне зображення")
    has_spoilers = BooleanField("Опис містить спойлери")
    submit = SubmitField("Опублікувати справу")


class CommentForm(FlaskForm):
    content = TextAreaField("Ваша теорія", validators=[DataRequired(), Length(min=2, max=3000)])
    parent_id = StringField()
    submit = SubmitField("Опублікувати теорію")


class DeletePostForm(FlaskForm):
    pass

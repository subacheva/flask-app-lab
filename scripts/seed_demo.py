from datetime import datetime, timedelta

from sqlalchemy import select

from app.extensions import db
from app.models import Achievement, Bookmark, Comment, Follow, Like, Notification, Profile, User, UserAchievement
from app.posts.models import Post, Tag


BOOKS = [
    ("Кімната зі східним вікном", "Агата Крісті", "Детектив", "Легка", "У маєтку зникає лист, хоча в коридорі чергував дворецький. Вікно було зачинене зсередини, а на підвіконні лежить сухий листок після нічної зливи. Хто мав час непомітно пройти повз охорону?"),
    ("Останній потяг до Единбурга", "Артур Конан Дойл", "Детектив", "Середня", "Пасажир залишив купе на станції, але його валіза приїхала до кінцевої. У квитку є прокол не тієї форми, що робить контролер. Який доказ свідчить, що власник валізи змінив маршрут раніше?"),
    ("Скляний архів", "Тесс Геррітсен", "Трилер", "Складна", "У лікарняному архіві замінили один аркуш, не торкнувшись печатки. Камери зафіксували трьох працівників, але тільки один знав, що старі папки пахнуть мигдальним милом. Чому запах видає підміну?"),
    ("Лист без адреси", "Аґата Крісті", "Таємниця", "Середня", "Запрошені отримали листи одним почерком, однак чорнило на двох конвертах висохло по-різному. Поштова скринька мала вузьку щілину. Хто міг підмінити запрошення, не відкриваючи конверт?"),
    ("Тінь на маяку", "Артур Конан Дойл", "Кримінал", "Легка", "Доглядач стверджує, що бачив сигнал о півночі. У журналі є запис про вимкнення світла, а на склі лишився слід кіптяви. Який предмет створив хибний сигнал?"),
    ("Дванадцятий ключ", "Тесс Геррітсен", "Трилер", "Складна", "У лабораторії відчинили сейф без пошкоджень. Ключі зберігалися окремо, але один співробітник завжди носив рукавички різної товщини. Як це допомогло визначити справжній ключ?"),
    ("Сніг на рукописі", "Дороті Л. Сеєрс", "Детектив", "Середня", "Рукопис знайшли біля каміна, хоча попіл ще був теплим. На підлозі немає слідів, але на сторінці є водяна пляма з кристалами солі. Звідки з’явився сніг?"),
    ("Годинник без стрілок", "Аґата Крісті", "Таємниця", "Складна", "Годинник зупинився на часі, коли свідок почув постріл. Майстер каже, що механізм не ламався, проте свідок наполягає на хвилині. Що саме він почув?"),
    ("Сад із чотирма доріжками", "Ентоні Горовіц", "Детектив", "Легка", "Після вечері садівник знайшов мокрі сліди тільки на сухій доріжці. Всі гості мали однакові черевики, але один ніс парасолю. Чому це алібі виявилося підозрілим?"),
    ("Запис із палати сім", "Тесс Геррітсен", "Кримінал", "Складна", "У записі чути три удари, хоча медсестра пам’ятає чотири. Фоновий шум змінюється лише між другим і третім. Яку послідовність подій приховує монтаж?"),
    ("Портрет у синій рамці", "Аґата Крісті", "Таємниця", "Середня", "Портрет повернули до стіни перед зникненням прикраси. На рамці пил лежить рівно, а на цвяху є свіжа подряпина. Хто знав, що прикрасу сховали за полотном?"),
    ("Код на полях", "Артур Конан Дойл", "Детектив", "Складна", "На полях старого роману з’явилися позначки, схожі на коректуру. Вони повторюються лише біля діалогів одного персонажа. Як текст підказує порядок цифр?"),
    ("Порожня каюта", "Рут Ренделл", "Трилер", "Середня", "Каюта здається порожньою, але лічильник води показав нічне використання. Кран сухий, рушник чистий. Яка звичка пасажира залишила вимірюваний слід?"),
    ("Чорнильний відбиток", "Дороті Л. Сеєрс", "Детектив", "Легка", "Усі підписали протокол синім чорнилом, але на звороті сторінки є фіолетовий відбиток. Підпис наче справжній. Коли документ підмінили?"),
    ("Кав'ярня на розі", "Джон Діксон Карр", "Кримінал", "Складна", "Свідок описав дзвінок дверей, але кав’ярня була зачинена. Поруч працював ремонтник, який перевіряв старий механізм. Чому його розклад спростовує покази?"),
    ("Фотографія до світанку", "Тесс Геррітсен", "Трилер", "Середня", "На знімку годинник показує 5:10, хоча фотограф стверджує, що знімав після сходу сонця. Тінь від ліхтаря падає в протилежний бік. Яка деталь підказує справжній час?"),
    ("П’ять нот у тиші", "Аґата Крісті", "Таємниця", "Легка", "Музикант зіграв п’ять нот, а свідок згадав лише чотири. Піаніно було розладнане на одну клавішу. Чому помилка в ноті підтверджує його присутність?"),
    ("Карта без півночі", "Артур Конан Дойл", "Детектив", "Складна", "На карті немає позначки півночі, проте всі стрілки вказують на один будинок. Креслення зроблено двома олівцями. Хто додав останню підказку?"),
]

NAMES = ["marko", "sofiia", "lev", "marta", "ostap", "iryna", "taras", "zlata", "nazar"]
DISPLAY_NAMES = ["Марко", "Софія", "Лев", "Марта", "Остап", "Ірина", "Тарас", "Злата", "Назар"]
LEGACY_NAMES = ["марко", "софія", "лев", "марта", "остап", "ірина", "тарас", "злата", "назар"]


def seed_demo():
    users = []
    for index, name in enumerate(NAMES):
        username = f"{name.lower()}_detective"
        user = db.session.scalar(select(User).where(User.username == username))
        if user is None:
            user = db.session.scalar(select(User).where(User.username == f"{LEGACY_NAMES[index]}_detective"))
            if user:
                user.username = username
                user.email = "curator@example.com" if index == 0 else f"reader{index}@example.com"
        if user is None:
            user = User(username=username, email="curator@example.com" if index == 0 else f"reader{index}@example.com", bio=f"Читаю детективи й шукаю докази між рядками. Улюблений автор — {BOOKS[index % len(BOOKS)][1]}.", favorite_genres="Детектив, Таємниця", favorite_authors=BOOKS[index % len(BOOKS)][1], is_admin=index == 0, email_notifications=False)
            user.set_password("BookCircle2026!")
            db.session.add(user)
            db.session.flush()
            db.session.add(Profile(user_id=user.id, display_name=DISPLAY_NAMES[index]))
        else:
            user.email_notifications = False
            profile = db.session.scalar(select(Profile).where(Profile.user_id == user.id))
            if profile is None:
                db.session.add(Profile(user_id=user.id, display_name=DISPLAY_NAMES[index]))
            else:
                profile.display_name = DISPLAY_NAMES[index]
        users.append(user)
    admin = users[0]
    admin.email = "curator@example.com"
    admin.is_admin = True
    for index, data in enumerate(BOOKS):
        title, book_author, genre, difficulty, content = data
        post = db.session.scalar(select(Post).where(Post.title == title))
        if post is None:
            author = users[index % len(users)]
            post = Post(title=title, book_title=title, book_author=book_author, category=genre, difficulty=difficulty, content=f"<p>{content}</p>", author=author.username, author_id=author.id, posted=datetime.utcnow() - timedelta(days=index * 2), has_spoilers=index % 4 == 0, status="solved" if index % 3 == 0 else "open")
            db.session.add(post)
            db.session.flush()
        for n, theory in enumerate(("Зверніть увагу на час: він не збігається з показами свідка.", "Можливо, ключова деталь не предмет, а звичка людини, яка його залишила.")):
            comment = db.session.scalar(select(Comment).where(Comment.post_id == post.id, Comment.content == theory))
            if comment is None:
                author = users[(index + n + 2) % len(users)]
                comment = Comment(post_id=post.id, author_id=author.id, content=f"<p>{theory}</p>", created_at=post.posted + timedelta(hours=n + 1))
                db.session.add(comment)
                db.session.flush()
                if post.status == "solved" and n == 1:
                    post.solved_comment_id = comment.id
        tag_name = genre.lower()
        tag = db.session.scalar(select(Tag).where(Tag.name == tag_name))
        if tag is None:
            tag = Tag(name=tag_name)
            db.session.add(tag)
        if tag not in post.tags:
            post.tags.append(tag)
    for index, user in enumerate(users[1:], start=1):
        if not db.session.scalar(select(Follow.id).where(Follow.follower_id == user.id, Follow.followed_id == admin.id)):
            db.session.add(Follow(follower_id=user.id, followed_id=admin.id))
        posts = db.session.scalars(select(Post).order_by(Post.id).limit(4)).all()
        for post in posts[:2]:
            if not db.session.scalar(select(Like.id).where(Like.user_id == user.id, Like.post_id == post.id)):
                db.session.add(Like(user_id=user.id, post_id=post.id))
        if posts and not db.session.scalar(select(Bookmark.id).where(Bookmark.user_id == user.id, Bookmark.post_id == posts[0].id)):
            db.session.add(Bookmark(user_id=user.id, post_id=posts[0].id))
    for code, name, description in [("novice", "Новачок", "Приєднався до клубу"), ("reader", "Уважний читач", "Знайшов важливу книжкову деталь"), ("first_proof", "Перший доказ", "Опублікував першу теорію"), ("experienced", "Досвідчений детектив", "Розкрив чотири справи"), ("master", "Майстер розслідувань", "Розкрив вісім справ")]:
        achievement = db.session.scalar(select(Achievement).where(Achievement.code == code))
        if achievement is None:
            achievement = Achievement(code=code, name=name, description=description)
            db.session.add(achievement)
            db.session.flush()
        for user in users:
            achieved = code == "novice" or code == "reader" and len(user.posts) >= 1 or code == "first_proof" and len(user.comments) >= 1 or code == "experienced" and user.resolved_count >= 4 or code == "master" and user.resolved_count >= 8
            if achieved and not db.session.scalar(select(UserAchievement.id).where(UserAchievement.user_id == user.id, UserAchievement.achievement_id == achievement.id)):
                db.session.add(UserAchievement(user_id=user.id, achievement_id=achievement.id))
    db.session.commit()
    print(f"Demo community ready: {len(users)} accounts, {len(BOOKS)} cases")

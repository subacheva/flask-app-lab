from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

from sqlalchemy import select
from PIL import Image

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
LEGACY_DEMO_THEORIES = (
    "Зверніть увагу на час: він не збігається з показами свідка.",
    "Можливо, ключова деталь не предмет, а звичка людини, яка його залишила.",
)
DEMO_THEORIES = [
    (
        "Перевірте, чи збігається номер зниклого конверта з місцем, де пасажир нібито лишив купе.",
        "Сухий листок на підвіконні міг потрапити туди ще до зливи; важливіше, чи є на ньому пил із коридору.",
    ),
    (
        "Якщо потяг не зупинявся, валіза могла приїхати окремо від власника; звірмо багажні бирки й час.",
        "Нестандартний прокол на квитку схожий на слід іншого компостера, а не на доказ посадки саме на цій станції.",
    ),
    (
        "Мигдальне мило видає не доступ до архіву, а людину, яка знала, чим обробляють старі папки.",
        "Якщо пломба ціла, підміну могли зробити ще під час видачі папки; перевірте журнал переміщень.",
    ),
    (
        "Однаковий почерк не доводить одного відправника: порівняйте нахил літер із двох конвертів.",
        "Вузька щілина поштової скриньки могла зігнути лист; різний час висихання чорнила підкаже, який конверт відкривали.",
    ),
    (
        "Запис у журналі про вимкнене світло суперечить сигналу: можливо, спостерігач бачив відбиття, а не маяк.",
        "Сажа на склі має бути з внутрішнього боку, якщо її залишив механізм лампи; це можна перевірити без здогадів.",
    ),
    (
        "Рукавичка товстішої долоні могла приховати подряпину від ключа, але мала б залишити інший відбиток на металі.",
        "Порівняйте пил у замковій щілині з ключами: сейф могли відкрити копією, а оригінали лишили недоторканими.",
    ),
    (
        "Якщо попіл біля каміна ще теплий, рукопис принесли після розпалювання; сніг не міг розтанути на сторінці раніше.",
        "Кристали солі більше схожі на слід із мокрого взуття чи дороги, ніж на сніг із подвір'я.",
    ),
    (
        "Зупинений годинник показує час події лише тоді, коли його ніхто не переводив після пострілу.",
        "Майстер підтвердить механізм, але не стрілки: шукайте на корпусі слід, що пояснить їхнє зняття.",
    ),
    (
        "Мокрі сліди на сухій доріжці могли лишити не черевики, а парасоля, з якої стікала вода.",
        "Порівняйте напрямок крапель із напрямком слідів: так стане зрозуміло, чи людина йшла до будинку, чи від нього.",
    ),
    (
        "Якщо між другим і третім ударом змінився фоновий шум, запис могли склеїти саме в цій паузі.",
        "Перевірте довжину проміжків між ударами: четвертий звук медсестра могла сприйняти як відлуння.",
    ),
    (
        "Свіжа подряпина на цвяху вказує, що раму знімали; рівний пил міг залишитися на самому портреті.",
        "Якщо прикраса зникла після того, як картину повернули до стіни, перевірте простір між полотном і підкладкою.",
    ),
    (
        "Позначки повторюються біля реплік одного персонажа — можливо, це не коректура, а спосіб передати сигнал.",
        "Порівняйте натиск олівця на полях із почерком у рукописі: автор виправлень міг мати доступ до чужого примірника.",
    ),
    (
        "Лічильник води фіксує рух, хоча кран сухий; перевірте, чи не користувалися зливним бачком.",
        "Чистий рушник суперечить нічному візиту: можливо, вода була потрібна не пасажиру, а тому, хто заходив до каюти.",
    ),
    (
        "Фіолетовий відбиток на звороті протоколу міг лишитися під час перегортання сторінки до підписання.",
        "Порівняйте послідовність підписів: той, чий підпис починається зі схожого штриха, міг торкнутися аркуша першим.",
    ),
    (
        "Дзвінок дверей міг відтворити несправний механізм, а не відвідувач; перевірте, коли ремонтник востаннє його запускав.",
        "Якщо кав'ярня була замкнена, свідок міг почути дзвінок із сусіднього входу й помилитися з напрямком звуку.",
    ),
    (
        "Час на годиннику фотоапарата не обов'язково точний; напрямок тіні допоможе встановити, коли зробили знімок.",
        "Якщо тінь ліхтаря падає проти заявленого напрямку сонця, фотографію могли перевернути під час проявлення.",
    ),
    (
        "П'ята нота могла прозвучати через розладнану клавішу, навіть якщо музикант її не натискав.",
        "Попросіть свідка наспівати мелодію без піаніно: так стане ясно, чи він забув ноту, чи почув сторонній звук.",
    ),
    (
        "Два олівці могли лишити різні стрілки: зіставте колір графіту й натиск на перехрестях.",
        "Якщо всі позначки ведуть до одного будинку, останню могли додати після того, як карту вже склали.",
    ),
]

COVER_ASSETS = {
    "demo-orient-express.png": {
        "url": "https://vivat.com.ua/storage/1.d/files/f/4/f4ae66de_vbivstvo-u-sxidnomu-ekspresi.png",
        "source": "https://vivat.com.ua/product/vbyvstvo-u-skhidnomu-ekspresi/",
        "publisher": "КСД через Vivat",
    },
    "demo-sherlock-holmes.jpg": {
        "url": "https://s.ababahalamaha.com.ua/images/800x800/sherlock-holmes-volume-one.jpg",
        "source": "https://store.ababahalamaha.com.ua/sherlock-holmes-volume-1",
        "publisher": "А-БА-БА-ГА-ЛА-МА-ГА",
    },
    "demo-surgeon.png": {
        "url": "https://vivat.com.ua/storage/1.d/files/1/4/14f01e15_1.png",
        "source": "https://vivat.com.ua/product/khirurh/",
        "publisher": "КСД через Vivat",
    },
}

FEATURED_CASES = {
    BOOKS[0][0]: {
        "title": "Купе без слідів",
        "book_title": "Вбивство у «Східному експресі»",
        "book_author": "Аґата Крісті",
        "content": "Після нічної зупинки потяга в засніженому перевалі з купе зникає конверт із квитками. Двері були замкнені зсередини, а на снігу під вікном немає слідів. Провідник чув кроки в коридорі, але бачив лише пасажирів, які стверджують, що не виходили. Яка деталь допоможе встановити, хто міг непомітно потрапити до купе?",
        "image_filename": "demo-orient-express.png",
    },
    BOOKS[1][0]: {
        "title": "Сліди, що зникли на платформі",
        "book_title": "Шерлок Голмс: повне видання у двох томах. Том 1",
        "book_author": "Артур Конан Дойл",
        "content": "Після крадіжки рукопису на мокрій платформі лишилися сліди лише від одного черевика. Свідок запевняє, що підозрюваний сів у потяг, який того вечора не зупинявся на станції. У кишені чергового знайшли розклад із виправленим часом. Який факт перевірити першим, щоб відділити помилкове свідчення від справжньої підказки?",
        "image_filename": "demo-sherlock-holmes.jpg",
    },
    BOOKS[2][0]: {
        "title": "Аркуш, якого не торкались",
        "book_title": "Хірург",
        "book_author": "Тесс Ґеррітсен",
        "content": "У лікарняному архіві зник один аркуш із журналу чергувань. Пломба на шафі ціла, а журнал видачі ключів показує трьох працівників. На сусідньому аркуші залишився відбиток рукавички, якої немає серед речових доказів. Яка послідовність перевірок допоможе з'ясувати, коли саме зник документ?",
        "image_filename": "demo-surgeon.png",
    },
}


def download_demo_covers():
    cover_dir = Path(__file__).resolve().parents[1] / "app" / "static" / "uploads" / "cases"
    cover_dir.mkdir(parents=True, exist_ok=True)
    for filename, details in COVER_ASSETS.items():
        destination = cover_dir / filename
        if destination.is_file():
            continue
        try:
            request = Request(details["url"], headers={"User-Agent": "BookCircle/1.0"})
            with urlopen(request, timeout=20) as response:
                data = response.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise ValueError("cover exceeds 8 MB")
            with Image.open(BytesIO(data)) as image:
                image.verify()
            destination.write_bytes(data)
        except Exception as error:
            print(f"Cover download skipped for {filename}: {error}")
LEGACY_NAMES = ["марко", "софія", "лев", "марта", "остап", "ірина", "тарас", "злата", "назар"]


def seed_demo():
    download_demo_covers()
    users = []
    demo_posts = []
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
        featured = FEATURED_CASES.get(title)
        display_title = featured["title"] if featured else title
        post = db.session.scalar(select(Post).where(Post.title.in_([title, display_title])))
        if post is None:
            author = users[index % len(users)]
            post = Post(title=display_title, book_title=featured["book_title"] if featured else title, book_author=featured["book_author"] if featured else book_author, category=genre, difficulty=difficulty, content=f"<p>{featured['content'] if featured else content}</p>", image_filename=featured["image_filename"] if featured else None, author=author.username, author_id=author.id, posted=datetime.utcnow() - timedelta(days=index * 2), has_spoilers=index % 4 == 0, status="solved" if index % 3 == 0 else "open")
            db.session.add(post)
            db.session.flush()
        if featured:
            post.title = featured["title"]
            post.book_title = featured["book_title"]
            post.book_author = featured["book_author"]
            post.content = f"<p>{featured['content']}</p>"
            post.image_filename = featured["image_filename"]
        demo_posts.append(post)
        for n, theory in enumerate(DEMO_THEORIES[index]):
            comment = db.session.scalar(select(Comment).where(Comment.post_id == post.id, Comment.content == f"<p>{theory}</p>"))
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
    demo_user_ids = [user.id for user in users]
    legacy_theory_html = [f"<p>{theory}</p>" for theory in LEGACY_DEMO_THEORIES]
    demo_theory_html = [f"<p>{theory}</p>" for case_theories in DEMO_THEORIES for theory in case_theories]
    for index, post in enumerate(demo_posts):
        legacy_comments = db.session.scalars(select(Comment).where(Comment.post_id == post.id, Comment.author_id.in_(demo_user_ids), Comment.parent_id.is_(None), Comment.content.in_(legacy_theory_html))).all()
        legacy_solution = any(comment.id == post.solved_comment_id for comment in legacy_comments)
        for comment in legacy_comments:
            db.session.delete(comment)
        if legacy_solution:
            post.solved_comment_id = None
        seeded_comments = db.session.scalars(select(Comment).where(Comment.post_id == post.id, Comment.author_id.in_(demo_user_ids), Comment.parent_id.is_(None), Comment.content.in_(demo_theory_html)).order_by(Comment.id)).all()
        grouped_comments = {}
        for comment in seeded_comments:
            grouped_comments.setdefault((comment.author_id, comment.content), []).append(comment)
        for group in grouped_comments.values():
            keeper = next((comment for comment in group if comment.id == post.solved_comment_id), group[0])
            for comment in group:
                if comment.id != keeper.id:
                    db.session.delete(comment)
        if post.status == "solved" and legacy_solution:
            solution = db.session.scalar(select(Comment).where(Comment.post_id == post.id, Comment.content == f"<p>{DEMO_THEORIES[index][1]}</p>"))
            if solution is not None:
                post.solved_comment_id = solution.id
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

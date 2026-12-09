from tests.conftest import login
from tests.test_book_circle import add_case


def test_posts_blueprint_is_the_book_circle_case_archive(client, app, users):
    login(client)
    add_case(client, "Archive Regression Case")
    response = client.get("/post")
    assert response.status_code == 200
    assert b"Archive Regression Case" in response.data
    assert client.get("/post/1").status_code == 200


def test_case_mutations_require_authentication(client):
    assert client.get("/post/create").status_code == 302
    assert client.post("/post/1/delete").status_code == 302

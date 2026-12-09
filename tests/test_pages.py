def test_book_circle_homepage_and_legacy_pages(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Книжкове коло".encode() in response.data
    assert b"site-header" in response.data
    assert client.get("/resume").status_code == 200
    assert client.get("/contacts").status_code == 200

from test_search_api import client, search_db


def test_map_and_address(client):
    result = client.get("/api/city/map")
    assert result.status_code == 200
    data = result.json()
    assert data["points"]["46/0"]["name"] == "ЖК Сункар"
    assert len(data["roads"]) >= 250
    found = client.post("/api/city/addresses", json={"q": "Абилкайыр Хана 101А"})
    assert found.json()[0]["pos"][0] > 57
    assert client.post("/api/city/addresses", json={"q": ""}).status_code == 422

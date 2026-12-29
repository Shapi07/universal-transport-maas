from test_rest_foundation import checkout_payload, login
from test_search_api import client, search_db


def test_incident_desk(client):
    admin = login(client, "admin")
    passenger = login(client, "passenger")
    url = "/api/admin/incidents"
    for headers in (passenger, login(client, "operator")):
        assert client.get(url, headers=headers).status_code == 403

    def find(**params):
        response = client.get(url, headers=admin, params=params)
        assert response.status_code == 200, response.text
        return response.json()["items"]

    body = checkout_payload(client)
    item = client.post("/api/bookings", headers=passenger, json=body).json()
    row, = find(q=item["booking_reference"].lower())
    assert row["id"] == item["id"]
    assert row["paid_cents"] == 85000
    assert "qr_code_payload" not in row and "passenger_name" not in row
    assert not find(q="MAAS-1900-0001")
    assert not find(state="affected")
    train = row["legs"][1]
    assert train["active_count"] == 1
    result = client.post(f"/api/segments/{train['id']}/disruption", headers=admin,
                         json={"delay_minutes": 30, "reason": "Demo"})
    assert result.json()["impacted_bookings_count"] == 1
    assert result.json()["rescheduled_taxis_count"] == 1
    affected, = find(state="affected")
    assert affected["legs"][1]["pickup"] != train["pickup"]
    assert affected["legs"][2]["mode"] == "TAXI"
    assert affected["legs"][2]["pickup"] != row["legs"][2]["pickup"]
    assert not find(before=row["id"])
    assert not find(q="bad-id")
    assert not find(state="missed")
    cancel = client.post(f"/api/segments/{train['id']}/disruption", headers=admin,
                         json={"delay_minutes": 1, "reason": "Cancelled", "cancelled": True})
    assert cancel.json()["success"]
    assert find(state="missed")[0]["id"] == row["id"]
    for _ in range(2):
        response = client.post(f"/api/bookings/{row['id']}/cancel", headers=admin)
        assert response.json()["refund_cents"] == 85000
    assert not find(state="affected")
    assert find(q=row["id"])[0]["refund_cents"] == 85000
    assert find(state="cancelled")[0]["legs"][1]["active_count"] == 0
    assert client.get("/api/wallet", headers=passenger).json()["balance_cents"] == 5000000

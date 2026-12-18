from test_search_api import client, search_db
from test_rest_foundation import login

account = dict(email="rider@example.test", password="a-test-password")


def sign(client):
    token = client.post("/api/auth/login", json=account).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_profile_sessions(client):
    client.post("/api/auth/register", json=dict(account, name="Test"))
    a, b = sign(client), sign(client)
    path = "/api/auth/profile"
    assert client.put(path, headers=a, json=dict(name="Dana", avatar="bus")).status_code == 200
    data = client.get(path, headers=b).json()
    assert data["avatar"] == "bus" and len(data["sessions"]) == 2
    me = client.get("/api/auth/me", headers=b).json()
    assert (me["name"], me["avatar"]) == ("Dana", "bus")
    assert client.delete("/api/auth/sessions", headers=b).json()["revoked"] == 1
    assert client.get(path, headers=a).status_code == 401
    assert client.get(path, headers=b).status_code == 200
    demo = login(client, "passenger")
    assert client.put(path, headers=demo, json=dict(name="A", avatar="bus")).status_code == 403


def test_mail(client, monkeypatch):
    from app.services import accounts
    sent = []
    monkeypatch.setattr(accounts, "send_code", lambda email, purpose, code: sent.append(code))
    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setenv("MAIL_FROM", "app@example.test")
    client.post("/api/auth/register", json=dict(account, name="Test"))
    h = sign(client)
    post = lambda path, **body: client.post("/api/auth/"+path, json=body, headers=h)
    assert post("verify/request").is_success
    assert post("verify", code=sent[0]).is_success
    assert client.get("/api/auth/profile", headers=h).json()["verified"]
    assert post("reset/request", email=account["email"]).json() == post("reset/request", email="x@y.test").json()
    post("reset/request", email=account["email"])
    assert len(sent) == 2
    payload = dict(email=account["email"], password="a-new-password", code=sent[-1])
    assert post("reset", **dict(payload, code=sent[0])).status_code == 400
    assert post("reset", **payload).is_success
    assert post("reset", **payload).status_code == 400
    assert client.get("/api/auth/me", headers=h).status_code == 401
    assert client.post("/api/auth/login", json=account).status_code == 401
    assert client.post("/api/auth/login", json=dict(account,password=payload["password"])).is_success


def test_google(client, monkeypatch):
    from app.services import accounts
    google = lambda: client.post("/api/auth/google", json={"credential":"signed"})
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert google().status_code == 503
    monkeypatch.setenv("GOOGLE_CLIENT_ID","client")
    claims = dict(sub="123",email="test@gmail.com",email_verified=False)
    monkeypatch.setattr(accounts, "google_claims", lambda token, audience: claims)
    assert google().status_code == 401
    claims["email_verified"] = True
    for _ in range(2):
        assert google().json()["token"]
    token = google().json()["token"]
    assert client.post("/api/auth/recovery-key", headers={"Authorization": "Bearer " + token},
                       json={"password": "anything"}).status_code == 403
    claims["sub"] = "other"
    assert google().status_code == 409


def test_signed_google_token(client, monkeypatch):
    """Verify a real signature locally with an ephemeral issuer certificate."""
    import json
    import time
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from google.auth import crypt, jwt
    from app.services import accounts

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "test")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(1)
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(minutes=10)).sign(key, hashes.SHA256()))
    pem = cert.public_bytes(serialization.Encoding.PEM).decode()
    response = SimpleNamespace(status=200, data=json.dumps({"key": pem}).encode())
    monkeypatch.setattr(accounts, "Request", lambda: lambda *args, **kw: response)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "web")
    signer = crypt.RSASigner.from_string(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ), key_id="key")
    stamp = int(time.time())
    claims = dict(iss="https://accounts.google.com", aud="web", iat=stamp, exp=stamp+300,
                  sub="12345", email="signed@example.test", email_verified=True)

    def exchange(**changes):
        credential = jwt.encode(signer, dict(claims, **changes)).decode()
        return client.post("/api/auth/google", json={"credential": credential})

    assert exchange(aud="different-app").status_code == 401
    assert exchange(iss="https://example.test").status_code == 401
    assert exchange(iat=stamp-500, exp=stamp-100).status_code == 401
    assert exchange().status_code == 200


def test_recovery_key(client, monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    client.post("/api/auth/register", json=dict(account, name="Test"))
    h = sign(client)
    path = "/api/auth/recovery-key"
    def issue(password):
        return client.post(path, headers=h, json={"password": password})
    assert issue("wrong").status_code == 400
    first = issue(account["password"])
    assert first.headers["cache-control"] == "no-store"
    key = issue(account["password"]).json()["key"]
    def reset(code):
        return client.post("/api/auth/recover", json=dict(email=account["email"],
                           password="a-new-password", code=code))
    assert reset(first.json()["key"]).status_code == 400
    assert reset(key).is_success
    assert reset(key).status_code == 400
    assert client.get("/api/auth/me", headers=h).status_code == 401
    assert client.post("/api/auth/login", json=account).status_code == 401
    login_data = dict(account, password="a-new-password")
    token = client.post("/api/auth/login", json=login_data).json()["token"]
    profile = client.get("/api/auth/profile", headers={"Authorization": "Bearer " + token}).json()
    assert not profile["verified"] and not profile["has_key"]
    assert client.post(path, headers=login(client, "passenger"), json={"password":"x"}).status_code == 403

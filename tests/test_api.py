import pytest
from fastapi.testclient import TestClient

import src.app as app_module


@pytest.fixture
def client(monkeypatch):
    activities = {
        "Chess Club": {
            "description": "Play chess",
            "schedule": "Fridays",
            "max_participants": 3,
            "participants": ["existing@mergington.edu"],
        },
        "Art Club": {
            "description": "Make art",
            "schedule": "Wednesdays",
            "max_participants": 2,
            "participants": [],
        },
    }
    monkeypatch.setattr(app_module, "activities", activities)
    with TestClient(app_module.app) as test_client:
        yield test_client


def test_root_redirects_to_static_index(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "/static/index.html"
    assert client.get(response.headers["location"]).status_code == 200


def test_get_activities_returns_activity_details(client):
    response = client.get("/activities")

    assert response.status_code == 200
    assert response.json()["Chess Club"] == {
        "description": "Play chess",
        "schedule": "Fridays",
        "max_participants": 3,
        "participants": ["existing@mergington.edu"],
    }
    assert response.json()["Art Club"]["participants"] == []


def test_signup_and_unregister_update_activities(client):
    email = "new+student@mergington.edu"

    signup = client.post("/activities/Art%20Club/signup", params={"email": email})
    assert signup.status_code == 200
    assert signup.json() == {"message": f"Signed up {email} for Art Club"}
    assert client.get("/activities").json()["Art Club"]["participants"] == [email]

    unregister = client.delete(
        "/activities/Art%20Club/participants", params={"email": email}
    )
    assert unregister.status_code == 200
    assert unregister.json() == {"message": f"Unregistered {email} from Art Club"}
    assert client.get("/activities").json()["Art Club"]["participants"] == []


def test_duplicate_signup_does_not_change_participants(client):
    response = client.post(
        "/activities/Chess%20Club/signup",
        params={"email": "existing@mergington.edu"},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Student already signed up for this activity"}
    assert client.get("/activities").json()["Chess Club"]["participants"] == [
        "existing@mergington.edu"
    ]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/activities/Missing/signup"),
        ("DELETE", "/activities/Missing/participants"),
    ],
)
def test_unknown_activity_returns_not_found(client, method, path):
    response = client.request(method, path, params={"email": "student@mergington.edu"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Activity not found"}


def test_unregister_unknown_participant_does_not_change_participants(client):
    response = client.delete(
        "/activities/Chess%20Club/participants",
        params={"email": "missing@mergington.edu"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Student is not signed up for this activity"}
    assert client.get("/activities").json()["Chess Club"]["participants"] == [
        "existing@mergington.edu"
    ]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/activities/Chess%20Club/signup"),
        ("DELETE", "/activities/Chess%20Club/participants"),
    ],
)
def test_missing_email_is_rejected(client, method, path):
    response = client.request(method, path)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "email"]

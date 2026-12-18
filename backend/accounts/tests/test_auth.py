import json
from pathlib import Path

import pytest
from django.core.cache import cache
from jsonschema import Draft202012Validator, FormatChecker
from rest_framework.test import APIClient

from accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reset_throttles():
    cache.clear()


@pytest.fixture
def users():
    return {
        role: User.objects.create_user(
            username=role.lower(),
            password="Synthetic-Only-123!",
            role=role,
            email=f"{role.lower()}@example.test",
        )
        for role in User.Role.values
    }


def login(client: APIClient, user: User) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login/",
        {"username": user.username, "password": "Synthetic-Only-123!"},
        format="json",
        HTTP_CLIENT_TYPE="mobile",
    )
    assert response.status_code == 200
    payload = response.json()
    spec = json.loads(
        (Path(__file__).parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
    )
    Draft202012Validator(spec["components"]["schemas"]["Token"]).validate(payload)
    return payload


def test_all_roles_login_and_read_own_profile(users):
    client = APIClient()
    spec = json.loads(
        (Path(__file__).parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
    )
    validator = Draft202012Validator(spec["components"]["schemas"]["User"])
    for role, user in users.items():
        tokens = login(client, user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = client.get("/api/v1/me/")
        assert response.status_code == 200
        assert response.json()["role"] == role
        validator.validate(response.json())


def test_non_admin_roles_are_denied_user_directory(users):
    client = APIClient()
    for role in [
        User.Role.LECTURER,
        User.Role.STUDENT_AFFAIRS,
        User.Role.STUDENT,
    ]:
        tokens = login(client, users[role])
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = client.get("/api/v1/users/")
        assert response.status_code == 403
        assert response.json()["code"] == "permission_denied"
        spec = json.loads(
            (Path(__file__).parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
        )
        Draft202012Validator(spec["components"]["schemas"]["Error"]).validate(response.json())


def test_admin_can_list_users(users):
    client = APIClient()
    tokens = login(client, users[User.Role.ADMIN])
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    response = client.get("/api/v1/users/")
    assert response.status_code == 200
    assert response.json()["count"] == 4


def test_admin_directory_returns_and_searches_recorded_student_name(users):
    student = users[User.Role.STUDENT]
    student.first_name = "Synthetic"
    student.last_name = "Student"
    student.save(update_fields=["first_name", "last_name"])

    admin = APIClient()
    admin.force_authenticate(users[User.Role.ADMIN])
    response = admin.get(
        "/api/v1/users/",
        {"role": User.Role.STUDENT, "search": "Synthetic Student"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    assert payload["results"][0]["name"] == "Synthetic Student"
    assert payload["results"][0]["username"] == student.username
    spec = json.loads(
        (Path(__file__).parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
    )
    Draft202012Validator(spec["components"]["schemas"]["AdminUser"]).validate(payload["results"][0])


def test_web_login_requires_csrf_and_never_returns_tokens(users):
    client = APIClient(enforce_csrf_checks=True)
    credentials = {
        "username": users[User.Role.STUDENT].username,
        "password": "Synthetic-Only-123!",
    }
    rejected = client.post(
        "/api/v1/auth/login/",
        credentials,
        format="json",
        HTTP_CLIENT_TYPE="web",
    )
    assert rejected.status_code == 403
    assert rejected.json()["code"] == "permission_denied"
    client.get("/api/v1/auth/csrf/")
    csrf = client.cookies["csrftoken"].value
    response = client.post(
        "/api/v1/auth/login/",
        credentials,
        format="json",
        HTTP_CLIENT_TYPE="web",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert response.status_code == 200
    assert set(response.json()) == {"user"}
    assert "access_token" in response.cookies
    assert "refresh_token" in response.cookies
    assert response.cookies["access_token"]["httponly"]


def test_role_change_revokes_existing_access_token(users):
    client = APIClient()
    user = users[User.Role.LECTURER]
    tokens = login(client, user)
    user.role = User.Role.STUDENT
    user.save()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert client.get("/api/v1/me/").status_code == 401


def test_native_refresh_is_single_use_and_logout_revokes_refresh(users):
    client = APIClient(enforce_csrf_checks=True)
    tokens = login(client, users[User.Role.STUDENT])
    refresh_url = "/api/v1/auth/refresh/"
    headers = {"format": "json", "HTTP_CLIENT_TYPE": "mobile"}
    rotated = client.post(refresh_url, {"refresh": tokens["refresh"]}, **headers)
    assert rotated.status_code == 200
    assert client.post(refresh_url, {"refresh": tokens["refresh"]}, **headers).status_code == 401
    refresh = {"refresh": rotated.json()["refresh"]}
    assert client.post("/api/v1/auth/logout/", refresh, **headers).status_code == 204
    assert client.post(refresh_url, refresh, **headers).status_code == 401


def test_cookie_writes_require_csrf_and_browser_cannot_select_mobile(users):
    client = APIClient(enforce_csrf_checks=True)
    admin = users[User.Role.ADMIN]
    credentials = {"username": admin.username, "password": "Synthetic-Only-123!"}
    url = "/api/v1/auth/login/"
    origin = "http://testserver"
    browser_mobile = client.post(
        url, credentials, format="json", HTTP_CLIENT_TYPE="mobile", HTTP_ORIGIN=origin
    )
    assert browser_mobile.status_code == 403
    client.get("/api/v1/auth/csrf/")
    response = client.post(
        url,
        credentials,
        format="json",
        HTTP_CLIENT_TYPE="web",
        HTTP_ORIGIN=origin,
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    assert response.status_code == 200
    assert client.get("/api/v1/me/").json()["id"] == str(admin.pk)
    target = users[User.Role.STUDENT]
    path = f"/api/v1/users/{target.pk}/"
    payload = {"email": "updated@example.test"}
    assert client.patch(path, payload, format="json", HTTP_ORIGIN=origin).status_code == 403
    csrf = client.cookies["csrftoken"].value
    assert (
        client.patch(
            path, payload, format="json", HTTP_ORIGIN=origin, HTTP_X_CSRFTOKEN=csrf
        ).status_code
        == 200
    )


def test_directory_filters_inactive_users_before_pagination(users):
    admin = APIClient()
    admin.force_authenticate(users[User.Role.ADMIN])
    for username in ("pilot_b", "pilot_a"):
        User.objects.create_user(
            username=username, email="pilot@example.test", role=User.Role.STUDENT, is_active=False
        )
    User.objects.create_user(
        username="pilot_active", email="pilot@example.test", role=User.Role.STUDENT
    )
    response = admin.get(
        "/api/v1/users/",
        {
            "search": "PILOT@",
            "role": User.Role.STUDENT,
            "is_active": "false",
            "page_size": 1,
        },
    )
    assert response.status_code == 200
    page = response.json()
    assert page["count"] == 2
    assert page["results"][0]["username"] == "pilot_a"
    assert page["results"][0]["is_active"] is False
    assert page["next"]
    assert admin.get("/api/v1/users/", {"role": "invalid"}).status_code == 400
    assert admin.get("/api/v1/users/", {"is_active": "invalid"}).status_code == 400


def test_admin_sets_pilot_password_and_revokes_previous_session(users):
    admin = APIClient()
    admin.force_authenticate(users[User.Role.ADMIN])
    credentials = {
        "username": "synthetic_pilot",
        "email": "synthetic_pilot@example.test",
        "role": User.Role.STUDENT,
        "password": "Synthetic-Only-123!",
    }
    created = admin.post("/api/v1/users/", credentials, format="json")
    assert created.status_code == 201
    payload = created.json()
    spec = json.loads(
        (Path(__file__).parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
    )
    Draft202012Validator(spec["components"]["schemas"]["AdminUser"]).validate(payload)
    assert "password" not in payload
    assert payload["has_usable_password"] is True

    user = User.objects.get(pk=payload["id"])
    pilot = APIClient()
    tokens = login(pilot, user)
    pilot.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    path = f"/api/v1/users/{user.pk}/"
    denied = pilot.patch(path, {"password": "Denied-Password-997!"}, format="json")
    assert denied.status_code == 403

    replacement = "Replacement-Only-456!"
    updated = admin.patch(path, {"password": replacement}, format="json")
    assert updated.status_code == 200
    assert "password" not in updated.json()
    assert pilot.get("/api/v1/me/").status_code == 401
    user.refresh_from_db()
    assert user.check_password(replacement)

    invalid = admin.patch(path, {"password": "password", "is_active": False}, format="json")
    assert invalid.status_code == 400
    assert "password" in invalid.json()["fields"]
    user.refresh_from_db()
    assert user.is_active

    credentials.pop("password")
    credentials["username"] = "synthetic_legacy"
    legacy = admin.post("/api/v1/users/", credentials, format="json")
    assert legacy.status_code == 201
    assert legacy.json()["has_usable_password"] is False


def test_admin_creates_student_account_with_roll_number_and_no_email(users):
    admin = APIClient()
    admin.force_authenticate(users[User.Role.ADMIN])
    spec = json.loads(
        (Path(__file__).parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
    )
    request = {
        "username": "SYN-2CS-099",
        "full_name": "Synthetic Student",
        "role": User.Role.STUDENT,
        "password": "Synthetic-Roll-123!",
    }
    Draft202012Validator(spec["components"]["schemas"]["UserCreate"]).validate(request)
    response = admin.post("/api/v1/users/", request, format="json")

    assert response.status_code == 201, response.data
    payload = response.json()
    Draft202012Validator(
        spec["components"]["schemas"]["AdminUser"], format_checker=FormatChecker()
    ).validate(payload)
    assert payload["username"] == "SYN-2CS-099"
    assert payload["name"] == "Synthetic Student"
    assert payload["email"] == ""
    assert payload["role"] == User.Role.STUDENT

    Draft202012Validator(spec["components"]["schemas"]["UserPatch"]).validate(
        {"full_name": "Renamed Synthetic Student"}
    )
    updated = admin.patch(
        f"/api/v1/users/{payload['id']}/",
        {"full_name": "Renamed Synthetic Student"},
        format="json",
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed Synthetic Student"

"""Tests for Anne Seow's Recipe Book V1–V4."""

import io
import os
import tempfile
from unittest.mock import patch

import pytest

TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c6300010000050001000d0a2db40000000049454e44ae426082"
)

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "AdminPass123!"
FAMILY_EMAIL = "family@example.com"
FAMILY_PASSWORD = "FamilyPass123!"


@pytest.fixture
def app_instance():
    upload_dir = tempfile.mkdtemp()
    instance_dir = tempfile.mkdtemp()
    test_db = os.path.join(instance_dir, "test.db")

    os.environ["OCR_API_KEY"] = "test-key"
    os.environ["DATABASE_URL"] = f"sqlite:///{test_db}"
    os.environ.pop("ADMIN_EMAIL", None)
    os.environ.pop("ADMIN_INITIAL_PASSWORD", None)

    from app import create_app
    from extensions import db
    from models.user import ROLE_ADMIN, ROLE_FAMILY
    from services.auth_service import create_user

    flask_app = create_app()
    flask_app.config.update(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-secret-key",
            "UPLOAD_FOLDER": upload_dir,
        }
    )

    with flask_app.app_context():
        db.drop_all()
        db.create_all()
        create_user(ADMIN_EMAIL, ADMIN_PASSWORD, role=ROLE_ADMIN, must_change_password=False)
        create_user(FAMILY_EMAIL, FAMILY_PASSWORD, role=ROLE_FAMILY, must_change_password=False)

    flask_app.config["RATELIMIT_ENABLED"] = False

    yield flask_app

    with flask_app.app_context():
        db.drop_all()


@pytest.fixture
def client(app_instance):
    return app_instance.test_client()


def login(client, email, password):
    return client.post(
        "/login",
        data={"email": email, "password": password, "submit": "Log in"},
        follow_redirects=True,
    )


def logout(client):
    return client.post("/logout", follow_redirects=True)


def _upload_png(client, field_name, route, **extra_fields):
    data = {
        field_name: (io.BytesIO(TINY_PNG), "test.png"),
        **extra_fields,
    }
    return client.post(route, data=data, content_type="multipart/form-data")


class TestAuthentication:
    def test_login_success(self, client):
        response = login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
        assert response.status_code == 200
        assert b"Recipe Book" in response.data
        assert b"Private family login" not in response.data

    def test_login_invalid_credentials(self, client):
        response = client.post(
            "/login",
            data={"email": ADMIN_EMAIL, "password": "wrong-password", "submit": "Log in"},
        )
        assert response.status_code == 200
        assert b"Invalid email or password" in response.data

    def test_disabled_user_cannot_login(self, client, app_instance):
        from extensions import db
        from models.user import User

        with app_instance.app_context():
            user = User.query.filter_by(email=FAMILY_EMAIL).first()
            user.is_active = False
            db.session.commit()

        response = client.post(
            "/login",
            data={"email": FAMILY_EMAIL, "password": FAMILY_PASSWORD, "submit": "Log in"},
        )
        assert b"disabled" in response.data.lower()

    def test_logout(self, client):
        login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
        response = logout(client)
        assert response.status_code == 200
        assert b"logged out" in response.data.lower()

    def test_protected_page_redirects_to_login(self, client):
        response = client.get("/")
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]

    def test_passwords_are_hashed(self, app_instance):
        from models.user import User

        with app_instance.app_context():
            user = User.query.filter_by(email=ADMIN_EMAIL).first()
            assert user.password_hash != ADMIN_PASSWORD
            assert user.check_password(ADMIN_PASSWORD)


class TestAuthorisation:
    def test_family_user_cannot_access_admin(self, client):
        login(client, FAMILY_EMAIL, FAMILY_PASSWORD)
        response = client.get("/admin/users")
        assert response.status_code == 403

    def test_authenticated_user_can_access_recipes(self, client):
        login(client, FAMILY_EMAIL, FAMILY_PASSWORD)
        response = client.get("/")
        assert response.status_code == 200

    def test_unauthenticated_user_cannot_access_recipe_image(self, client, app_instance):
        login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
        response = _upload_png(
            client,
            "original_image",
            "/recipes/add",
            name="Private Recipe",
            category="Chicken",
            ingredients="salt",
            instructions="cook",
        )
        recipe_id = response.headers["Location"].rstrip("/").split("/")[-1]

        anonymous = app_instance.test_client()
        response = anonymous.get(f"/recipes/{recipe_id}/image")
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]

    def test_unauthenticated_api_blocked(self, client):
        response = client.get("/api/recipes")
        assert response.status_code == 302


class TestRecipes:
    def test_existing_recipes_accessible_after_setup(self, client, app_instance):
        from extensions import db
        from models.recipe import Recipe

        with app_instance.app_context():
            db.session.add(
                Recipe(name="Legacy Recipe", category="Other", ingredients="flour")
            )
            db.session.commit()

        login(client, FAMILY_EMAIL, FAMILY_PASSWORD)
        response = client.get("/")
        assert b"Legacy Recipe" in response.data

    def test_add_edit_delete_search(self, client):
        login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
        response = _upload_png(
            client,
            "original_image",
            "/recipes/add",
            name="Ginger Chicken",
            category="Chicken",
            ingredients="ginger root",
            instructions="Stir fry",
        )
        assert response.status_code == 302
        recipe_id = response.headers["Location"].rstrip("/").split("/")[-1]

        response = client.get(f"/recipes/{recipe_id}/edit")
        assert response.status_code == 200

        response = client.post(
            f"/recipes/{recipe_id}/edit",
            data={
                "name": "Updated Ginger Chicken",
                "category": "Chicken",
                "ingredients": "ginger root",
                "instructions": "Stir fry longer",
            },
        )
        assert response.status_code == 302

        response = client.get("/api/recipes?q=ginger")
        assert response.status_code == 200
        assert any("ginger" in r["ingredients"].lower() for r in response.get_json())

        response = client.post(f"/recipes/{recipe_id}/delete")
        assert response.status_code == 302


class TestScanAndAI:
    def test_scan_requires_login(self, client):
        response = client.get("/scan")
        assert response.status_code == 302

    @patch("app.extract_text_from_image")
    def test_authenticated_ocr_flow(self, mock_ocr, client):
        mock_ocr.return_value = "Soup\n\nIngredients\n2 carrots\n\nInstructions\nBoil"
        login(client, FAMILY_EMAIL, FAMILY_PASSWORD)
        response = _upload_png(client, "scan_image", "/scan/process")
        assert response.status_code == 200
        assert b"extracted_text" in response.data

    @patch("app.structure_recipe_text")
    @patch("app.extract_text_from_image")
    def test_authenticated_ai_structuring(self, mock_ocr, mock_ai, client):
        mock_ocr.return_value = "Chicken dish\n\nIngredients\n1 chicken"
        mock_ai.return_value = {
            "name": "Chicken dish",
            "description": "",
            "servings": "4",
            "prep_time": "",
            "cooking_time": "",
            "ingredients": "1 chicken",
            "instructions": "Cook",
            "notes": "",
            "tags": "scanned",
            "ai_raw_response": "{}",
        }
        login(client, FAMILY_EMAIL, FAMILY_PASSWORD)
        _upload_png(client, "scan_image", "/scan/process")
        response = client.post(
            "/scan/structure",
            data={"extracted_text": mock_ocr.return_value},
        )
        assert response.status_code == 200
        assert b"Review AI Structure" in response.data


class TestSecurity:
    def test_production_session_cookie_settings(self, app_instance):
        with patch.dict(os.environ, {"FLASK_ENV": "production"}, clear=False):
            from app import create_app

            prod_app = create_app()
            assert prod_app.config["SESSION_COOKIE_SECURE"] is True
            assert prod_app.config["SESSION_COOKIE_HTTPONLY"] is True

    def test_csrf_protection_when_enabled(self, app_instance):
        app_instance.config["WTF_CSRF_ENABLED"] = True
        client = app_instance.test_client()
        response = client.post(
            "/login",
            data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD, "submit": "Log in"},
        )
        assert response.status_code == 400


class TestOCRService:
    def test_missing_api_key(self):
        from services.ocr_service import OCRConfigError, extract_text_from_image

        with patch.dict(os.environ, {"OCR_API_KEY": "", "OCR_SPACE_API_KEY": ""}, clear=False):
            with pytest.raises(OCRConfigError):
                extract_text_from_image("/nonexistent.png")


class TestTextParser:
    def test_fallback_to_extracted_text_block(self):
        from services.text_parser import parse_ocr_text

        parsed = parse_ocr_text("handwritten\nlines")
        assert "Extracted recipe text" in parsed.notes

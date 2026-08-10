"""
Anne Seow's Recipe Book — Flask application.

Local development: python app.py
Production:        gunicorn wsgi:app
"""

import os
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.exceptions import HTTPException

from database import init_db
from extensions import csrf, db, limiter, login_manager
from forms import AdminCreateUserForm, AdminResetPasswordForm, ChangePasswordForm, LoginForm
from models.recipe import RECIPE_CATEGORIES, Recipe
from models.user import ROLE_ADMIN, User
from services.ai_service import AIServiceError, structure_recipe_text
from services.audit_service import log_action
from services.auth_service import bootstrap_admin_from_env, create_user
from services.ocr_service import OCRError, extract_text_from_image
from services.storage_service import get_storage, init_storage
from services.text_parser import parse_ocr_text

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    is_production = os.environ.get("FLASK_ENV") == "production"

    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-me-in-production"),
        UPLOAD_FOLDER=UPLOAD_FOLDER,
        MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES,
        STORAGE_BACKEND=os.environ.get("STORAGE_BACKEND", "local"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=is_production,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SECURE=is_production,
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        WTF_CSRF_TIME_LIMIT=None,
    )

    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    init_db(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)
    if app.config.get("TESTING"):
        app.config["RATELIMIT_ENABLED"] = False
    init_storage(app)

    register_user_loader()
    register_routes(app)
    register_error_handlers(app)
    register_hooks(app)

    with app.app_context():
        bootstrap_admin_from_env()
        seed_sample_recipes()

    return app


def register_user_loader():
    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin():
            abort(403)
        return view(*args, **kwargs)

    return wrapped


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _looks_like_image(header):
    if header.startswith(b"\xff\xd8\xff"):
        return True
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return True
    return False


def save_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        raise ValueError("Please upload a JPG, JPEG, PNG, or WEBP image.")
    header = file_storage.read(512)
    file_storage.seek(0)
    if not _looks_like_image(header):
        raise ValueError("The uploaded file does not appear to be a valid image.")
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    get_storage().save_file_storage(file_storage, safe_name)
    return safe_name


def delete_image_file(filename):
    get_storage().delete(filename)


def recipe_form_data():
    return {
        "name": request.form.get("name", "").strip(),
        "category": request.form.get("category", "Other"),
        "description": request.form.get("description", "").strip(),
        "servings": request.form.get("servings", "").strip(),
        "prep_time": request.form.get("prep_time", "").strip(),
        "cooking_time": request.form.get("cooking_time", "").strip(),
        "ingredients": request.form.get("ingredients", "").strip(),
        "instructions": request.form.get("instructions", "").strip(),
        "notes": request.form.get("notes", "").strip(),
        "tags": request.form.get("tags", "").strip(),
    }


def validate_recipe_form(data):
    errors = []
    if not data["name"]:
        errors.append("Recipe name is required.")
    if data["category"] not in RECIPE_CATEGORIES:
        errors.append("Please select a valid category.")
    return errors


def filter_recipes(query_text="", category=""):
    query = Recipe.query
    if category and category != "All":
        query = query.filter(Recipe.category == category)
    if query_text:
        pattern = f"%{query_text.strip()}%"
        query = query.filter(
            db.or_(
                Recipe.name.ilike(pattern),
                Recipe.description.ilike(pattern),
                Recipe.ingredients.ilike(pattern),
                Recipe.instructions.ilike(pattern),
                Recipe.notes.ilike(pattern),
                Recipe.tags.ilike(pattern),
                Recipe.ocr_text.ilike(pattern),
            )
        )
    return query.order_by(Recipe.name.asc()).all()


def clear_scan_session(delete_image=True):
    filename = session.pop("scan_image_filename", None)
    session.pop("scan_ocr_text", None)
    session.pop("scan_ai_result", None)
    if delete_image and filename:
        delete_image_file(filename)


def seed_sample_recipes():
    if Recipe.query.count() > 0:
        return
    samples = [
        Recipe(
            name="Sample Chicken Recipe (Sample Data)",
            category="Chicken",
            description="A simple sample chicken dish for testing the recipe book.",
            servings="4",
            prep_time="15 minutes",
            cooking_time="30 minutes",
            ingredients="2 chicken thighs\n1 tbsp soy sauce\n1 piece ginger, sliced\n2 cloves garlic, minced\n1 tbsp vegetable oil",
            instructions="Marinate the chicken with soy sauce, ginger, and garlic for 15 minutes.\nHeat oil in a pan over medium heat.\nPan-fry the chicken until golden and cooked through.\nServe warm with rice.",
            notes="This is sample data — safe to delete when you add real recipes.",
            tags="sample, family favourite, quick",
        ),
        Recipe(
            name="Sample Vegetable Soup (Sample Data)",
            category="Soup",
            description="A comforting sample vegetable soup for testing.",
            servings="6",
            prep_time="10 minutes",
            cooking_time="40 minutes",
            ingredients="2 carrots, diced\n1 onion, chopped\n2 potatoes, cubed\n1 litre vegetable stock\nSalt and pepper to taste",
            instructions="Sauté onion in a pot until soft.\nAdd carrots and potatoes, stir for 2 minutes.\nPour in stock and simmer until vegetables are tender.\nSeason with salt and pepper before serving.",
            notes="Sample data only — delete when no longer needed.",
            tags="sample, vegetarian, comfort food",
        ),
        Recipe(
            name="Sample Noodle Recipe (Sample Data)",
            category="Rice & Noodles",
            description="A quick sample noodle dish for testing search and filters.",
            servings="2",
            prep_time="5 minutes",
            cooking_time="15 minutes",
            ingredients="200g dried noodles\n2 tbsp soy sauce\n1 tsp sesame oil\n2 spring onions, sliced\n1 cup sliced mushrooms",
            instructions="Cook noodles according to package directions.\nStir-fry mushrooms in a hot pan for 3 minutes.\nToss noodles with soy sauce and sesame oil.\nTop with spring onions and serve.",
            notes="Sample data — try searching for 'mushrooms' or 'ginger'.",
            tags="sample, quick, weeknight",
        ),
    ]
    for recipe in samples:
        db.session.add(recipe)
    db.session.commit()


def register_routes(app):
    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit("10 per minute")
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("index"))

        form = LoginForm()
        if form.validate_on_submit():
            email = User.normalise_email(form.email.data)
            user = User.query.filter_by(email=email).first()
            if user is None or not user.check_password(form.password.data):
                flash("Invalid email or password.", "error")
            elif not user.is_active:
                flash("This account has been disabled. Contact your family administrator.", "error")
            else:
                login_user(user, remember=True)
                session.permanent = True
                log_action("login", user.email)
                if user.must_change_password:
                    flash("Please change your password before continuing.", "error")
                    return redirect(url_for("account"))
                next_url = request.args.get("next")
                if next_url and next_url.startswith("/"):
                    return redirect(next_url)
                return redirect(url_for("index"))
        return render_template("login.html", form=form)

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        log_action("logout", current_user.email)
        logout_user()
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    @app.route("/account", methods=["GET", "POST"])
    @login_required
    def account():
        form = ChangePasswordForm()
        if form.validate_on_submit():
            if not current_user.check_password(form.current_password.data):
                flash("Current password is incorrect.", "error")
            else:
                current_user.set_password(form.new_password.data)
                current_user.must_change_password = False
                db.session.commit()
                log_action("password_changed", current_user.email)
                flash("Password updated successfully.", "success")
                return redirect(url_for("index"))
        return render_template("account.html", form=form)

    @app.route("/admin/users")
    @admin_required
    def admin_users():
        users = User.query.order_by(User.created_at.asc()).all()
        create_form = AdminCreateUserForm()
        return render_template("admin/users.html", users=users, create_form=create_form)

    @app.route("/admin/users/create", methods=["POST"])
    @admin_required
    def admin_create_user():
        form = AdminCreateUserForm()
        if form.validate_on_submit():
            user = create_user(
                email=form.email.data,
                password=form.password.data,
                role=form.role.data,
                must_change_password=True,
            )
            log_action("user_created", user.email)
            flash(f"Added family member {user.email}.", "success")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f"{field}: {error}", "error")
        return redirect(url_for("admin_users"))

    @app.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
    @admin_required
    def admin_toggle_user(user_id):
        user = db.session.get(User, user_id)
        if user is None:
            abort(404)
        if user.id == current_user.id:
            flash("You cannot disable your own account.", "error")
            return redirect(url_for("admin_users"))
        user.is_active = not user.is_active
        db.session.commit()
        log_action("user_toggled", f"{user.email} active={user.is_active}")
        flash(f"Updated account status for {user.email}.", "success")
        return redirect(url_for("admin_users"))

    @app.route("/admin/users/<int:user_id>/reset-password", methods=["GET", "POST"])
    @admin_required
    def admin_reset_password(user_id):
        user = db.session.get(User, user_id)
        if user is None:
            abort(404)
        form = AdminResetPasswordForm()
        if form.validate_on_submit():
            user.set_password(form.new_password.data)
            user.must_change_password = form.must_change_password.data
            db.session.commit()
            log_action("password_reset", user.email)
            flash(f"Password reset for {user.email}.", "success")
            return redirect(url_for("admin_users"))
        return render_template("admin/reset_password.html", form=form, user=user)

    @app.route("/")
    @login_required
    def index():
        search = request.args.get("q", "").strip()
        category = request.args.get("category", "All")
        recipes = filter_recipes(search, category)
        has_active_filters = bool(search) or (category and category != "All")
        total_recipes = Recipe.query.count()
        return render_template(
            "index.html",
            recipes=recipes,
            categories=RECIPE_CATEGORIES,
            current_search=search,
            current_category=category,
            has_active_filters=has_active_filters,
            total_recipes=total_recipes,
        )

    @app.route("/recipes/add", methods=["GET", "POST"])
    @login_required
    def add_recipe():
        form_data = recipe_form_data() if request.method == "POST" else {}
        if request.method == "POST":
            errors = validate_recipe_form(form_data)
            image_filename = None
            try:
                if "original_image" in request.files:
                    image_filename = save_uploaded_image(request.files["original_image"])
            except ValueError as exc:
                errors.append(str(exc))
            if not errors:
                recipe = Recipe(**form_data, original_image_filename=image_filename or "")
                recipe.updated_at = datetime.now(timezone.utc)
                try:
                    db.session.add(recipe)
                    db.session.commit()
                    log_action("recipe_created", recipe.name)
                    flash("Recipe added successfully.", "success")
                    return redirect(url_for("view_recipe", recipe_id=recipe.id))
                except Exception:
                    db.session.rollback()
                    if image_filename:
                        delete_image_file(image_filename)
                    errors.append("Could not save the recipe. Please try again.")
            for error in errors:
                flash(error, "error")
            return render_template("add_recipe.html", categories=RECIPE_CATEGORIES, form=form_data)
        return render_template("add_recipe.html", categories=RECIPE_CATEGORIES, form={})

    @app.route("/recipes/<int:recipe_id>")
    @login_required
    def view_recipe(recipe_id):
        recipe = db.session.get(Recipe, recipe_id)
        if recipe is None:
            abort(404)
        return render_template("recipe.html", recipe=recipe)

    @app.route("/recipes/<int:recipe_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_recipe(recipe_id):
        recipe = db.session.get(Recipe, recipe_id)
        if recipe is None:
            abort(404)
        if request.method == "POST":
            form_data = recipe_form_data()
            errors = validate_recipe_form(form_data)
            old_image = recipe.original_image_filename
            new_image = old_image
            remove_image = request.form.get("remove_image") == "1"
            try:
                if "original_image" in request.files and request.files["original_image"].filename:
                    uploaded = save_uploaded_image(request.files["original_image"])
                    if uploaded:
                        new_image = uploaded
                        if old_image and old_image != uploaded:
                            delete_image_file(old_image)
                elif remove_image:
                    new_image = ""
                    delete_image_file(old_image)
            except ValueError as exc:
                errors.append(str(exc))
            if not errors:
                for key, value in form_data.items():
                    setattr(recipe, key, value)
                recipe.original_image_filename = new_image or ""
                recipe.updated_at = datetime.now(timezone.utc)
                try:
                    db.session.commit()
                    log_action("recipe_edited", recipe.name)
                    flash("Recipe updated successfully.", "success")
                    return redirect(url_for("view_recipe", recipe_id=recipe.id))
                except Exception:
                    db.session.rollback()
                    errors.append("Could not update the recipe. Please try again.")
            for error in errors:
                flash(error, "error")
            form_data["remove_image"] = remove_image
            return render_template(
                "edit_recipe.html",
                recipe=recipe,
                categories=RECIPE_CATEGORIES,
                form=form_data,
            )
        form_data = {
            "name": recipe.name,
            "category": recipe.category,
            "description": recipe.description or "",
            "servings": recipe.servings or "",
            "prep_time": recipe.prep_time or "",
            "cooking_time": recipe.cooking_time or "",
            "ingredients": recipe.ingredients or "",
            "instructions": recipe.instructions or "",
            "notes": recipe.notes or "",
            "tags": recipe.tags or "",
        }
        return render_template(
            "edit_recipe.html",
            recipe=recipe,
            categories=RECIPE_CATEGORIES,
            form=form_data,
        )

    @app.route("/recipes/<int:recipe_id>/delete", methods=["POST"])
    @login_required
    def delete_recipe(recipe_id):
        recipe = db.session.get(Recipe, recipe_id)
        if recipe is None:
            abort(404)
        recipe_name = recipe.name
        delete_image_file(recipe.original_image_filename)
        try:
            db.session.delete(recipe)
            db.session.commit()
            log_action("recipe_deleted", recipe_name)
            flash("Recipe deleted.", "success")
        except Exception:
            db.session.rollback()
            flash("Could not delete the recipe. Please try again.", "error")
        return redirect(url_for("index"))

    @app.route("/recipes/<int:recipe_id>/image")
    @login_required
    def recipe_image(recipe_id):
        recipe = db.session.get(Recipe, recipe_id)
        if recipe is None or not recipe.original_image_filename:
            abort(404)
        if not get_storage().exists(recipe.original_image_filename):
            abort(404)
        return get_storage().send(recipe.original_image_filename)

    @app.route("/scan", methods=["GET"])
    @login_required
    def scan_recipe():
        if request.args.get("restart"):
            clear_scan_session(delete_image=True)
        return render_template("scan.html")

    @app.route("/scan/preview-image")
    @login_required
    def scan_preview_image():
        filename = session.get("scan_image_filename")
        if not filename or not get_storage().exists(filename):
            abort(404)
        return get_storage().send(filename)

    @app.route("/scan/process", methods=["POST"])
    @login_required
    @limiter.limit("20 per hour")
    def scan_process():
        clear_scan_session(delete_image=True)
        if "scan_image" not in request.files:
            flash("Please select a photograph to scan.", "error")
            return redirect(url_for("scan_recipe"))
        try:
            image_filename = save_uploaded_image(request.files["scan_image"])
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("scan_recipe"))

        session["scan_image_filename"] = image_filename
        image_path = os.path.join(app.config["UPLOAD_FOLDER"], os.path.basename(image_filename))
        try:
            extracted_text = extract_text_from_image(image_path)
        except OCRError as exc:
            app.logger.error("OCR failed for %s: %s", image_filename, exc)
            log_action("ocr_failed", os.path.basename(image_filename))
            flash(str(exc), "error")
            return render_template(
                "scan_review.html",
                image_filename=image_filename,
                extracted_text="",
                ocr_status="failed",
                ocr_error=str(exc),
            )

        session["scan_ocr_text"] = extracted_text
        log_action("ocr_requested", os.path.basename(image_filename))
        return render_template(
            "scan_review.html",
            image_filename=image_filename,
            extracted_text=extracted_text,
            ocr_status="complete",
            ocr_error="",
        )

    @app.route("/scan/structure", methods=["POST"])
    @login_required
    @limiter.limit("20 per hour")
    def scan_structure():
        image_filename = session.get("scan_image_filename")
        if not image_filename or not get_storage().exists(image_filename):
            flash("Scan session expired. Please scan your recipe again.", "error")
            return redirect(url_for("scan_recipe"))

        extracted_text = request.form.get("extracted_text", "").strip()
        if not extracted_text:
            flash("Extracted text cannot be empty.", "error")
            return redirect(url_for("scan_recipe"))

        try:
            structured = structure_recipe_text(extracted_text)
        except AIServiceError as exc:
            app.logger.error("AI structuring failed: %s", exc)
            flash(str(exc), "error")
            return render_template(
                "scan_review.html",
                image_filename=image_filename,
                extracted_text=extracted_text,
                ocr_status="complete",
                ocr_error="",
            )

        session["scan_ocr_text"] = extracted_text
        session["scan_ai_result"] = structured
        log_action("ai_structure_requested", os.path.basename(image_filename))
        return render_template(
            "scan_structure_review.html",
            image_filename=image_filename,
            extracted_text=extracted_text,
            structured=structured,
        )

    @app.route("/scan/draft", methods=["POST"])
    @login_required
    def scan_create_draft():
        image_filename = session.get("scan_image_filename")
        if not image_filename or not get_storage().exists(image_filename):
            flash("Scan session expired. Please scan your recipe again.", "error")
            return redirect(url_for("scan_recipe"))

        extracted_text = request.form.get("extracted_text", session.get("scan_ocr_text", "")).strip()
        ai_result = session.get("scan_ai_result")
        now = datetime.now(timezone.utc)

        if ai_result and request.form.get("use_ai") == "1":
            recipe = Recipe(
                name=(request.form.get("name") or ai_result.get("name") or "Scanned Recipe (please rename)")[:200],
                category=request.form.get("category", "Other"),
                description=request.form.get("description", ai_result.get("description", "")),
                servings=request.form.get("servings", ai_result.get("servings", "")),
                prep_time=request.form.get("prep_time", ai_result.get("prep_time", "")),
                cooking_time=request.form.get("cooking_time", ai_result.get("cooking_time", "")),
                ingredients=request.form.get("ingredients", ai_result.get("ingredients", "")),
                instructions=request.form.get("instructions", ai_result.get("instructions", "")),
                notes=request.form.get("notes", ai_result.get("notes", "")),
                tags=request.form.get("tags", ai_result.get("tags", "scanned")),
                original_image_filename=image_filename,
                ocr_text=extracted_text,
                ocr_created_at=now,
                ai_structured_at=now,
                ai_raw_response=ai_result.get("ai_raw_response", ""),
                updated_at=now,
            )
        else:
            if not extracted_text:
                flash("Extracted text cannot be empty.", "error")
                return render_template(
                    "scan_review.html",
                    image_filename=image_filename,
                    extracted_text=extracted_text,
                    ocr_status="complete",
                    ocr_error="",
                )
            parsed = parse_ocr_text(extracted_text)
            recipe = Recipe(
                name=parsed.name[:200],
                category="Other",
                description=parsed.description,
                ingredients=parsed.ingredients,
                instructions=parsed.instructions,
                notes=parsed.notes,
                tags="scanned",
                original_image_filename=image_filename,
                ocr_text=extracted_text,
                ocr_created_at=now,
                updated_at=now,
            )

        try:
            db.session.add(recipe)
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("Could not create the recipe draft. Please try again.", "error")
            return redirect(url_for("scan_recipe"))

        session.pop("scan_image_filename", None)
        session.pop("scan_ocr_text", None)
        session.pop("scan_ai_result", None)
        log_action("recipe_created", f"scan:{recipe.name}")
        flash("Recipe draft created. Review the details and save when ready.", "success")
        return redirect(url_for("edit_recipe", recipe_id=recipe.id))

    @app.route("/api/recipes")
    @login_required
    def api_recipes():
        search = request.args.get("q", "").strip()
        category = request.args.get("category", "All")
        recipes = filter_recipes(search, category)
        return jsonify([r.to_dict() for r in recipes])


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(413)
    def file_too_large(error):
        flash("Image must be 10 MB or smaller.", "error")
        return redirect(request.referrer or url_for("index"))

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("Internal server error")
        return render_template("errors/500.html"), 500

    @app.errorhandler(429)
    def too_many_requests(error):
        flash("Too many attempts. Please wait a moment and try again.", "error")
        return redirect(request.referrer or url_for("login"))


def register_hooks(app):
    @app.after_request
    def apply_security_headers(response):
        if current_user.is_authenticated:
            response.headers["Cache-Control"] = "no-store, private"
            response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        if os.environ.get("FLASK_ENV") == "production":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; frame-ancestors 'self'; base-uri 'self'; form-action 'self'"
            )
        return response

    @app.before_request
    def enforce_password_change():
        if not current_user.is_authenticated:
            return
        allowed = {"account", "logout", "login", "static"}
        if current_user.must_change_password and request.endpoint not in allowed:
            flash("Please change your password before continuing.", "error")
            return redirect(url_for("account"))


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_ENV") != "production", host="127.0.0.1", port=5000)

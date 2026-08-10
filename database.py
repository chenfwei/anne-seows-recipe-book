"""Database configuration and initialization."""

import os

from extensions import db, migrate


def configure_database(app):
    """Configure SQLAlchemy URI from environment or local SQLite default."""
    if app.config.get("SQLALCHEMY_DATABASE_URI"):
        return

    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        # Supabase/Render-style postgres URLs may use postgres://
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        # Supabase requires SSL for external connections
        if "supabase.co" in database_url and "sslmode=" not in database_url:
            separator = "&" if "?" in database_url else "?"
            database_url = f"{database_url}{separator}sslmode=require"
        app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    else:
        instance_path = app.instance_path
        os.makedirs(instance_path, exist_ok=True)
        db_path = os.path.join(instance_path, "recipes.db")
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"

    app.config.setdefault("SQLALCHEMY_TRACK_MODIFICATIONS", False)


def init_db(app):
    """Initialize database extensions and create tables if needed."""
    configure_database(app)
    db.init_app(app)
    migrate.init_app(app, db)

    with app.app_context():
        db.create_all()
        _migrate_legacy_columns()


def _migrate_legacy_columns():
    """Add columns introduced before Flask-Migrate for existing SQLite databases."""
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)
    if "recipes" not in inspector.get_table_names():
        return

    existing = {col["name"] for col in inspector.get_columns("recipes")}
    statements = []
    if "ocr_text" not in existing:
        statements.append('ALTER TABLE recipes ADD COLUMN ocr_text TEXT DEFAULT ""')
    if "ocr_created_at" not in existing:
        statements.append("ALTER TABLE recipes ADD COLUMN ocr_created_at DATETIME")
    if "ai_structured_at" not in existing:
        statements.append("ALTER TABLE recipes ADD COLUMN ai_structured_at DATETIME")
    if "ai_raw_response" not in existing:
        statements.append('ALTER TABLE recipes ADD COLUMN ai_raw_response TEXT DEFAULT ""')

    for statement in statements:
        db.session.execute(text(statement))
    if statements:
        db.session.commit()

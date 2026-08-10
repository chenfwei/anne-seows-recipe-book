"""Recipe model and category definitions."""

from datetime import datetime, timezone

from extensions import db

# Categories are defined here so they can be extended in one place.
RECIPE_CATEGORIES = [
    "Chicken",
    "Beef",
    "Pork",
    "Seafood",
    "Vegetables",
    "Soup",
    "Rice & Noodles",
    "Desserts",
    "Baking",
    "Other",
]


class Recipe(db.Model):
    """A family recipe with optional original photograph."""

    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False, default="Other")
    description = db.Column(db.Text, default="")
    servings = db.Column(db.String(50), default="")
    prep_time = db.Column(db.String(50), default="")
    cooking_time = db.Column(db.String(50), default="")
    ingredients = db.Column(db.Text, default="")
    instructions = db.Column(db.Text, default="")
    notes = db.Column(db.Text, default="")
    tags = db.Column(db.String(500), default="")
    original_image_filename = db.Column(db.String(255), default="")
    ocr_text = db.Column(db.Text, default="")
    ocr_created_at = db.Column(db.DateTime, nullable=True)
    ai_structured_at = db.Column(db.DateTime, nullable=True)
    ai_raw_response = db.Column(db.Text, default="")
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self):
        """Serialize recipe for JSON responses (e.g. search)."""
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description or "",
            "servings": self.servings or "",
            "prep_time": self.prep_time or "",
            "cooking_time": self.cooking_time or "",
            "ingredients": self.ingredients or "",
            "instructions": self.instructions or "",
            "notes": self.notes or "",
            "tags": self.tags or "",
            "original_image_filename": self.original_image_filename or "",
            "ocr_text": self.ocr_text or "",
            "ocr_created_at": self.ocr_created_at.isoformat() if self.ocr_created_at else "",
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

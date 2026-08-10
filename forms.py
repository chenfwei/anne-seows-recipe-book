"""WTForms for authentication and administration."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError

from models.user import ROLE_ADMIN, ROLE_FAMILY, User


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Current password", validators=[DataRequired()])
    new_password = PasswordField(
        "New password",
        validators=[DataRequired(), Length(min=8, message="Use at least 8 characters.")],
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")],
    )
    submit = SubmitField("Change password")


class AdminCreateUserForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField(
        "Temporary password",
        validators=[DataRequired(), Length(min=8, message="Use at least 8 characters.")],
    )
    role = SelectField(
        "Role",
        choices=[(ROLE_FAMILY, "Family user"), (ROLE_ADMIN, "Administrator")],
        default=ROLE_FAMILY,
    )
    submit = SubmitField("Add family member")

    def validate_email(self, field):
        email = User.normalise_email(field.data)
        if User.query.filter_by(email=email).first():
            raise ValidationError("That email address is already registered.")


class AdminResetPasswordForm(FlaskForm):
    new_password = PasswordField(
        "New password",
        validators=[DataRequired(), Length(min=8, message="Use at least 8 characters.")],
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")],
    )
    must_change_password = BooleanField("Require password change on next login", default=True)
    submit = SubmitField("Reset password")

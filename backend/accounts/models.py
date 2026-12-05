"""
User & Patient ORM Models matching existing PostgreSQL `users` and `patients` tables.
"""

from django.db import models
from accounts.hashers import hash_password, verify_password


class UserRole(models.TextChoices):
    ADMIN = "ADMIN", "Admin"
    DOCTOR = "DOCTOR", "Doctor"
    PATIENT = "PATIENT", "Patient"


class User(models.Model):
    email = models.EmailField(max_length=255, unique=True, db_index=True)
    password_hash = models.CharField(max_length=255)
    role = models.CharField(
        max_length=10,
        choices=UserRole.choices,
        default=UserRole.PATIENT,
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    disable_reason_message = models.TextField(null=True, blank=True)
    failed_login_attempts = models.IntegerField(default=0)
    whatsapp_notifications_enabled = models.BooleanField(default=False)
    whatsapp_opt_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    # Required attributes for Django / DRF compatibility without extra DB columns
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __init__(self, *args, **kwargs):
        # Preserve default is_active=True for PATIENT and False for DOCTOR on new instantiation
        explicit_is_active = "is_active" in kwargs
        super().__init__(*args, **kwargs)
        if not args and not explicit_is_active and self.role == UserRole.DOCTOR:
            self.is_active = False

    class Meta:
        db_table = "users"
        indexes = [
            models.Index(fields=["email"], name="idx_users_email"),
            models.Index(fields=["role"], name="idx_users_role"),
        ]

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def is_staff(self) -> bool:
        return self.role == UserRole.ADMIN

    @property
    def is_superuser(self) -> bool:
        return self.role == UserRole.ADMIN

    def get_username(self) -> str:
        return self.email

    def set_password(self, raw_password: str) -> None:
        self.password_hash = hash_password(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return verify_password(raw_password, self.password_hash)

    def __str__(self):
        return f"User({self.id}, {self.email}, role={self.role})"


class Patient(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="user_id",
        related_name="patient_profiles",
    )
    firstname = models.CharField(max_length=100)
    lastname = models.CharField(max_length=100)
    email = models.EmailField(max_length=255, unique=True)
    phone = models.CharField(max_length=20)
    home_address = models.TextField(blank=True, default="")
    area_pincode = models.CharField(max_length=10, blank=True, default="")
    dob = models.DateField()
    gender = models.CharField(max_length=10, default="Other")
    whatsapp_notifications_enabled = models.BooleanField(default=False)
    whatsapp_opt_in_at = models.DateTimeField(null=True, blank=True)
    appointment_book_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "patients"

    def __str__(self):
        return f"Patient({self.id}, {self.firstname} {self.lastname})"

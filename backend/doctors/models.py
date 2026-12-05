"""
Doctor, Schedule, Holiday, Review, and Advertisement ORM Models.
Maps directly to existing PostgreSQL tables with exact `db_table` names.
"""

from datetime import time
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.search import SearchVectorField
from django.db import models


def default_working_days():
    return ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


class ApprovalStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class AdvertisementPlacement(models.TextChoices):
    HOME_BANNER = "HOME_BANNER", "Home Banner"
    SEARCH_SIDEBAR = "SEARCH_SIDEBAR", "Search Sidebar"
    HOME_LEFT = "HOME_LEFT", "Home Left"
    HOME_RIGHT = "HOME_RIGHT", "Home Right"


class Doctor(models.Model):
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="user_id",
        related_name="doctor_profiles",
    )
    firstname = models.CharField(max_length=100)
    lastname = models.CharField(max_length=100)
    email = models.EmailField(max_length=255, unique=True)
    phone = models.CharField(max_length=20)
    hospital_address = models.TextField()
    area_pincode = models.CharField(max_length=10, db_index=True)
    dob = models.DateField()
    gender = models.CharField(max_length=10, default="Other")
    degree = models.CharField(max_length=255)
    specialization = models.CharField(max_length=100, db_index=True)
    license_no = models.CharField(max_length=50, unique=True)
    experience_years = models.IntegerField(default=0)
    years_of_experience = models.IntegerField(default=0)
    available_slots = models.JSONField(default=list, blank=True, null=True)
    fees_euro = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=4.9)
    qualifications = models.TextField(
        null=True,
        blank=True,
        default="MD, Board Certified Specialist",
    )
    experience_details = models.TextField(
        null=True,
        blank=True,
        default="Extensive clinical and diagnostic experience across top European healthcare centers.",
    )
    clinic_or_hospital_details = models.TextField(
        null=True,
        blank=True,
        default="Equipped with modern outpatient facilities, lab diagnostics, and comprehensive patient care.",
    )
    approval_status = models.CharField(
        max_length=10,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
        null=True,
        db_index=True,
    )
    approval_document_url = models.TextField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    search_vector = SearchVectorField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "doctors"

    def save(self, *args, **kwargs):
        # Keep mirrored numeric fields in sync for non-breaking API/filter compatibility
        if not self.consultation_fee and self.fees_euro:
            self.consultation_fee = self.fees_euro
        elif not self.fees_euro and self.consultation_fee:
            self.fees_euro = self.consultation_fee

        if not self.years_of_experience and self.experience_years:
            self.years_of_experience = self.experience_years
        elif not self.experience_years and self.years_of_experience:
            self.experience_years = self.years_of_experience

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Dr. {self.firstname} {self.lastname} ({self.specialization})"


class DoctorSchedule(models.Model):
    doctor = models.OneToOneField(
        Doctor,
        on_delete=models.CASCADE,
        primary_key=True,
        db_column="doctor_id",
        related_name="schedule",
    )
    working_days = ArrayField(
        models.TextField(),
        default=default_working_days,
        null=True,
        blank=True,
    )
    morning_shift_start = models.TimeField(default=time(9, 0, 0), null=True)
    morning_shift_end = models.TimeField(default=time(13, 0, 0), null=True)
    evening_shift_start = models.TimeField(default=time(14, 0, 0), null=True)
    evening_shift_end = models.TimeField(default=time(18, 0, 0), null=True)
    appointment_duration = models.IntegerField(default=30, null=True)
    break_time_start = models.TimeField(default=time(13, 0, 0), null=True)
    break_time_end = models.TimeField(default=time(14, 0, 0), null=True)
    max_daily_appointments = models.IntegerField(default=16, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "doctor_schedules"

    def __str__(self):
        return f"DoctorSchedule(doctor_id={self.doctor_id})"


class DoctorHoliday(models.Model):
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        db_column="doctor_id",
        related_name="holidays",
    )
    holiday_date = models.DateField()
    reason = models.CharField(
        max_length=255,
        default="Personal Leave / Clinic Closed",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "doctor_holidays"
        constraints = [
            models.UniqueConstraint(fields=["doctor", "holiday_date"], name="uq_doctor_holiday"),
        ]

    def __str__(self):
        return f"DoctorHoliday(doctor={self.doctor_id}, date={self.holiday_date})"


class DoctorReview(models.Model):
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        db_column="doctor_id",
        related_name="reviews",
    )
    patient = models.ForeignKey(
        "accounts.Patient",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="patient_id",
        related_name="reviews",
    )
    patient_name = models.CharField(max_length=200)
    rating = models.IntegerField()
    review_text = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "doctor_reviews"

    def __str__(self):
        return f"DoctorReview(doctor={self.doctor_id}, rating={self.rating})"


class Advertisement(models.Model):
    title = models.CharField(max_length=255)
    image_url = models.TextField()
    target_link = models.TextField()
    placement_location = models.CharField(
        max_length=50,
        choices=AdvertisementPlacement.choices,
        default=AdvertisementPlacement.HOME_BANNER,
        db_index=True,
    )
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = "advertisements"
        indexes = [
            models.Index(fields=["placement_location", "is_active"], name="idx_ads_location_active"),
        ]

    def __str__(self):
        return f"Advertisement({self.id}, {self.title}, active={self.is_active})"

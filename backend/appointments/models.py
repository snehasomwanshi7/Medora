"""
Appointment ORM Model mapping directly to PostgreSQL `appointments` table.
"""

from django.db import models


class BookingType(models.TextChoices):
    SELF = "SELF", "Self"
    FAMILY = "FAMILY", "Family"


class AppointmentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    CONFIRMED = "CONFIRMED", "Confirmed"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    HOLD = "HOLD", "Hold"
    CANCELLED = "CANCELLED", "Cancelled"


class Appointment(models.Model):
    doctor = models.ForeignKey(
        "doctors.Doctor",
        on_delete=models.CASCADE,
        db_column="doctor_id",
        related_name="appointments",
    )
    patient = models.ForeignKey(
        "accounts.Patient",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="patient_id",
        related_name="appointments",
    )
    booking_type = models.CharField(
        max_length=10,
        choices=BookingType.choices,
        default=BookingType.SELF,
    )
    patient_name = models.CharField(max_length=200)
    relationship = models.CharField(max_length=50, null=True, blank=True)
    phone_no = models.CharField(max_length=20)
    gender = models.CharField(max_length=10)
    dob = models.DateField()
    symptoms_description = models.TextField(null=True, blank=True)
    start_time = models.DateTimeField(db_index=True)
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=10,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.CONFIRMED,
        db_index=True,
    )
    calendar_sequence = models.IntegerField(default=0)
    doctor_comment = models.TextField(null=True, blank=True)
    rejection_reason = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "appointments"
        indexes = [
            models.Index(fields=["doctor", "start_time"], name="idx_appointments_doctor_date"),
            models.Index(fields=["status"], name="idx_appointments_status"),
            models.Index(fields=["patient"], name="idx_appointments_patient"),
        ]

    def __str__(self):
        return f"Appointment({self.id}, doc={self.doctor_id}, status={self.status})"

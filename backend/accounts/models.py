from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.core.exceptions import ValidationError
from django.db import models


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Student"
        RECORDS = "RECORDS", "Records personnel"
        ADMIN = "ADMIN", "Administrator"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    objects = UserManager()

    def save(self, *args, **kwargs):
        is_administrator = self.role == self.Role.ADMIN
        self.is_staff = is_administrator
        self.is_superuser = is_administrator
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = tuple(
                set(kwargs["update_fields"]) | {"is_staff", "is_superuser"}
            )
        if self.pk:
            profile = StudentProfile.objects.filter(user_id=self.pk).first()
            if profile and self.role != self.Role.STUDENT:
                raise ValidationError("A user with a student profile must keep the student role.")
            if profile and profile.student_number != self.username:
                raise ValidationError("Username must match the existing student number.")
        return super().save(*args, **kwargs)


class StudentProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    student_number = models.CharField(max_length=50, unique=True)
    program = models.CharField(max_length=150)
    year_level = models.CharField(max_length=30)
    contact_number = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ("student_number",)

    def clean(self):
        super().clean()
        errors = {}
        if self.user_id and self.user.role != User.Role.STUDENT:
            errors["user"] = "Student profiles can only belong to student users."
        if self.user_id and self.student_number != self.user.username:
            errors["student_number"] = "Student number must match the username."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

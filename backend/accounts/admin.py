from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from .models import StudentProfile, User


class StudentProfileInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        active_profiles = [
            form
            for form in self.forms
            if form.cleaned_data and not form.cleaned_data.get("DELETE", False)
        ]
        if self.instance.role == User.Role.STUDENT and len(active_profiles) != 1:
            raise ValidationError("Student users require exactly one student profile.")
        if self.instance.role != User.Role.STUDENT and active_profiles:
            raise ValidationError("Only student users can have a student profile.")


class StudentProfileInline(admin.StackedInline):
    model = StudentProfile
    formset = StudentProfileInlineFormSet
    can_delete = False
    extra = 0
    max_num = 1


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Document request access", {"fields": ("role",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Document request access", {"fields": ("role",)}),
    )
    list_display = ("username", "email", "role", "is_active", "is_staff")
    list_filter = UserAdmin.list_filter + ("role",)
    inlines = (StudentProfileInline,)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("student_number", "student_name", "program", "year_level")
    search_fields = (
        "student_number",
        "user__first_name",
        "user__last_name",
        "program",
    )

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Student")
    def student_name(self, profile):
        return profile.user.get_full_name() or profile.user.username

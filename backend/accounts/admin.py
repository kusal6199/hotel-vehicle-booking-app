from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class ProjectUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Project role", {"fields": ("role",)}),)
    list_display = ("id", *UserAdmin.list_display, "role")

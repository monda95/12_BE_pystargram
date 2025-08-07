from django.contrib import admin
from django.contrib.auth import get_user_model

from post.models import Post

User = get_user_model()

# Register your models here.
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    ...
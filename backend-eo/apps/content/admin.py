from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Article, Author, SavedPost


@admin.register(Author)
class AuthorAdmin(ModelAdmin):
    list_display = ["name", "role", "status"]
    list_filter = ["status"]
    search_fields = ["name"]


@admin.register(Article)
class ArticleAdmin(ModelAdmin):
    list_display = ["title", "category", "status", "featured", "published_at"]
    list_filter = ["category", "status", "featured", "is_premium"]
    search_fields = ["title", "slug", "summary"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(SavedPost)
class SavedPostAdmin(ModelAdmin):
    list_display = ["user", "article_slug", "saved_at"]
    search_fields = ["article_slug", "user__email"]

from django.contrib import admin
from .models import SavedStudy, SportsWatch, SportsNotice


@admin.register(SavedStudy, SportsWatch, SportsNotice)
class SportsAdmin(admin.ModelAdmin):
    # Community rounds use the validated staff API; no unrestricted direct edits.
    list_per_page = 50

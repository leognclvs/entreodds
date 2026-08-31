from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import (
    Competition,
    CompetitionChampion,
    CompetitionRule,
    CompetitionSeason,
    Country,
    Match,
    MatchEvent,
    Player,
    PlayerMatchStat,
    PlayerSeason,
    PlayerTransfer,
    Season,
    StandingsAdjustment,
    Team,
    TeamSeason,
)


@admin.register(Country)
class CountryAdmin(ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Competition)
class CompetitionAdmin(ModelAdmin):
    list_display = ["name", "country", "format", "level"]
    list_filter = ["format", "country"]
    search_fields = ["name", "short_name"]


@admin.register(Team)
class TeamAdmin(ModelAdmin):
    list_display = ["name", "country", "founded_year"]
    list_filter = ["country"]
    search_fields = ["name", "short_name"]


@admin.register(Player)
class PlayerAdmin(ModelAdmin):
    list_display = ["name", "team", "position", "nationality", "age"]
    list_filter = ["position", "nationality"]
    search_fields = ["name"]


@admin.register(PlayerTransfer)
class PlayerTransferAdmin(ModelAdmin):
    list_display = ["player", "from_team", "to_team", "transfer_date"]
    search_fields = ["player__name"]


@admin.register(Season)
class SeasonAdmin(ModelAdmin):
    list_display = ["name", "competition", "status", "is_current"]
    list_filter = ["status", "is_current"]
    search_fields = ["name"]


@admin.register(CompetitionSeason)
class CompetitionSeasonAdmin(ModelAdmin):
    list_display = ["competition", "season"]


@admin.register(TeamSeason)
class TeamSeasonAdmin(ModelAdmin):
    list_display = ["team", "season", "competition", "division"]


@admin.register(PlayerSeason)
class PlayerSeasonAdmin(ModelAdmin):
    list_display = ["player", "team", "season", "jersey_number"]


@admin.register(CompetitionRule)
class CompetitionRuleAdmin(ModelAdmin):
    list_display = ["competition", "rule_type", "position_from", "position_to", "description"]
    list_filter = ["rule_type"]


@admin.register(CompetitionChampion)
class CompetitionChampionAdmin(ModelAdmin):
    list_display = ["competition", "season", "team_name"]


@admin.register(StandingsAdjustment)
class StandingsAdjustmentAdmin(ModelAdmin):
    list_display = ["team", "competition", "season", "points_delta"]


@admin.register(Match)
class MatchAdmin(ModelAdmin):
    list_display = ["__str__", "competition", "status", "date"]
    list_filter = ["status", "competition"]
    search_fields = ["home_team_name", "away_team_name", "competition_name"]


@admin.register(MatchEvent)
class MatchEventAdmin(ModelAdmin):
    list_display = ["match", "minute", "type", "team", "player_name"]
    list_filter = ["type"]


@admin.register(PlayerMatchStat)
class PlayerMatchStatAdmin(ModelAdmin):
    list_display = ["player_name", "match", "team", "goals", "assists", "rating"]
    search_fields = ["player_name"]

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GameMeta:
    game_id: str
    season: int
    date: str
    game_number: str
    away_team_id: str
    home_team_id: str
    away_score: int | None
    home_score: int | None
    winning_team_id: str | None
    official_win_pitcher_id: str | None
    official_win_pitcher_name: str | None
    official_loss_pitcher_id: str | None
    official_save_pitcher_id: str | None
    source: str


@dataclass(frozen=True)
class PitcherGameLine:
    game_id: str
    season: int
    date: str
    team_id: str
    opponent_id: str | None
    home_away: str | None
    team_won: bool | None
    pitcher_id: str
    pitcher_name: str | None
    pitcher_seq: int | None
    ip_outs: int
    official_win_flag: bool
    official_loss_flag: bool
    official_save_flag: bool
    source: str
    source_player_id_type: str
    source_file: str | None = None

    @property
    def ip_decimal(self) -> str:
        innings, outs = divmod(self.ip_outs, 3)
        return f"{innings}.{outs}"

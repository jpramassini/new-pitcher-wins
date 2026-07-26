from __future__ import annotations

import unittest

from new_wins.assign import assign_new_wins
from new_wins.mlb_statsapi import parse_ip_outs
from new_wins.models import PitcherGameLine
from new_wins.retrosheet import _csv_fields


def line(
    pitcher_id: str,
    ip_outs: int,
    team_won: bool,
    official_win: bool = False,
    pitcher_seq: int = 1,
) -> PitcherGameLine:
    return PitcherGameLine(
        game_id="AAA202001010",
        season=2020,
        date="20200101",
        team_id="AAA" if team_won else "BBB",
        opponent_id="BBB" if team_won else "AAA",
        home_away="home" if team_won else "away",
        team_won=team_won,
        pitcher_id=pitcher_id,
        pitcher_name=pitcher_id,
        pitcher_seq=pitcher_seq,
        ip_outs=ip_outs,
        official_win_flag=official_win,
        official_loss_flag=False,
        official_save_flag=False,
        source="test",
        source_player_id_type="test",
        source_file=None,
    )


class NewWinsTests(unittest.TestCase):
    def test_assigns_new_win_to_most_outs_on_winning_team(self) -> None:
        games, seasons, coverage = assign_new_wins(
            [
                line("win_official", 3, True, official_win=True),
                line("workhorse", 18, True),
                line("loser", 27, False),
            ]
        )

        by_pitcher = {row["pitcher_id"]: row for row in games}
        self.assertIs(by_pitcher["workhorse"]["new_win_flag"], True)
        self.assertEqual(by_pitcher["workhorse"]["new_win_share"], 1)
        self.assertIs(by_pitcher["win_official"]["official_win_flag"], True)
        self.assertIs(by_pitcher["win_official"]["new_win_flag"], False)
        self.assertIs(coverage[0]["most_ip_tie_flag"], False)

    def test_assigns_new_win_to_earliest_pitcher_when_most_outs_tie(self) -> None:
        games, _, coverage = assign_new_wins(
            [
                line("a", 18, True, official_win=True, pitcher_seq=2),
                line("b", 18, True, pitcher_seq=1),
                line("c", 6, False),
            ]
        )

        shares = {row["pitcher_id"]: row["new_win_share"] for row in games}
        self.assertEqual(shares["a"], 0)
        self.assertEqual(shares["b"], 1)
        self.assertIs(coverage[0]["most_ip_tie_flag"], True)

    def test_default_new_win_requires_fifteen_outs_but_alternate_does_not(self) -> None:
        games, seasons, coverage = assign_new_wins(
            [
                line("bulk", 14, True),
                line("reliever", 6, True, official_win=True),
                line("loser", 27, False),
            ]
        )

        by_pitcher = {row["pitcher_id"]: row for row in games}
        self.assertIs(by_pitcher["bulk"]["new_win_flag"], False)
        self.assertEqual(by_pitcher["bulk"]["new_win_share"], 0)
        self.assertIs(by_pitcher["bulk"]["most_outs_new_win_flag"], True)
        self.assertEqual(by_pitcher["bulk"]["most_outs_new_win_share"], 1)
        self.assertEqual(coverage[0]["new_winner_count"], 0)
        self.assertEqual(coverage[0]["most_outs_new_winner_count"], 1)
        bulk_season = next(row for row in seasons if row["pitcher_id"] == "bulk")
        self.assertEqual(bulk_season["new_wins"], 0)
        self.assertEqual(bulk_season["most_outs_new_wins"], 1)

    def test_parse_statsapi_ip_string(self) -> None:
        self.assertEqual(parse_ip_outs("6.0"), 18)
        self.assertEqual(parse_ip_outs("6.1"), 19)
        self.assertEqual(parse_ip_outs("0.2"), 2)

    def test_csv_fields_handles_quotes(self) -> None:
        self.assertEqual(
            _csv_fields('info,scorer,"Last, First"'), ["info", "scorer", "Last, First"]
        )


if __name__ == "__main__":
    unittest.main()

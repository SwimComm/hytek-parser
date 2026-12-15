import datetime
import unittest

from hytek_parser.hy3.schemas import (
    Meet, ParsedHytekFile, Team,
)
from hytek_parser.hy3.line_parsers.d_swimmer_parsers import d1_parser
from hytek_parser.hy3.line_parsers.f_relay_parsers import (
    f1_parser, f2_parser, f3_parser, resolve_pending_relay_legs,
)


class TestF2ResultDateColumn(unittest.TestCase):
    """Blank or invalid F2 dates must not discard otherwise valid results."""

    def _build_file_with_relay_entry(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "foo", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        # F1 — declare the relay entry. Use a real-shaped F1 line (will be
        # replaced/extended in Task 2 tests when per-entry attribution lands).
        f1_line = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        file = f1_parser(f1_line, file, opts)
        return file, opts

    def test_f2_parser_with_blank_date_does_not_raise(self):
        file, opts = self._build_file_with_relay_entry()
        # F2 line with finals time, blank date column (positions 103-110 are spaces)
        f2_line = "F2F  111.06Y       0  2  6  4   4  0  111.00  111.16    0.00       111.06     0.00                                              46"
        result = f2_parser(f2_line, file, opts)
        event_num, event = result.meet.last_event
        entry = event.last_entry
        self.assertIsNotNone(entry.finals_time)
        self.assertEqual(111.06, entry.finals_time)
        self.assertIsNone(entry.finals_date)

    def test_f2_parser_with_invalid_date_does_not_raise(self):
        file, opts = self._build_file_with_relay_entry()
        f2_line = "F2F  111.06Y       0  2  6  4   4  0  111.00  111.16    0.00       111.06     0.00                    99999999                  46"
        result = f2_parser(f2_line, file, opts)
        entry = result.meet.last_event[1].last_entry
        self.assertEqual(111.06, entry.finals_time)
        self.assertIsNone(entry.finals_date)


class TestF1PerEntryAttribution(unittest.TestCase):
    """Bug 2-A — relay_team_id and relay_swim_team_code must live on
    EventEntry (not Event), so that two relays from different teams in the
    same event are distinct entries with correct attribution."""

    def _make_file(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "AHC",
            Team("AHC Team", "AHC", "ahc", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        return file, opts

    def test_two_teams_same_event_yield_two_entries_with_per_entry_attribution(self):
        file, opts = self._make_file()
        # F1 for AHC's A relay, event 2 (200 medley, 13-14 girls)
        f1_a = "F1AHC  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        # F1 for HA's A relay, same event 2 — DIFFERENT seed time so identity
        # is unambiguous even before we add per-entry attribution
        f1_b = "F1HA   A   0FFG   200E  0109  0S 30.00  2   111.40Y  111.40Y   54.00    0.00   NN   4           NA                              98"
        file = f1_parser(f1_a, file, opts)
        file = f1_parser(f1_b, file, opts)
        event = file.meet.events["2"]

        self.assertEqual(2, len(event.entries), "expected two distinct entries (AHC + HA)")
        self.assertEqual("AHC", event.entries[0].relay_swim_team_code)
        self.assertEqual("A", event.entries[0].relay_team_id)
        self.assertEqual("HA", event.entries[1].relay_swim_team_code)
        self.assertEqual("A", event.entries[1].relay_team_id)

    def test_same_seed_time_two_teams_same_event_yield_two_entries(self):
        """Stronger guard for Bug 2-A: with the pre-fix logic, two relays
        from different teams with identical seed times collapsed into one
        EventEntry because the identity tuple was (swimmers=[], event_number,
        seed_time, ...). Type-aware same_swimmer_entry_as must keep them
        distinct."""
        file, opts = self._make_file()
        # Both relays use the SAME seed time (112.37) — this is the actual
        # collapse-bug scenario. Pre-fix: one collapsed entry. Post-fix: two.
        f1_a = "F1AHC  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        f1_b = "F1HA   A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              98"
        file = f1_parser(f1_a, file, opts)
        file = f1_parser(f1_b, file, opts)
        event = file.meet.events["2"]

        self.assertEqual(2, len(event.entries),
                         "same seed time must not collapse different teams")
        self.assertEqual("AHC", event.entries[0].relay_swim_team_code)
        self.assertEqual("HA", event.entries[1].relay_swim_team_code)


class TestF3DictKeyedSwimmers(unittest.TestCase):
    """Bug 2-B — F3 must populate entry.swimmers as dict[int, Swimmer]
    keyed by leg number, preserving leg numbers including alternates
    (legs 5..8) without conflating them with racers."""

    def _file_with_relay_entry_and_4_swimmers(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "foo", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        # Set up 8 swimmers in the meet so F3 can resolve any of them
        # D1 format: pos3=gender(1), pos4-8=meet_id(5), pos9-28=last_name(20),
        #            pos29-48=first_name(20), pos89-96=dob(8), pos97-99=age(3)
        for i in range(1, 9):
            ln = f"LastName{i}"
            fn = f"First{i}"
            d_line = f"D1M{i:5d}{ln:<20}{fn:<20}                                        10272010 13                             {i:02d}"
            file = d1_parser(d_line, file, opts)
        # F1 for the relay
        f1_line = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        file = f1_parser(f1_line, file, opts)
        return file, opts

    def test_f3_with_4_swimmers_yields_dict_keyed_1_to_4(self):
        file, opts = self._file_with_relay_entry_and_4_swimmers()
        # F3 line: 4 swimmers in legs 1, 2, 3, 4
        # Format: 'F3 ' + per-entry blocks (13 chars each: 5-char meet_id, 6-char pad, 1-char leg, 1-char filler)
        f3_line = "F3     1      1     2      2     3      3     4      4                                                                                                                        "
        result = f3_parser(f3_line, file, opts)
        entry = result.meet.last_event[1].last_entry
        self.assertIsInstance(entry.swimmers, dict)
        self.assertEqual(set(entry.swimmers.keys()), {1, 2, 3, 4})

    def test_f3_with_8_swimmers_keeps_all_8_keyed(self):
        file, opts = self._file_with_relay_entry_and_4_swimmers()
        # F3 line: 8 swimmers in legs 1..8 (4 racers + 4 alternates)
        f3_line = "F3     1      1     2      2     3      3     4      4     5      5     6      6     7      7     8      8              "
        result = f3_parser(f3_line, file, opts)
        entry = result.meet.last_event[1].last_entry
        self.assertEqual(set(entry.swimmers.keys()), {1, 2, 3, 4, 5, 6, 7, 8})

    @staticmethod
    def _f3_line(pairs):
        # Build an F3 line from (meet_id, leg) pairs. Each 13-char block is a
        # 5-char right-justified meet_id (cols 4-8), 6 pad, 1-char leg (col 15), pad.
        line = "F3 "
        for mid, leg in pairs:
            line += f"{mid:>5d}" + " " * 6 + f"{leg:d}" + " "
        return line

    def test_f3_unrostered_swimmer_id_is_skipped_not_raised(self):
        # Regression: an F3 relay leg referencing a swimmer meet-id with no D1
        # roster record in the file must be skipped, not raise KeyError. Roster
        # has ids 1..8; id 42 is absent, so leg 1 is dropped and 2..4 are kept.
        file, opts = self._file_with_relay_entry_and_4_swimmers()
        f3_line = self._f3_line([(42, 1), (2, 2), (3, 3), (4, 4)])
        result = f3_parser(f3_line, file, opts)  # must not raise
        entry = result.meet.last_event[1].last_entry
        self.assertEqual(set(entry.swimmers.keys()), {2, 3, 4})

    def test_f3_all_unrostered_yields_empty_swimmers_no_raise(self):
        # Every leg references an absent id → empty swimmers dict, still no raise
        # (the empty-dict age guard already handles this downstream).
        file, opts = self._file_with_relay_entry_and_4_swimmers()
        f3_line = self._f3_line([(40, 1), (41, 2), (42, 3), (43, 4)])
        result = f3_parser(f3_line, file, opts)  # must not raise
        entry = result.meet.last_event[1].last_entry
        self.assertEqual(entry.swimmers, {})


class TestF1FloatDistance(unittest.TestCase):
    """distance is a float on relay events too, so non-integer open-water
    distances survive the parse, mirroring E1 behaviour."""

    def _make_file(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "TST",
            Team("Test Team", "TST", "TST", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        return file, opts

    def test_float_distance_preserved(self):
        """'   2.4' (open-water relay) -> distance=2.4."""
        file, opts = self._make_file()
        # distance field (cols 16-21) = '   2.4'; safe_cast(float, '2.4') -> 2.4
        f1 = "F1TST  A   0FFG   2.4E  0109  0S 30.00  4   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        file = f1_parser(f1, file, opts)
        event = file.meet.events["4"]
        self.assertEqual(2.4, event.distance)


class TestF2BackupTimingFields(unittest.TestCase):
    """F2 timing fields. Same offsets as E2 for the five timing
    columns; alt_time_code at col 111 (NOT 96) because F2's date is at col 103."""

    def _build_file_with_relay_entry(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "FOO", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        f1_line = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        file = f1_parser(f1_line, file, opts)
        return file, opts

    def test_f2_with_buttons_and_alt_code_at_col_111(self):
        file, opts = self._build_file_with_relay_entry()
        # F2 with pad+buttons populated and 'A' alt-code at col 111. F2 date at cols 103-110.
        # Verified offsets: button_1(39-46)=108.20, button_2(47-54)=108.10,
        # button_3(55-62)=0.00, pad(63-74)=108.15, backup_4(75-82)=0.00,
        # date(103-110)=02012025, alt_code(111)=A
        f2_line = "F2F  108.15Y        0  2  6  4   4  0   108.20  108.10    0.00      108.15    0.00                    02012025A                 46"
        file = f2_parser(f2_line, file, opts)
        event = file.meet.events[list(file.meet.events.keys())[0]]
        entry = event.last_entry
        self.assertAlmostEqual(108.15, entry.finals_time, places=2)
        self.assertAlmostEqual(108.20, entry.finals_button_1_time, places=2)
        self.assertAlmostEqual(108.10, entry.finals_button_2_time, places=2)
        self.assertIsNone(entry.finals_button_3_time)   # 0.00 → None
        self.assertAlmostEqual(108.15, entry.finals_pad_time, places=2)
        self.assertIsNone(entry.finals_backup_4_time)   # 0.00 → None
        self.assertEqual("A", entry.finals_alt_time_code)

    def test_f2_blank_alt_code(self):
        file, opts = self._build_file_with_relay_entry()
        # F2 with blank alt_code at col 111 — should surface as None
        # Verified offsets: button_1(39-46)=111.00, button_2(47-54)=111.16,
        # pad(63-74)=111.06, date(103-110)=02012025, alt_code(111)=blank
        f2_line = "F2F  111.06Y        0  2  6  4   4  0   111.00  111.16    0.00      111.06    0.00                    02012025                  46"
        file = f2_parser(f2_line, file, opts)
        event = file.meet.events[list(file.meet.events.keys())[0]]
        entry = event.last_entry
        self.assertAlmostEqual(111.06, entry.finals_time, places=2)
        self.assertAlmostEqual(111.00, entry.finals_button_1_time, places=2)
        self.assertAlmostEqual(111.16, entry.finals_button_2_time, places=2)
        self.assertAlmostEqual(111.06, entry.finals_pad_time, places=2)
        self.assertIsNone(entry.finals_alt_time_code)


class TestF2ReactionTimes(unittest.TestCase):
    """F2 cols 83-102 carry four reaction times: leg 1 is a block start,
    legs 2-4 are exchange takeovers."""

    def _build_file_with_relay_entry(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "FOO", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        f1_line = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        file = f1_parser(f1_line, file, opts)
        return file, opts

    def test_f2_four_reaction_times_with_negative_takeover(self):
        """Real row: 2026 CA SCS Summer A-G Champs. Leg 4 exchanged early."""
        file, opts = self._build_file_with_relay_entry()
        f2 = "F2F  121.77L       0  1  6  3  11  0  121.70  121.98    0.00       121.77     0.00 0.64 0.47 0.40-0.2907242026    0       0     19"
        self.assertEqual(130, len(f2))
        file = f2_parser(f2, file, opts)
        entry = file.meet.last_event[1].last_entry
        rts = entry.finals_reaction_times
        self.assertEqual(4, len(rts))
        self.assertAlmostEqual(0.64, rts[0], places=2)
        self.assertAlmostEqual(0.47, rts[1], places=2)
        self.assertAlmostEqual(0.40, rts[2], places=2)
        self.assertAlmostEqual(-0.29, rts[3], places=2)

    def test_f2_nrt_sentinel_and_signed_zero(self):
        """Real row: 2019 MT Western Zone Age Group Champs.

        Leg 1 writes '+0.00'; the three takeover slots write the literal NRT
        ('No Reaction Time'). All four mean 'not recorded'.
        """
        file, opts = self._build_file_with_relay_entry()
        f2 = "F2F  272.84L       0  2  1  5  19  0  273.04  272.96    0.00       272.84     0.00+0.00  NRT  NRT  NRT08072019            0     80"
        self.assertEqual(130, len(f2))
        file = f2_parser(f2, file, opts)
        entry = file.meet.last_event[1].last_entry
        self.assertEqual([None, None, None, None], entry.finals_reaction_times)

    def test_f2_reaction_times_do_not_shift_the_date(self):
        """Offset regression: F2's date sits at col 103, after all four slots."""
        file, opts = self._build_file_with_relay_entry()
        f2 = "F2F  272.84L       0  2  1  5  19  0  273.04  272.96    0.00       272.84     0.00+0.00  NRT  NRT  NRT08072019            0     80"
        file = f2_parser(f2, file, opts)
        entry = file.meet.last_event[1].last_entry
        self.assertEqual(datetime.date(2019, 8, 7), entry.finals_date)
        self.assertAlmostEqual(272.84, entry.finals_pad_time, places=2)


class TestF2DqSlotAnchor(unittest.TestCase):
    """f2_parser anchors the DQ slot it populates under opts[LAST_DQ_SLOT_KEY],
    mirroring e2_parser, so relay H1/H2 detail lines attach to the right slot."""

    def _build_file_with_relay_entry(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "FOO", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        f1_line = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
        file = f1_parser(f1_line, file, opts)
        return file, opts

    @staticmethod
    def _f2_dq(result_type, dq_code):
        base = "F2F  121.77L       0  1  6  3  11  0  121.70  121.98    0.00       121.77     0.00 0.64 0.47 0.40-0.2907242026    0       0     19"
        line = list(base)
        line[2] = result_type          # col 3: P / S / F
        line[12] = "Q"                 # col 13: DISQUALIFICATION time code
        line[13], line[14] = dq_code[0], dq_code[1]  # cols 14-15: DQ code
        return "".join(line)

    def test_finals_relay_dq_sets_anchor(self):
        from hytek_parser.hy3.line_parsers.h_dq_parsers import LAST_DQ_SLOT_KEY
        file, opts = self._build_file_with_relay_entry()
        # 6A = relay stroke infraction, swimmer 1 — an H2 code cannot self-identify
        # this slot, so the anchor is the only signal.
        file = f2_parser(self._f2_dq("F", "6A"), file, opts)
        self.assertEqual("finals_dq_info", opts[LAST_DQ_SLOT_KEY])

    def test_non_dq_relay_clears_anchor(self):
        from hytek_parser.hy3.line_parsers.h_dq_parsers import LAST_DQ_SLOT_KEY
        file, opts = self._build_file_with_relay_entry()
        opts[LAST_DQ_SLOT_KEY] = "finals_dq_info"  # stale
        clean = "F2F  121.77L       0  1  6  3  11  0  121.70  121.98    0.00       121.77     0.00 0.64 0.47 0.40-0.2907242026    0       0     19"
        file = f2_parser(clean, file, opts)
        self.assertIsNone(opts[LAST_DQ_SLOT_KEY])


if __name__ == "__main__":
    unittest.main()


class TestF3RoundRosters(unittest.TestCase):
    """A relay that swims two rounds is written as two consecutive F1 blocks of
    one team and letter, each with its own F2 result and F3 roster. The blocks
    merge into one entry, so each round's F3 roster is kept apart in
    entry.round_swimmers, keyed by the round letter on the F3 line."""

    F1 = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
    F2F = "F2F  111.06Y       0  2  6  4   4  0  111.00  111.16    0.00       111.06     0.00                    10272023                  46"
    F2P = "F2P  113.27Y       0  2  5  3   7  0    0.00    0.00  113.31       113.27     0.00                    10252023                  36"

    def _file(self):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "foo", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        for i in range(101, 109):
            ln, fn = f"Swimmer{i}", f"First{i}"
            d_line = f"D1F{i:5d}{ln:<20}{fn:<20}                                        10272010 13                             00"
            file = d1_parser(d_line, file, opts)
        return file, opts

    @staticmethod
    def _f3(rnd, legs):
        """legs: [(meet_id, leg)] -> an F3 line with the given round letter."""
        body = "".join(f"F{mid:5d}Swimm{rnd}{leg}" for mid, leg in legs)
        return f"F3{body:<128}00"

    def _block(self, file, opts, f2, f3):
        file = f1_parser(self.F1, file, opts)
        file = f2_parser(f2, file, opts)
        return f3_parser(f3, file, opts)

    def _entry(self, file):
        event = file.meet.events["2"]
        self.assertEqual(1, len(event.entries))
        return event.entries[0]

    def test_finals_then_prelim_keeps_both_rounds(self):
        file, opts = self._file()
        finals = [(101, 1), (102, 2), (103, 3), (104, 4), (105, 5), (106, 6), (107, 7), (108, 8)]
        prelim = [(105, 1), (106, 2), (107, 3), (108, 4), (101, 5), (102, 6), (103, 7), (104, 8)]
        file = self._block(file, opts, self.F2F, self._f3("F", finals))
        file = self._block(file, opts, self.F2P, self._f3("P", prelim))
        entry = self._entry(file)
        self.assertEqual(101, entry.round_swimmers["F"][1].meet_id)
        self.assertEqual(105, entry.round_swimmers["P"][1].meet_id)
        self.assertEqual(105, entry.swimmers[1].meet_id)  # v3.1.0: the last F3 line

    def test_prelim_then_finals_keeps_both_rounds(self):
        file, opts = self._file()
        prelim = [(105, 1), (106, 2), (107, 3), (108, 4)]
        finals = [(101, 1), (102, 2), (103, 3), (104, 4)]
        file = self._block(file, opts, self.F2P, self._f3("P", prelim))
        file = self._block(file, opts, self.F2F, self._f3("F", finals))
        entry = self._entry(file)
        self.assertEqual(101, entry.round_swimmers["F"][1].meet_id)
        self.assertEqual(105, entry.round_swimmers["P"][1].meet_id)
        self.assertEqual(101, entry.swimmers[1].meet_id)

    def test_prelim_line_with_only_an_alternate(self):
        file, opts = self._file()
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        file = self._block(file, opts, self.F2P, self._f3("P", [(105, 5)]))
        entry = self._entry(file)
        self.assertEqual({1: 101, 2: 102, 3: 103, 4: 104},
                         {k: s.meet_id for k, s in entry.round_swimmers["F"].items()})
        self.assertEqual({5: 105}, {k: s.meet_id for k, s in entry.round_swimmers["P"].items()})
        self.assertEqual({5}, set(entry.swimmers))

    def test_two_lines_same_round_last_wins(self):
        file, opts = self._file()
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        file = f3_parser(self._f3("F", [(105, 1), (106, 2), (107, 3), (108, 4)]), file, opts)
        entry = self._entry(file)
        self.assertEqual(105, entry.round_swimmers["F"][1].meet_id)
        self.assertEqual({"F"}, set(entry.round_swimmers))

    def test_single_round_matches_swimmers(self):
        file, opts = self._file()
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        entry = self._entry(file)
        self.assertEqual({"F": {k: s.meet_id for k, s in entry.swimmers.items()}},
                         {r: {k: s.meet_id for k, s in sw.items()}
                          for r, sw in entry.round_swimmers.items()})


class TestF3LateRosterLegs(unittest.TestCase):
    """An F3 leg can name a swimmer whose D1 line comes later in the file (a
    later team block). The leg is kept and filled by resolve_pending_relay_legs
    once the whole file is read."""

    F1 = TestF3RoundRosters.F1
    F2F = TestF3RoundRosters.F2F
    F2P = TestF3RoundRosters.F2P

    def _file(self, ids=()):
        opts = {"default_country": "USA"}
        file = ParsedHytekFile()
        file.meet = Meet()
        file.meet.last_team = (
            "FOO",
            Team("Foo Bar", "FOO", "foo", "", "", "", "", "", "", "", "", "", "", "", {}),
        )
        for i in ids:
            file = self._d1(file, opts, i)
        return file, opts

    @staticmethod
    def _d1(file, opts, i):
        ln, fn = f"Swimmer{i}", f"First{i}"
        d_line = f"D1F{i:5d}{ln:<20}{fn:<20}                                        10272010 13                             00"
        return d1_parser(d_line, file, opts)

    _f3 = staticmethod(TestF3RoundRosters._f3)

    def _block(self, file, opts, f2, f3):
        file = f1_parser(self.F1, file, opts)
        file = f2_parser(f2, file, opts)
        return f3_parser(f3, file, opts)

    def _entry(self, file):
        event = file.meet.events["2"]
        self.assertEqual(1, len(event.entries))
        return event.entries[0]

    @staticmethod
    def _ids(d, legs):
        return [d[k].meet_id for k in legs]

    def test_late_leg_is_filled_after_resolve(self):
        file, opts = self._file([101, 102])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (103, 2), (102, 3), (104, 4)]))
        file = self._d1(file, opts, 103)
        file = self._d1(file, opts, 104)
        entry = self._entry(file)
        self.assertEqual({1, 3}, set(entry.swimmers))
        self.assertEqual(2, resolve_pending_relay_legs(file))
        self.assertEqual([101, 103, 102, 104], self._ids(entry.swimmers, (1, 2, 3, 4)))
        self.assertEqual([101, 103, 102, 104],
                         self._ids(entry.round_swimmers["F"], (1, 2, 3, 4)))
        self.assertEqual([], file.pending_relay_legs)

    def test_late_leg_lands_in_its_own_round(self):
        file, opts = self._file([101, 102, 103, 104, 106, 107, 108])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        file = self._block(file, opts, self.F2P,
                           self._f3("P", [(105, 1), (106, 2), (107, 3), (108, 4)]))
        file = self._d1(file, opts, 105)
        entry = self._entry(file)
        self.assertEqual(1, resolve_pending_relay_legs(file))
        self.assertEqual(105, entry.round_swimmers["P"][1].meet_id)
        self.assertEqual([101, 102, 103, 104], self._ids(entry.round_swimmers["F"], (1, 2, 3, 4)))

    def test_superseded_line_fill_does_not_leak(self):
        file, opts = self._file([101, 102, 104, 105, 106, 107, 108])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (103, 2), (102, 3), (104, 4)]))
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(105, 1), (106, 2), (107, 3), (108, 4)]))
        file = self._d1(file, opts, 103)
        entry = self._entry(file)
        resolve_pending_relay_legs(file)
        self.assertEqual({1: 105, 2: 106, 3: 107, 4: 108},
                         {k: s.meet_id for k, s in entry.round_swimmers["F"].items()})
        self.assertEqual({1: 105, 2: 106, 3: 107, 4: 108},
                         {k: s.meet_id for k, s in entry.swimmers.items()})

    def test_id_without_d1_stays_dropped(self):
        file, opts = self._file([101, 102, 103])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (199, 4)]))
        entry = self._entry(file)
        self.assertEqual(0, resolve_pending_relay_legs(file))
        self.assertNotIn(4, entry.swimmers)
        self.assertNotIn(4, entry.round_swimmers["F"])

    def test_late_alternate_filled(self):
        file, opts = self._file([101, 102, 103, 104])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4), (105, 5)]))
        file = self._d1(file, opts, 105)
        entry = self._entry(file)
        resolve_pending_relay_legs(file)
        self.assertEqual(105, entry.swimmers[5].meet_id)

    def test_same_swimmer_resolved_and_late(self):
        file, opts = self._file([101, 102, 104, 105, 106, 107, 108])
        # relay A names 103 before its D1 line exists.
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (103, 2), (102, 3), (104, 4)]))
        file = self._d1(file, opts, 103)
        # relay B (another letter) names 103 after it is rostered.
        f1_b = self.F1[:7] + "B" + self.F1[8:]
        file = f1_parser(f1_b, file, opts)
        file = f2_parser(self.F2F, file, opts)
        file = f3_parser(self._f3("F", [(105, 1), (103, 2), (106, 3), (107, 4)]), file, opts)
        event = file.meet.events["2"]
        self.assertEqual(2, len(event.entries))
        resolve_pending_relay_legs(file)
        for entry in event.entries:
            self.assertIs(file.meet.swimmers[103], entry.swimmers[2])
            self.assertIs(file.meet.swimmers[103], entry.round_swimmers["F"][2])

    def test_never_overwrites_a_set_leg(self):
        file, opts = self._file([101, 102])
        d = {1: file.meet.swimmers[102]}
        r = {1: file.meet.swimmers[102]}
        file.pending_relay_legs.append((101, 1, d, r))
        self.assertEqual(0, resolve_pending_relay_legs(file))
        self.assertEqual(102, d[1].meet_id)
        self.assertEqual(102, r[1].meet_id)
        self.assertEqual([], file.pending_relay_legs)

    def test_counts_a_leg_absent_from_one_of_its_dicts(self):
        file, opts = self._file([101, 102])
        d = {1: file.meet.swimmers[102]}
        r = {}
        file.pending_relay_legs.append((101, 1, d, r))
        self.assertEqual(1, resolve_pending_relay_legs(file))
        self.assertEqual(102, d[1].meet_id)
        self.assertEqual(101, r[1].meet_id)

    def test_later_line_of_never_rostered_ids_keeps_earlier_roster(self):
        file, opts = self._file([101, 102, 103, 104])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        file = self._block(file, opts, self.F2F, self._f3("F", [(198, 1), (199, 2)]))
        entry = self._entry(file)
        self.assertEqual(0, resolve_pending_relay_legs(file))
        self.assertEqual([101, 102, 103, 104], self._ids(entry.round_swimmers["F"], (1, 2, 3, 4)))

    def test_later_line_of_late_ids_replaces_earlier_roster(self):
        file, opts = self._file([101, 102, 103, 104])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(105, 1), (106, 2), (107, 3), (108, 4)]))
        entry = self._entry(file)
        self.assertEqual([101, 102, 103, 104], self._ids(entry.round_swimmers["F"], (1, 2, 3, 4)))
        for i in (105, 106, 107, 108):
            file = self._d1(file, opts, i)
        self.assertEqual(4, resolve_pending_relay_legs(file))
        self.assertEqual([105, 106, 107, 108], self._ids(entry.round_swimmers["F"], (1, 2, 3, 4)))
        self.assertEqual([105, 106, 107, 108], self._ids(entry.swimmers, (1, 2, 3, 4)))

    def test_third_resolved_line_beats_late_second_line(self):
        file, opts = self._file([101, 102, 103, 104])
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(105, 1), (106, 2), (107, 3), (108, 4)]))
        file = self._block(file, opts, self.F2F,
                           self._f3("F", [(101, 1), (102, 2), (103, 3), (104, 4)]))
        for i in (105, 106, 107, 108):
            file = self._d1(file, opts, i)
        entry = self._entry(file)
        third = entry.round_swimmers["F"]
        resolve_pending_relay_legs(file)
        self.assertIs(third, entry.round_swimmers["F"])
        self.assertEqual([101, 102, 103, 104], self._ids(entry.round_swimmers["F"], (1, 2, 3, 4)))

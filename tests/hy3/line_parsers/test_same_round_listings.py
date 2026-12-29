"""A swimmer or relay listed twice in one event: two rounds, or one round twice."""
import tempfile
import unittest
from pathlib import Path

from hytek_parser import parse_hy3
from hytek_parser.hy3.enums import Gender, WithTimeTimeCode
from hytek_parser.hy3.line_parsers.c_team_parsers import c1_parser
from hytek_parser.hy3.line_parsers.d_swimmer_parsers import d1_parser
from hytek_parser.hy3.line_parsers.e_event_parsers import e1_parser, e2_parser
from hytek_parser.hy3.line_parsers.f_relay_parsers import (
    f1_parser,
    f2_parser,
    f3_parser,
    resolve_pending_relay_legs,
)
from hytek_parser.hy3.line_parsers.g_split_parsers import g1_parser
from hytek_parser.hy3.line_parsers.h_dq_parsers import h1_parser, h2_parser
from hytek_parser.hy3.schemas import Meet, ParsedHytekFile

PARSERS = {
    "C1": c1_parser,
    "D1": d1_parser,
    "E1": e1_parser,
    "E2": e2_parser,
    "F1": f1_parser,
    "F2": f2_parser,
    "F3": f3_parser,
    "G1": g1_parser,
    "H1": h1_parser,
    "H2": h2_parser,
}
CREW_1, CREW_2 = [1, 2, 3, 4], [5, 6, 7, 8]
NO_SHOW, SCRATCH, DQ, DNF, FALSE_START = "R", "S", "Q", "D", "F"


def c1(code="FOO", name="Foo Club"):
    return f"C1{code:<5}{name:<30}{name[:16]:<16}"


def d1(meet_id):
    return (
        f"D1F{meet_id:5d}{f'Last{meet_id}':<20}{f'First{meet_id}':<20}"
        + " " * 40
        + "10272010 13"
    )


def f1(code="FOO", age="0", gender="F", event_gender="F", seed="0.00"):
    return (
        f"F1{code:<5}A{age:>4}{gender}{event_gender}G   200E  0109  0S 30.00  2 "
        f"{seed:>8}Y{seed:>8}Y   52.00    0.00   NN   4"
    )


def f2(time, code="", rnd="F", heat=2, dq="  "):
    return f"F2{rnd}{time:>8}Y{code:<1}{dq}     {heat:>3}  4  1   1"


def f3(ids, rnd="F"):
    return "F3" + "".join(
        f"F{i:5d}Last {rnd}{leg}" for leg, i in enumerate(ids, start=1)
    )


def e1(meet_id=1, seed="0.00"):
    return (
        f"E1F{meet_id:5d}Last1FG    50A  0109  0S 10.00  7 "
        f"{seed:>8}Y{seed:>8}Y   10.00    0.00   NN               N"
    )


def e2(time, code="", rnd="F", heat=1):
    return f"E2{rnd}{time:>8}Y{code:<1}       {heat:>3}  6  1   1"


def g1(*splits, rnd="F"):
    return "G1" + "".join(
        f"{rnd}{n:>2}{time:>8}" for n, time in enumerate(splits, start=1)
    )


def parse(*lines):
    """The entries of the only event in these lines."""
    file, opts = ParsedHytekFile(), {"default_country": "USA"}
    file.meet = Meet()
    for line in (c1(), *(d1(i) for i in range(1, 9)), *lines):
        file = PARSERS[line[:2]](line.ljust(130), file, opts)
    resolve_pending_relay_legs(file)
    (event,) = file.meet.events.values()
    if hasattr(event, "fold_repeated_listings"):
        event.fold_repeated_listings()
    return event.entries


def ids(entry, rnd=None):
    roster = entry.swimmers if rnd is None else entry.round_swimmers.get(rnd, {})
    return [roster[leg].meet_id for leg in sorted(roster)]


class TestAnotherRoundJoins(unittest.TestCase):
    """A prelim and a final are one entry. These hold without the rule too."""

    def _both(self, *lines):
        (entry,) = parse(*lines)
        self.assertEqual((110.0, 112.0), (entry.finals_time, entry.prelim_time))
        return entry

    def test_prelim_joins_with_the_same_swimmers(self):
        self._both(
            f1(seed="115.00"), f2("110.00"), f3(CREW_1),
            f1(seed="115.00"), f2("112.00", rnd="P"), f3(CREW_1, "P"),
        )

    def test_prelim_joins_with_other_swimmers(self):
        entry = self._both(
            f1(seed="115.00"), f2("110.00"), f3(CREW_1),
            f1(seed="115.00"), f2("112.00", rnd="P"), f3(CREW_2, "P"),
        )
        self.assertEqual((CREW_1, CREW_2), (ids(entry, "F"), ids(entry, "P")))

    def test_prelim_joins_without_a_roster_on_one_side(self):
        self._both(
            f1(seed="115.00"), f2("110.00"),
            f1(seed="115.00"), f2("112.00", rnd="P"), f3(CREW_1, "P"),
        )

    def test_another_seed_time_is_another_entry(self):
        for entry, result in ((f1, f2), (e1, e2)):
            with self.subTest(entry=entry.__name__):
                entries = parse(
                    entry(seed="115.00"), result("110.00"),
                    entry(seed="116.00"), result("112.00", rnd="P"),
                )
                self.assertEqual([115.0, 116.0], [e.seed_time for e in entries])

    def test_prelim_joins_without_a_seed_time(self):
        self._both(
            f1(), f2("110.00"), f3(CREW_1),
            f1(), f2("112.00", rnd="P"), f3(CREW_1, "P"),
        )

    def test_prelim_and_final_of_equal_time_stay_one_entry(self):
        (entry,) = parse(f1(), f2("110.00"), f1(), f2("110.00", rnd="P"))
        self.assertEqual((110.0, 110.0), (entry.finals_time, entry.prelim_time))

    def test_individual_prelim_joins(self):
        (entry,) = parse(e1(), e2("28.51"), e1(), e2("29.00", rnd="P"))
        self.assertEqual((28.51, 29.0), (entry.finals_time, entry.prelim_time))

    def test_no_show_in_the_final_keeps_the_prelim(self):
        (entry,) = parse(e1(), e2("0.00", NO_SHOW), e1(), e2("29.00", rnd="P"))
        self.assertEqual(WithTimeTimeCode.NO_SHOW, entry.finals_time_code)
        self.assertEqual(29.0, entry.prelim_time)


class TestEmptyRepeat(unittest.TestCase):
    """The entry was swum and is listed again without a swim."""

    def test_the_real_relay_stays(self):
        for code in (NO_SHOW, SCRATCH, FALSE_START):
            with self.subTest(code=code):
                (entry,) = parse(
                    f1(), f2("112.00", heat=2), f1(), f2("0.00", code, heat=5)
                )
                self.assertEqual((112.0, 2), (entry.finals_time, entry.finals_heat))
                self.assertEqual(
                    WithTimeTimeCode.NORMAL, entry.finals_time_code
                )

    def test_the_real_swim_stays(self):
        (entry,) = parse(e1(), e2("28.51", heat=1), e1(), e2("0.00", NO_SHOW, heat=9))
        self.assertEqual((28.51, 1), (entry.finals_time, entry.finals_heat))

    def test_nothing_of_the_repeat_reaches_the_real_result(self):
        (entry,) = parse(
            f1(), f2("112.00", DQ, dq="6A"), f3(CREW_1), g1("28.00", "56.00"),
            "H16AReal reason", "H22LReal detail",
            f1(), f2("0.00", NO_SHOW), f3(CREW_2), g1("99.00"),
            "H17AOther reason", "H27POther detail",
        )
        self.assertEqual((CREW_1, CREW_1), (ids(entry), ids(entry, "F")))
        self.assertEqual({1: 28.0, 2: 56.0}, entry.finals_splits)
        self.assertEqual("Real reason", entry.finals_dq_info.info_str)
        self.assertEqual("Real detail", entry.finals_dq_info.info_str_detail)

    def test_the_reason_of_a_repeat_does_not_reach_the_real_swim(self):
        (entry,) = parse(
            e1(), e2("28.51", DQ), "H16AReal reason",
            e1(), e2("0.00", NO_SHOW), "H17AOther reason",
        )
        self.assertEqual("Real reason", entry.finals_dq_info.info_str)

    def test_a_disqualified_relay_without_a_time_is_a_swim(self):
        for code in (DQ, DNF):
            with self.subTest(code=code):
                (entry,) = parse(
                    f1(), f2("0.00", code, heat=2), f1(), f2("0.00", NO_SHOW, heat=5)
                )
                self.assertEqual(2, entry.finals_heat)
                self.assertNotEqual(WithTimeTimeCode.NO_SHOW, entry.finals_time_code)

    def test_the_listing_after_it_is_read_again(self):
        first, second = parse(
            f1(), f2("112.00"), f3(CREW_1),
            f1(), f2("0.00", NO_SHOW), f3(CREW_2),
            f1(code="BAR"), f2("113.00"), f3(CREW_2), g1("29.00"),
        )
        self.assertEqual((CREW_1, CREW_2), (ids(first), ids(second)))
        self.assertEqual({1: 29.0}, second.finals_splits)


class TestRealResultAfterAnEmptyOne(unittest.TestCase):
    def test_the_real_relay_takes_the_place(self):
        (entry,) = parse(
            f1(), f2("0.00", NO_SHOW), f3(CREW_1), g1("99.00", "99.50"),
            f1(), f2("112.00"), f3(CREW_2), g1("28.00"),
        )
        self.assertEqual(112.0, entry.finals_time)
        self.assertEqual((CREW_2, CREW_2), (ids(entry), ids(entry, "F")))
        self.assertEqual({1: 28.0}, entry.finals_splits)

    def test_the_names_of_the_no_show_do_not_stay(self):
        (entry,) = parse(f1(), f2("0.00", NO_SHOW), f3(CREW_1), f1(), f2("112.00"))
        self.assertEqual(([], []), (ids(entry), ids(entry, "F")))

    def test_the_names_of_a_swim_off_no_show_do_not_stay(self):
        (entry,) = parse(
            f1(), f2("0.00", NO_SHOW, rnd="S"), f3(CREW_1, rnd="S"),
            f1(), f2("112.00", rnd="S"),
        )
        self.assertEqual(112.0, entry.swimoff_time)
        self.assertEqual(([], []), (ids(entry), ids(entry, "S")))

    def test_the_real_swim_takes_the_place(self):
        (entry,) = parse(e1(), e2("0.00", NO_SHOW), e1(), e2("28.51"))
        self.assertEqual(28.51, entry.finals_time)
        self.assertEqual(WithTimeTimeCode.NORMAL, entry.finals_time_code)

    def test_two_no_shows_are_one_entry(self):
        (entry,) = parse(f1(), f2("0.00", NO_SHOW), f1(), f2("0.00", NO_SHOW))
        self.assertEqual(WithTimeTimeCode.NO_SHOW, entry.finals_time_code)


class TestRelaysOfAnotherAgeGroupOrGender(unittest.TestCase):
    """One team can enter an "A" relay for each of them in one event."""

    girls, boys = f1(gender="F", event_gender="X"), f1(gender="M", event_gender="X")

    def test_a_final_and_a_prelim_stay_two_entries(self):
        for one, other in ((self.girls, self.boys), (f1(age="12"), f1(age="16"))):
            with self.subTest(one=one):
                first, second = parse(
                    one, f2("111.06"), f3(CREW_1),
                    other, f2("104.50", rnd="P"), f3(CREW_2, rnd="P"),
                )
                self.assertEqual((111.06, None), (first.finals_time, first.prelim_time))
                self.assertEqual(
                    (None, 104.5), (second.finals_time, second.prelim_time)
                )

    def test_a_no_show_stays_beside_the_other_relay(self):
        girls, boys = parse(
            self.girls, f2("0.00", NO_SHOW), f3(CREW_1),
            self.boys, f2("104.50"), f3(CREW_2),
        )
        self.assertEqual(WithTimeTimeCode.NO_SHOW, girls.finals_time_code)
        self.assertEqual((104.5, CREW_2), (boys.finals_time, ids(boys)))


class TestTwoSwimsOfOneRound(unittest.TestCase):
    def _times(self, *lines):
        entries = parse(*lines)
        return [entry.finals_time for entry in entries]

    def test_a_girls_and_a_boys_relay_of_one_mixed_event(self):
        girls, boys = parse(
            f1(gender="F", event_gender="X"), f2("111.06"), f3(CREW_1), g1("28.00"),
            f1(gender="M", event_gender="X"), f2("104.50"), f3(CREW_2), g1("26.00"),
        )
        self.assertEqual((111.06, 104.5), (girls.finals_time, boys.finals_time))
        self.assertEqual((CREW_1, CREW_2), (ids(girls), ids(boys)))
        self.assertEqual({1: 28.0}, girls.finals_splits)
        self.assertEqual({1: 26.0}, boys.finals_splits)
        self.assertEqual(
            (Gender.FEMALE, Gender.MALE), (girls.relay_gender, boys.relay_gender)
        )

    def test_relays_of_two_age_groups(self):
        self.assertEqual(
            [111.06, 104.5],
            self._times(f1(age="12"), f2("111.06"), f1(age="16"), f2("104.50")),
        )

    def test_nothing_on_the_entry_line_differs(self):
        self.assertEqual(
            [111.06, 104.5, 109.0],
            self._times(
                f1(), f2("111.06"), f1(), f2("104.50"), f1(), f2("109.00")
            ),
        )

    def test_the_second_relay_has_no_roster(self):
        first, second = parse(f1(), f2("111.06"), f3(CREW_1), f1(), f2("104.50"))
        self.assertEqual((CREW_1, []), (ids(first), ids(second)))

    def test_one_of_them_is_disqualified_without_a_time(self):
        first, second = parse(f1(), f2("111.06"), f1(), f2("0.00", DQ, dq="6A"))
        self.assertEqual(111.06, first.finals_time)
        self.assertIsNone(first.finals_dq_info)
        self.assertEqual(
            WithTimeTimeCode.DISQUALIFICATION, second.finals_time_code
        )

    def test_a_swimmer_swam_the_event_twice(self):
        self.assertEqual(
            [28.51, 31.03], self._times(e1(), e2("28.51"), e1(), e2("31.03"))
        )


    def test_another_result_line_under_one_entry_line_replaces(self):
        self.assertEqual(
            [28.51, 30.0],
            self._times(e1(), e2("28.51"), e1(), e2("31.03"), e2("30.00")),
        )


class TestTwoTeamsOneCode(unittest.TestCase):
    def test_each_team_keeps_its_relay(self):
        for first, second in (
            (f2("120.10"), f2("118.75")),
            (f2("0.00", NO_SHOW), f2("118.75")),
            (f2("120.10"), f2("0.00", NO_SHOW)),
        ):
            with self.subTest(first=first, second=second):
                entries = parse(
                    c1("UN", "North School"), f1(code="UN"), first,
                    c1("UN", "South School"), f1(code="UN"), second,
                )
                self.assertEqual(2, len(entries))
                self.assertEqual([2, 3], [entry.team_block for entry in entries])


class TestPrintedTwice(unittest.TestCase):
    def test_one_relay_with_the_same_swimmers(self):
        (entry,) = parse(
            f1(), f2("112.00", heat=2), f3(CREW_1),
            f1(), f2("112.00", heat=3), f3(CREW_1),
        )
        self.assertEqual((112.0, 3), (entry.finals_time, entry.finals_heat))

    def test_splits_and_names_of_the_first_copy_are_kept(self):
        (entry,) = parse(
            f1(), f2("112.00"), f3(CREW_1), g1("28.00", "56.00"), f1(), f2("112.00")
        )
        self.assertEqual({1: 28.0, 2: 56.0}, entry.finals_splits)
        self.assertEqual((CREW_1, CREW_1), (ids(entry), ids(entry, "F")))

    def test_splits_of_the_later_copy_win(self):
        (entry,) = parse(
            f1(), f2("112.00"), g1("28.00", "56.00"),
            f1(), f2("112.00"), g1("28.10", "56.10"),
        )
        self.assertEqual({1: 28.1, 2: 56.1}, entry.finals_splits)

    def test_a_swim_printed_twice(self):
        (entry,) = parse(
            e1(), e2("28.51"), g1("13.00"), e1(), e2("28.51"), g1("13.00")
        )
        self.assertEqual({1: 13.0}, entry.finals_splits)

    def test_swimmers_listed_later_in_the_file_are_compared_too(self):
        # 101 and 102 have no D1 line yet when the relays are read.
        entries = parse(
            f1(), f2("112.00"), f3([101, 2, 3, 4]),
            f1(), f2("112.00"), f3([102, 2, 3, 4]),
            d1(101), d1(102),
        )
        self.assertEqual([[101, 2, 3, 4], [102, 2, 3, 4]], [ids(e) for e in entries])

    def test_a_swim_printed_three_times(self):
        (entry,) = parse(
            f1(), f2("112.00"), g1("28.00"),
            f1(), f2("112.00"), g1("28.10"),
            f1(), f2("112.00"), g1("28.20"),
        )
        self.assertEqual({1: 28.2}, entry.finals_splits)

    def test_a_copy_without_names_does_not_join_two_crews(self):
        entries = parse(
            f1(), f2("112.00"), f3(CREW_1),
            f1(), f2("112.00"),
            f1(), f2("112.00"), f3(CREW_2),
        )
        self.assertEqual([CREW_1, CREW_2], [ids(entry) for entry in entries])

    def test_a_tie_stays_two(self):
        for lines in (
            (f1(), f2("112.00"), f3(CREW_1), f1(), f2("112.00"), f3(CREW_2)),
            (f1(gender="F"), f2("112.00"), f1(gender="M"), f2("112.00")),
            (f1(age="12"), f2("112.00"), f1(age="16"), f2("112.00")),
        ):
            with self.subTest(lines=lines):
                self.assertEqual(2, len(parse(*lines)))

    def test_a_tie_in_a_swim_off_stays_two(self):
        entries = parse(
            f1(), f2("112.00", rnd="S"), f3(CREW_1, rnd="S"),
            f1(), f2("112.00", rnd="S"), f3(CREW_2, rnd="S"),
        )
        self.assertEqual([CREW_1, CREW_2], [ids(entry, "S") for entry in entries])

    def test_two_disqualified_relays_without_a_time_stay_two(self):
        self.assertEqual(
            2, len(parse(f1(), f2("0.00", DQ, dq="6A"), f1(), f2("0.00", DQ, dq="6A")))
        )

    def test_a_copy_without_the_prelim_leaves_it_alone(self):
        (entry,) = parse(
            f1(), f2("110.00"), f3(CREW_1),
            f1(), f2("112.00", rnd="P"), f3(CREW_2, rnd="P"), g1("28.00", rnd="P"),
            f1(), f2("110.00"), f3(CREW_1),
        )
        self.assertEqual((110.0, 112.0), (entry.finals_time, entry.prelim_time))
        self.assertEqual(WithTimeTimeCode.NORMAL, entry.prelim_time_code)
        self.assertEqual((CREW_2, {1: 28.0}), (ids(entry, "P"), entry.prelim_splits))

    def test_each_copy_brings_its_prelim(self):
        (entry,) = parse(
            f1(), f2("110.00"), f1(), f2("112.00", rnd="P"),
            f1(), f2("110.00"), f1(), f2("112.00", rnd="P"),
        )
        self.assertEqual((110.0, 112.0), (entry.finals_time, entry.prelim_time))


class TestWholeFile(unittest.TestCase):
    def _results(self, *lines):
        """The time and the swimmers of every entry of the only event."""
        lines = [
            "A107Results From MM to TM    Hy-Tek, Ltd    MM5 8.0Fd     "
            "02032025  9:00 AMExample Swimming",
            "B1Test Championships                           EXAMPLE CENTER"
            + " " * 31
            + "020120250202202501312025   0",
            c1(), *lines,
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example.hy3"
            path.write_text("".join(f"{line:<130}\n" for line in lines))
            (event,) = parse_hy3(path).meet.events.values()
        return [(entry.finals_time, ids(entry)) for entry in event.entries]

    def test_parse_hy3_keeps_each_result(self):
        results = self._results(
            *(d1(i) for i in range(1, 9)),
            f1(), f2("112.00"), f3(CREW_1),
            f1(), f2("112.00"), f3(CREW_1),
            f1(), f2("0.00", NO_SHOW), f3(CREW_2),
            f1(), f2("109.00"), f3(CREW_2),
        )
        self.assertEqual([(112.0, CREW_1), (109.0, CREW_2)], results)

    def test_copies_are_compared_after_the_last_swimmer_line(self):
        # The D1 lines follow the relays, so the rosters are empty at first.
        results = self._results(
            f1(), f2("112.00"), f3(CREW_1),
            f1(), f2("112.00"), f3(CREW_2),
            f1(), f2("112.00"), f3(CREW_2),
            *(d1(i) for i in range(1, 9)),
        )
        self.assertEqual([(112.0, CREW_1), (112.0, CREW_2)], results)


if __name__ == "__main__":
    unittest.main()

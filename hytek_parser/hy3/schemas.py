from datetime import date, datetime
from typing import List, Optional, Union

from attrs import Factory, define, field

from hytek_parser.hy3.enums import (
    Course,
    DisqualificationCode,
    Gender,
    GenderAge,
    MeetType,
    ReplacedTimeTimeCode,
    Stroke,
    WithTimeTimeCode,
)


@define(init=False)
class Swimmer:
    """Represents a swimmer in a meet."""

    # Biological info? If you have a better name tell me.
    gender: Gender
    date_of_birth: date|None
    age: int

    # Names
    first_name: str
    last_name: str
    nick_name: str
    middle_initial: str

    # ID numbers
    meet_id: int  # ID in the meet database
    team_id: int|None  # ID in the team database
    usa_swimming_id: str
    team_code: str  # Team 5-letter code

    # D1 fields previously dropped by the parser
    citizenship: Optional[str] = None
    # col 125; athlete status (Hytek MM "Status" field). Raw 1-char code — only
    # "N" (Normal) or blank observed across ~9.25M records; other GUI statuses
    # (Impaired/Exhibition/Foreigner/Rookie) never seen in data, so left as a
    # raw code rather than an enum.
    status: Optional[str] = None
    # cols 100-101; "Fr"/"So"/"Jr"/"Sr" school class in HS-meet exports,
    # other data / blank in club exports.
    class_year: Optional[str] = None


@define
class Team:
    """Represents a swim team."""

    # Identification
    name: str
    short_name: str
    code: str

    # Location
    address_1: str
    address_2: str
    city: str
    state: str
    zip_code: str
    country: str
    region: Optional[str]

    # Contact info
    daytime_phone: str
    evening_phone: str
    fax: str
    email: str
    contact_name_1: Optional[str] = None
    contact_name_2: Optional[str] = None

    # Swimmers
    swimmers: dict[int, Swimmer] = Factory(dict)


@define
class DisqualificationInfo:
    """Information about an event disqualification."""

    code: DisqualificationCode
    info_str: Optional[str] = None
    info_str_detail: Optional[str] = None


# (attribute prefix, round letter) of the rounds an entry can hold.
ROUNDS = (("prelim", "P"), ("swimoff", "S"), ("finals", "F"))
_ROUND_FIELDS = (
    "time",
    "course",
    "time_code",
    "dq_info",
    "heat",
    "lane",
    "heat_place",
    "overall_place",
    "date",
    "pad_time",
    "button_1_time",
    "button_2_time",
    "button_3_time",
    "backup_4_time",
    "reaction_time",
    "reaction_times",
    "alt_time_code",
)


def _is_time(time: Optional[Union[float, ReplacedTimeTimeCode]]) -> bool:
    return isinstance(time, float) and time > 0.0


def _is_swim(
    time: Optional[Union[float, ReplacedTimeTimeCode]],
    time_code: Optional[WithTimeTimeCode],
) -> bool:
    return _is_time(time) or time_code in (
        WithTimeTimeCode.DISQUALIFICATION,
        WithTimeTimeCode.DID_NOT_FINISH,
    )


def _ids(roster: dict[int, "Swimmer"]) -> set[int]:
    return {swimmer.meet_id for swimmer in roster.values()}


@define(init=False)
class EventEntry:
    """Represents an entry in a meet event."""

    # Entry id info
    event_number: str
    swimmers: dict[int, Swimmer]
    relay: bool

    # Seed time info
    seed_time: Union[float, ReplacedTimeTimeCode]
    seed_course: Course
    converted_seed_time: Union[float, ReplacedTimeTimeCode]
    converted_seed_time_course: Course

    # Prelim time info
    prelim_time: Optional[Union[float, ReplacedTimeTimeCode]] = None
    prelim_splits: dict[int, float] = Factory(dict)
    prelim_course: Optional[Course] = None
    prelim_time_code: Optional[WithTimeTimeCode] = None
    prelim_dq_info: Optional[DisqualificationInfo] = None
    prelim_heat: Optional[int] = None
    prelim_lane: Optional[int] = None
    prelim_heat_place: Optional[int] = None
    prelim_overall_place: Optional[int] = None
    prelim_date: Optional[date] = None
    # E2 fields previously dropped (pad + 3 buttons + backup_4 + alt code)
    prelim_pad_time: Optional[float] = None
    prelim_button_1_time: Optional[float] = None
    prelim_button_2_time: Optional[float] = None
    prelim_button_3_time: Optional[float] = None
    prelim_backup_4_time: Optional[float] = None
    prelim_reaction_time: Optional[float] = None
    prelim_reaction_times: Optional[List[Optional[float]]] = None
    # col 96; semantics unverified — observed 'A'/'K'/blank
    prelim_alt_time_code: Optional[str] = None

    # Swimoff Time info
    swimoff_time: Optional[Union[float, ReplacedTimeTimeCode]] = None
    swimoff_splits: dict[int, float] = Factory(dict)
    swimoff_course: Optional[Course] = None
    swimoff_time_code: Optional[WithTimeTimeCode] = None
    swimoff_dq_info: Optional[DisqualificationInfo] = None
    swimoff_heat: Optional[int] = None
    swimoff_lane: Optional[int] = None
    swimoff_heat_place: Optional[int] = None
    swimoff_overall_place: Optional[int] = None
    swimoff_date: Optional[date] = None
    # E2 fields previously dropped (pad + 3 buttons + backup_4 + alt code)
    swimoff_pad_time: Optional[float] = None
    swimoff_button_1_time: Optional[float] = None
    swimoff_button_2_time: Optional[float] = None
    swimoff_button_3_time: Optional[float] = None
    swimoff_backup_4_time: Optional[float] = None
    swimoff_reaction_time: Optional[float] = None
    swimoff_reaction_times: Optional[List[Optional[float]]] = None
    # col 96; semantics unverified — observed 'A'/'K'/blank
    swimoff_alt_time_code: Optional[str] = None

    # Finals time info
    finals_time: Optional[Union[float, ReplacedTimeTimeCode]] = None
    finals_splits: dict[int, float] = Factory(dict)
    finals_course: Optional[Course] = None
    finals_time_code: Optional[WithTimeTimeCode] = None
    finals_dq_info: Optional[DisqualificationInfo] = None
    finals_heat: Optional[int] = None
    finals_lane: Optional[int] = None
    finals_heat_place: Optional[int] = None
    finals_overall_place: Optional[int] = None
    finals_date: Optional[date] = None
    # E2 fields previously dropped (pad + 3 buttons + backup_4 + alt code)
    finals_pad_time: Optional[float] = None
    finals_button_1_time: Optional[float] = None
    finals_button_2_time: Optional[float] = None
    finals_button_3_time: Optional[float] = None
    finals_backup_4_time: Optional[float] = None
    finals_reaction_time: Optional[float] = None
    finals_reaction_times: Optional[List[Optional[float]]] = None
    # col 96; semantics unverified — observed 'A'/'K'/blank
    finals_alt_time_code: Optional[str] = None

    # Relay attribution (moved from Event — set by f1_parser)
    relay_team_id: Optional[str] = None
    relay_swim_team_code: Optional[str] = None

    # Meet Division. The host-configured division label for the
    # entry: 'JV'/'VR' (varsity-style), classification codes ('A'/'AA'/'AAA'/'BB'),
    # HS enrollment classes ('5A'/'4A'/'3A'), age-group/level codes ('AG'/'SR'),
    # or numeric ('0'/'1'/'2'/'3'). Stored at cols 77-79 in most MM versions,
    # cols 92-93 in MM4/MM5-7.0Fa (read with col-77 precedence).
    meet_division: Optional[str] = None
    exhibition: bool = False

    # The entry's OWN event fields, as written on its E1/F1 line. An Event is
    # keyed by event number alone, so when one number carries more than one
    # distance -- a combined-distance event where swimmers choose 400 or 500,
    # 1000 or 1650, or a time-trial/swim-off event that shares its number with
    # a regular event -- the Event's distance is only the first one seen.
    # These fields say what THIS entry swam. None on entries built before the
    # parser set them.
    distance: Optional[float] = None  # cols 16-21
    stroke: Optional[Stroke] = None  # col 22
    # Col 51, the course of the converted seed time -- the same column
    # Event.course is read from. Blank (None) when the entry has no seed time.
    course: Optional[Course] = None
    # Col 96 of E1/F1: the kind of event this entry was swum in. Not the
    # E2/F2 result type (P/S/F, prelim/swim-off/final). Observed across
    # ~34,000 Meet Manager exports (55M E1 lines):
    #   blank  a regular event (all but ~0.6% of entries)
    #   "T"    time trial (257k E1 lines, 3,923 files)
    #   "S"    swim-off (42.5k, 4,871 files: in 91% of these events with two
    #          or more seeded entries, every entry has the same, tied seed)
    #   "O"    open water (11k, 82 files; every entry of an open-water meet)
    #   "D"    unconfirmed (3.2k, 43 files; every entry of para meets, plus a
    #          few events in other meets)
    # Meet directors sometimes record an official intermediate split as a
    # time-trial or swim-off entry under the full-distance event's number, so
    # a "T"/"S" entry shorter than its Event's distance may be such a split.
    # Not always: the same shape also carries an unrelated stroke.
    event_type: Optional[str] = None
    # A relay that swims two rounds is written as two consecutive F1 blocks that
    # merge into this one entry, each block with its own F3 roster. `swimmers`
    # holds only the last F3 line's swimmers; this keeps each round's roster,
    # keyed by the round letter written on the F3 line ("P", "F", "S"), each
    # value keyed by leg number like `swimmers`. Empty for individual entries.
    round_swimmers: dict[str, dict[int, Swimmer]] = Factory(dict)
    # A relay's OWN age group and gender (F1 cols 9-12 and 13), as written. They
    # can differ from the event's: a mixed event can hold a girls' and a boys'
    # relay of one team, both lettered "A". None for individual entries.
    relay_age: Optional[str] = None
    relay_gender: Optional[Gender] = None
    # Relays only (0 for individual entries): the C1 team line the entry stands
    # under (1, 2, ...). Two teams can share one code (a placeholder such as
    # "UN"), so the code does not name the team.
    team_block: int = 0

    def __init__(
        self,
        swimmers: dict[int, Swimmer],
        relay: bool,
        event_number: str,
        seed_time: Union[float, ReplacedTimeTimeCode],
        seed_course: Course,
        converted_seed_time: Union[float, ReplacedTimeTimeCode],
        converted_seed_time_course: Course,
        relay_team_id: Optional[str] = None,
        relay_swim_team_code: Optional[str] = None,
        meet_division: Optional[str] = None,
        exhibition: bool = False,
        distance: Optional[float] = None,
        stroke: Optional[Stroke] = None,
        course: Optional[Course] = None,
        event_type: Optional[str] = None,
        relay_age: Optional[str] = None,
        relay_gender: Optional[Gender] = None,
        team_block: int = 0,
    ) -> None:
        self.relay_age = relay_age
        self.relay_gender = relay_gender
        self.team_block = team_block
        self.swimmers = swimmers
        self.round_swimmers = {}
        self.relay = relay
        self.event_number = event_number
        self.seed_time = seed_time
        self.seed_course = seed_course
        self.converted_seed_time = converted_seed_time
        self.converted_seed_time_course = converted_seed_time_course
        self.relay_team_id = relay_team_id
        self.relay_swim_team_code = relay_swim_team_code
        self.meet_division = meet_division
        self.exhibition = exhibition
        self.distance = distance
        self.stroke = stroke
        self.course = course
        self.event_type = event_type

        for course in ("prelim", "swimoff", "finals"):
            setattr(self, f"{course}_time", None)
            setattr(self, f"{course}_splits", dict())
            setattr(self, f"{course}_course", None)
            setattr(self, f"{course}_time_code", None)
            setattr(self, f"{course}_dq_info", None)
            setattr(self, f"{course}_heat", None)
            setattr(self, f"{course}_lane", None)
            setattr(self, f"{course}_heat_place", None)
            setattr(self, f"{course}_overall_place", None)
            setattr(self, f"{course}_date", None)
            setattr(self, f"{course}_pad_time", None)
            setattr(self, f"{course}_button_1_time", None)
            setattr(self, f"{course}_button_2_time", None)
            setattr(self, f"{course}_button_3_time", None)
            setattr(self, f"{course}_backup_4_time", None)
            setattr(self, f"{course}_reaction_time", None)
            setattr(self, f"{course}_reaction_times", None)
            setattr(self, f"{course}_alt_time_code", None)

        self.prelim_dq_info = None
        self.swimoff_dq_info = None
        self.finals_dq_info = None

    def same_swimmer_entry_as(self, other: "EventEntry") -> bool:
        """Check if two entries are the same entry (so prelim+finals merge).

        For relays the identity is (event_number, relay_team_id,
        relay_swim_team_code, relay_age, relay_gender, seed_time, seed_course)
        under one C1 line — not swimmers, which are populated later by F3.
        For individuals the identity is the existing (swimmers, event_number,
        seed_time, seed_course, converted_seed_time, converted_seed_time_course)
        plus the entry's own distance.
        """
        if self.relay or other.relay:
            return (
                self.relay == other.relay
                and self.team_block == other.team_block
                and self.relay_team_id == other.relay_team_id
                and self.relay_swim_team_code == other.relay_swim_team_code
                and self.relay_age == other.relay_age
                and self.relay_gender == other.relay_gender
                and self.event_number == other.event_number
                and self.seed_time == other.seed_time
                and self.seed_course == other.seed_course
            )
        return (
            self.swimmers == other.swimmers
            # An entry at a different distance is a different swim, even for
            # the same swimmer under the same event number (e.g. a split
            # recorded as a time-trial entry under the full event's number).
            and self.distance == other.distance
            and self.event_number == other.event_number
            and self.seed_time == other.seed_time
            and self.seed_course == other.seed_course
            and self.converted_seed_time == other.converted_seed_time
            and self.converted_seed_time_course == other.converted_seed_time_course
        )

    def swam(self, prefix: str) -> bool:
        """Whether this entry holds a swim of a round: a time, or a
        disqualification or did-not-finish even without one. A no-show, a scratch
        and a declared false start without a time are not swims."""
        return _is_swim(
            getattr(self, f"{prefix}_time"), getattr(self, f"{prefix}_time_code")
        )

    def same_swims_as(self, other: "EventEntry") -> bool:
        """Whether two listings state the same swims: the same time in every
        round both hold, and no two different rosters."""
        for prefix, letter in ROUNDS:
            if self.swam(prefix) and other.swam(prefix):
                time = getattr(self, f"{prefix}_time")
                if not _is_time(time) or time != getattr(other, f"{prefix}_time"):
                    return False
                mine = self.round_swimmers.get(letter)
                theirs = other.round_swimmers.get(letter)
                if mine and theirs and _ids(mine) != _ids(theirs):
                    return False
        return True

    def restate(self, other: "EventEntry") -> None:
        """Take over a second listing of the same swims. The later listing wins;
        splits and rosters that only the earlier one states are kept."""
        for prefix, letter in ROUNDS:
            if getattr(other, f"{prefix}_time_code") is None:
                continue
            for name in _ROUND_FIELDS:
                setattr(self, f"{prefix}_{name}", getattr(other, f"{prefix}_{name}"))
            if splits := getattr(other, f"{prefix}_splits"):
                setattr(self, f"{prefix}_splits", splits)
            if other.round_swimmers.get(letter):
                self.round_swimmers[letter] = other.round_swimmers[letter]
        self.swimmers = other.swimmers or self.swimmers


@define
class Event:
    """Represents a meet event."""

    # ID info
    number: str
    distance: float
    stroke: Stroke
    course: Course
    date_: Optional[date]
    fee: float

    # Relay info - only set if relay = True
    relay: bool

    # Swimmer info
    gender: Gender
    gender_age: GenderAge
    age_min: int
    age_max: int
    open_: bool

    # Entires
    entries: list[EventEntry] = Factory(list)

    # What the latest E1/F1 line stated, when it repeated the last entry instead
    # of adding one; entry_for_result decides which entry its result belongs to.
    _repeat: Optional[EventEntry] = field(default=None, eq=False, repr=False)
    # The latest listing is not kept: its F3, G1, H1 and H2 lines are passed over.
    skip_listing: bool = field(default=False, eq=False, repr=False)
    # Neighbours that both hold a swim of one round; see fold_repeated_listings.
    _same_round: list[tuple[EventEntry, EventEntry]] = field(
        factory=list, eq=False, repr=False
    )

    def get_or_create_entry(
        self,
        swimmers: dict[int, Swimmer],
        relay: bool,
        event_number: str,
        seed_time: Union[float, ReplacedTimeTimeCode],
        seed_course: Course,
        converted_seed_time: Union[float, ReplacedTimeTimeCode],
        converted_seed_time_course: Course,
        relay_team_id: Optional[str] = None,
        relay_swim_team_code: Optional[str] = None,
        meet_division: Optional[str] = None,
        exhibition: bool = False,
        distance: Optional[float] = None,
        stroke: Optional[Stroke] = None,
        course: Optional[Course] = None,
        event_type: Optional[str] = None,
        relay_age: Optional[str] = None,
        relay_gender: Optional[Gender] = None,
        team_block: int = 0,
    ) -> EventEntry:
        """Get an event entry or create one if needed."""
        entry = EventEntry(
            swimmers=swimmers,
            relay=relay,
            event_number=event_number,
            seed_time=seed_time,
            seed_course=seed_course,
            converted_seed_time=converted_seed_time,
            converted_seed_time_course=converted_seed_time_course,
            relay_team_id=relay_team_id,
            relay_swim_team_code=relay_swim_team_code,
            meet_division=meet_division,
            exhibition=exhibition,
            distance=distance,
            stroke=stroke,
            course=course,
            event_type=event_type,
            relay_age=relay_age,
            relay_gender=relay_gender,
            team_block=team_block,
        )
        self.skip_listing = False
        if self.entries and self.entries[-1].same_swimmer_entry_as(entry):
            # P/F entries always listed together: a swimmer (individuals) or a
            # same-team relay (same team_id + letter) re-listed for finals.
            self._repeat = entry
            return self.entries[-1]
        else:
            # Create a new entry
            self._repeat = None
            self.entries.append(entry)
            return entry

    def entry_for_result(
        self,
        prefix: str,
        time: Union[float, ReplacedTimeTimeCode],
        time_code: WithTimeTimeCode,
    ) -> Optional[EventEntry]:
        """The entry a result line belongs to, or None when it is not kept.

        An entry holds one result per round. A listing that repeats the last entry
        normally brings another round (prelims after finals) and joins it. When the
        entry already holds a result of this round:

        * neither was swum, or only the new one was: the new one takes its place;
        * only the earlier one was swum: the new one is an empty repeat (a no-show
          in another heat) and is not kept;
        * both were swum: two swims, so the new one is an entry of its own. If the
          times are equal the file may have printed one swim twice, which
          fold_repeated_listings decides once every line is read.

        Only neighbours are compared, so some shapes still go wrong. When another
        listing stands between, a no-show repeat of a relay that swam stays beside
        it, and a swim printed again is stored twice. The listings final A, final B,
        prelim A, prelim B give A's prelim to B. Two relays of equal time become one
        when the second has no F3 line. A second F2 line under a listing that was
        passed over replaces the earlier swim, and its F3 line is passed over too.
        """
        entry = self.entries[-1]
        repeat, self._repeat = self._repeat, None
        if repeat is None or getattr(entry, f"{prefix}_time_code") is None:
            return entry
        swam = _is_swim(time, time_code)
        if not entry.swam(prefix):
            if swam:
                letter = dict(ROUNDS)[prefix]
                stale = entry.round_swimmers.pop(letter, None)
                if stale is not None and entry.swimmers == stale:
                    entry.swimmers = repeat.swimmers
            setattr(entry, f"{prefix}_splits", {})
            return entry
        if not swam:
            self.skip_listing = True
            return None
        self._same_round.append((entry, repeat))
        self.entries.append(repeat)
        return repeat

    def fold_repeated_listings(self) -> int:
        """Join entries that turned out to be one swim printed twice."""
        folded = 0
        # From the last pair back, so that a third copy reaches the first one.
        for first, second in reversed(self._same_round):
            if first.same_swims_as(second):
                first.restate(second)
                self.entries[:] = [e for e in self.entries if e is not second]
                folded += 1
        self._same_round.clear()
        return folded

    @property
    def last_entry(self) -> EventEntry:
        """Get the last entry added to the event."""
        return self.entries[-1]

    @last_entry.setter
    def last_entry(self, entry: EventEntry) -> None:
        """Update the last entry."""
        self.entries[-1] = entry


@define(init=False)
class Meet:
    """Represents a swim meet.

    Altitude is measured in meters.
    """

    # Primary info
    name: str
    facility: str
    start_date: date
    end_date: date
    altitude: int|None
    country: str

    # Secondary info
    masters: bool
    type_: MeetType
    course: Course

    # Entries
    teams: dict[str, Team]
    swimmers: dict[int, Swimmer]
    events: dict[str, Event]

    # Extended info (optional; populated by later parser stages). Kept at the
    # end of the field block (not next to `facility`/`country`) because attrs
    # forbids a defaulted field preceding the non-default fields above.
    sanction_number: Optional[str] = None
    notes: Optional[str] = None

    # How many C1 team lines were read.
    team_block: int = 0

    # Bookeeping
    _last_team: tuple[str, Team] = field(default=None)
    _last_event: tuple[str, Event] = field(default=None)

    def __init__(self) -> None:
        self.teams = dict()
        self.swimmers = dict()
        self.events = dict()
        self.team_block = 0

        super(Meet, self).__init__()

    def add_swimmer(self, swimmer: Swimmer) -> None:
        """Add a swimmer to the meet."""
        if not self.swimmers.get(swimmer.meet_id):
            # Only add a swimmer if they don't exist
            self.swimmers[swimmer.meet_id] = swimmer
            self.teams[swimmer.team_code].swimmers[swimmer.meet_id] = swimmer

    def get_or_create_team(
        self,
        name: str,
        short_name: str,
        code: str,
        region: Optional[str] = None,
        contact_name_1: Optional[str] = None,
        contact_name_2: Optional[str] = None,
    ) -> Team:
        """Get a team or create if needed."""
        if team := self.teams.get(code):
            return team
        else:
            team = Team(
                name=name,
                short_name=short_name,
                code=code,
                address_1="N/A",
                address_2="N/A",
                city="N/A",
                country="N/A",
                region=region,
                state="N/A",
                zip_code="N/A",
                daytime_phone="N/A",
                evening_phone="N/A",
                fax="N/A",
                email="N/A",
                contact_name_1=contact_name_1,
                contact_name_2=contact_name_2,
            )

            # Add team, this also updates the teams dict
            self.last_team = (code, team)
            return team

    @property
    def last_team(self) -> tuple[str, Team]:
        """Get the last team added as (team_code, Team)."""
        return self._last_team

    @last_team.setter
    def last_team(self, team_info: tuple[str, Team]) -> None:
        """Set the last team added."""
        self._last_team = team_info

        team_code, team = team_info
        self.teams[team_code] = team

    def get_or_create_event(
        self,
        number: str,
        distance: float,
        stroke: Stroke,
        course: Course,
        gender: Gender,
        gender_age: GenderAge,
        age_min: int,
        age_max: int,
        fee: float,
        relay: bool = False,
    ) -> Event:
        """Get an event or create if needed."""
        if event := self.events.get(number):
            self._last_event = (number, event)
            return event
        else:
            open_event = age_min == 0 and age_max == 109

            event = Event(
                number=number,
                distance=distance,
                stroke=stroke,
                course=course,
                gender=gender,
                gender_age=gender_age,
                age_min=age_min,
                age_max=age_max,
                fee=fee,
                relay=relay,
                date_=None,
                open_=open_event,
            )

            # Add event, this also updates the events dict
            self.last_event = (number, event)
            return event

    @property
    def last_event(self) -> tuple[str, Event]:
        """Get the last defined event as (event_number, Event)."""
        return self._last_event

    @last_event.setter
    def last_event(self, event_info: tuple[str, Event]) -> None:
        """Set the last event."""
        self._last_event = event_info

        number, event = event_info
        self.events[number] = event


@define
class Software:
    """Represents a Hytek software version."""

    name: str
    version: str


@define(init=False)
class ParsedHytekFile:
    """Represents a parsed Hytek file."""

    # File info
    file_description: str
    software: Software
    date_created: datetime
    licensee: str

    # Meet info
    meet: Meet

    # F3 relay legs whose swimmer had no D1 line yet when the F3 line was read:
    # (meet_id, leg, relay_swimmers, round_dict). Filled in after the whole
    # file is read; see resolve_pending_relay_legs.
    pending_relay_legs: list[tuple[int, int, dict[int, Swimmer], dict[int, Swimmer]]]

    def __init__(self) -> None:
        self.pending_relay_legs = []

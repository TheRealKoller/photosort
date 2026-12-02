"""Der reine Exportplan (`export_plan.py`): Zielname aus Tag, Nummer und Event-Teil.

KEINE DB, keine Uhr, kein Zufall - dieselbe Eingabe liefert dieselbe geordnete Liste. Die
Sicherheitsauflagen S1 (Pfadform), S3 (Laengen) und S4 (Eindeutigkeit) werden hier gezeigt, weil
der Plan die einzige Stelle ist, an der fremder Ortsname zu einem Dateinamen wird.
"""

from __future__ import annotations

import ast
import re
from datetime import datetime
from itertools import permutations
from pathlib import Path

import pytest

import photosort
from photosort.events import EventSpan
from photosort.export_plan import (
    EVENT_NAME_PART_MAX_LENGTH,
    RAW_EXTENSIONS,
    UNSUPPORTED_EXTENSION_ERROR,
    EventFacts,
    ExportEntry,
    companions_of,
    event_name_part,
    number_width,
    plan_companions,
    plan_export,
    slug,
)
from photosort.opencloud.client import IMAGE_EXTENSIONS

T0 = datetime(2026, 11, 1, 10, 0)
DAY = "2026-11-01"
DESTINATION_PATTERN = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}/"
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{3,}(?:_[A-Za-z0-9-]+)?\.[a-z0-9]{1,5}$"
)


def entry(
    photo_id: int,
    relative_path: str,
    taken_at: datetime = T0,
    ranked_event_id: int | None = None,
) -> ExportEntry:
    return ExportEntry(
        photo_id=photo_id,
        relative_path=relative_path,
        taken_at=taken_at,
        ranked_event_id=ranked_event_id,
    )


def span(event_id: int, start: datetime, end: datetime) -> EventSpan:
    return EventSpan(event_id=event_id, started_at=start, ended_at=end)


def facts(
    event_id: int,
    *,
    started_at: datetime | None = None,
    ended_at: datetime | None = None,
    place_kind: str | None = None,
    landmark_name: str | None = None,
    place_name: str | None = None,
) -> EventFacts:
    return EventFacts(
        event_id=event_id,
        started_at=started_at or T0,
        ended_at=ended_at or T0,
        place_kind=place_kind,
        landmark_name=landmark_name,
        place_name=place_name,
    )


class TestSlug:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Dubrovnik, Altstadt", "Dubrovnik-Altstadt"),
            ("Mönchsberg / Salzburg", "Moenchsberg-Salzburg"),
            ("MÖNCHSBERG", "MOENCHSBERG"),
            ("Fußweg", "Fussweg"),
            ("é", "e"),
            ("č", "c"),
            ("Đakovo Łódź Ørsted Ħaġar Ægir Œuvre", "Dakovo-Lodz-Orsted-Hagar-AEgir-OEuvre"),
            ("C++ / C#", "C-C"),
            ("--", ""),
            ("...", ""),
            ("", ""),
        ],
    )
    def test_the_documented_transformations(self, raw: str, expected: str) -> None:
        assert slug(raw) == expected

    def test_a_decomposed_umlaut_hits_the_umlaut_rule(self) -> None:
        """NFC zuerst: `a` + Trema ist derselbe Name wie `ä` - ohne die Normalisierung faende die
        Umlautregel ihn nicht und das Trema fiele als Sonderzeichen weg."""
        assert slug("a\u0308") == "ae"

    @pytest.mark.parametrize(
        "hostile",
        ["../../etc", "a/b", "%2e%2e", "a\r\nb", "a\x00b", "a\u202eb", "a\u200bb"],
    )
    def test_hostile_input_never_leaves_the_character_set(self, hostile: str) -> None:
        result = slug(hostile)

        assert re.fullmatch(r"[A-Za-z0-9-]*", result)
        assert not result.startswith("-")
        assert not result.endswith("-")
        assert "--" not in result

    def test_a_cyrillic_letter_does_not_become_a_lookalike(self) -> None:
        assert slug("а") == ""

    def test_a_fullwidth_letter_decomposes_by_compatibility(self) -> None:
        assert slug("Ａ") == "A"

    def test_emoji_and_foreign_scripts_leave_nothing(self) -> None:
        assert slug("😀") == ""
        assert slug("東京") == ""


class TestEventNamePart:
    def test_both_parts_are_joined_by_a_dash(self) -> None:
        event = facts(1, place_kind="landmark", landmark_name="Eiffelturm", place_name="Paris")

        assert event_name_part(event) == "Eiffelturm-Paris"

    def test_only_the_landmark(self) -> None:
        assert (
            event_name_part(facts(1, place_kind="landmark", landmark_name="Eiffelturm"))
            == "Eiffelturm"
        )

    def test_only_the_place(self) -> None:
        assert event_name_part(facts(1, place_kind="landmark", place_name="Paris")) == "Paris"

    def test_no_part(self) -> None:
        assert event_name_part(facts(1)) == ""

    def test_a_coordinate_event_uses_only_the_place_name(self) -> None:
        """`landmark_name` zaehlt nur bei `place_kind='landmark'` - dieselbe Wahl wie
        `timeOfDay.ts::eventPlaceName`."""
        event = facts(1, place_kind="coordinate", landmark_name="Eiffelturm", place_name="Paris")

        assert event_name_part(event) == "Paris"

    def test_missing_facts_mean_no_part(self) -> None:
        assert event_name_part(None) == ""

    def test_an_unnameable_event_has_no_part(self) -> None:
        assert event_name_part(facts(1, place_name="😀")) == ""

    def test_the_part_is_cut_at_two_hundred_characters(self) -> None:
        assert len(event_name_part(facts(1, place_name="a" * 201))) == EVENT_NAME_PART_MAX_LENGTH

    def test_a_dash_at_the_cut_is_dropped(self) -> None:
        cut_name = "a" * (EVENT_NAME_PART_MAX_LENGTH - 1) + " b"

        assert event_name_part(facts(1, place_name=cut_name)) == "a" * (
            EVENT_NAME_PART_MAX_LENGTH - 1
        )


class TestNumberWidth:
    @pytest.mark.parametrize(
        ("count", "expected"),
        [(0, 3), (1, 3), (999, 3), (1000, 4), (9999, 4), (10000, 5), (10**6, 7)],
    )
    def test_the_width_follows_the_count_but_never_goes_below_three(
        self, count: int, expected: int
    ) -> None:
        assert number_width(count) == expected


class TestPlanExport:
    def test_an_empty_selection_plans_nothing(self) -> None:
        assert plan_export([], [], []) == []

    def test_every_destination_has_the_documented_shape(self) -> None:
        plan = plan_export([entry(1, "a.JPG")], [], [])

        assert [planned.destination_path for planned in plan] == [f"{DAY}/{DAY}_001.jpg"]
        assert DESTINATION_PATTERN.fullmatch(plan[0].destination_path)

    def test_the_number_counts_through_event_changes(self) -> None:
        early = T0
        later = T0.replace(hour=12)
        plan = plan_export(
            [
                entry(1, "a.jpg", early, ranked_event_id=1),
                entry(2, "b.jpg", early.replace(minute=1), ranked_event_id=1),
                entry(3, "c.jpg", later),
                entry(4, "d.jpg", later.replace(minute=1), ranked_event_id=2),
            ],
            [],
            [
                facts(1, started_at=early, place_kind="landmark", landmark_name="Split"),
                facts(2, started_at=later, place_name="Dubrovnik-Altstadt"),
            ],
        )

        assert [planned.destination_path for planned in plan] == [
            f"{DAY}/{DAY}_001_Split.jpg",
            f"{DAY}/{DAY}_002_Split.jpg",
            f"{DAY}/{DAY}_003.jpg",
            f"{DAY}/{DAY}_004_Dubrovnik-Altstadt.jpg",
        ]

    def test_a_midnight_event_keeps_the_day_it_started(self) -> None:
        start = datetime(2026, 10, 31, 23, 30)
        end = datetime(2026, 11, 1, 0, 40)
        plan = plan_export(
            [entry(1, "a.jpg", datetime(2026, 11, 1, 0, 20), ranked_event_id=7)],
            [span(7, start, end)],
            [facts(7, started_at=start, ended_at=end, place_name="Silvester")],
        )

        assert plan[0].destination_path == "2026-10-31/2026-10-31_001_Silvester.jpg"

    def test_without_an_event_the_day_is_the_taken_at_date_and_no_part_is_written(self) -> None:
        far_away = span(1, datetime(2020, 11, 1, 10), datetime(2020, 11, 1, 11))
        plan = plan_export(
            [entry(1, "a.jpg")],
            [far_away],
            [facts(1, place_kind="landmark", landmark_name="Eiffelturm")],
        )

        assert plan[0].destination_path == f"{DAY}/{DAY}_001.jpg"

    def test_the_ranked_event_beats_containment(self) -> None:
        """T4: Nennt die Rangzeile Event A, waehrend die Zeit in Event B liegt, gilt A."""
        a_start = T0
        b_start = T0.replace(hour=11)
        plan = plan_export(
            [entry(1, "a.jpg", T0.replace(hour=11, minute=10), ranked_event_id=1)],
            [
                span(1, a_start, a_start.replace(minute=30)),
                span(2, b_start, b_start.replace(hour=12)),
            ],
            [
                facts(1, started_at=a_start, place_kind="landmark", landmark_name="A"),
                facts(2, started_at=b_start, place_kind="landmark", landmark_name="B"),
            ],
        )

        assert plan[0].destination_path == f"{DAY}/{DAY}_001_A.jpg"

    def test_a_ranked_event_without_facts_falls_back_to_the_taken_at_day(self) -> None:
        plan = plan_export([entry(1, "a.jpg", ranked_event_id=99)], [], [])

        assert plan[0].destination_path == f"{DAY}/{DAY}_001.jpg"

    def test_a_time_inside_a_span_but_without_a_rank_row_uses_that_event(self) -> None:
        plan = plan_export(
            [entry(1, "a.jpg", T0.replace(minute=30))],
            [span(1, T0, T0.replace(hour=11))],
            [facts(1, started_at=T0, place_kind="landmark", landmark_name="Eiffelturm")],
        )

        assert plan[0].destination_path == f"{DAY}/{DAY}_001_Eiffelturm.jpg"

    def test_the_order_within_a_day_is_taken_at_then_relative_path(self) -> None:
        plan = plan_export(
            [
                entry(3, "z.jpg"),
                entry(2, "b.jpg"),
                entry(1, "a.jpg"),
                entry(4, "early.jpg", T0.replace(hour=9)),
            ],
            [],
            [],
        )

        assert [planned.relative_path for planned in plan] == [
            "early.jpg",
            "a.jpg",
            "b.jpg",
            "z.jpg",
        ]

    def test_the_plan_does_not_depend_on_the_input_order(self) -> None:
        photos = [entry(99, "z.jpg"), entry(1, "a.jpg"), entry(42, "m.jpg")]
        expected = [planned.destination_path for planned in plan_export(photos, [], [])]

        for shuffled in permutations(photos):
            plan = plan_export(list(shuffled), [], [])
            assert [planned.destination_path for planned in plan] == expected

    def test_the_photo_id_never_decides_the_order(self) -> None:
        """Permutation mit INVERTIERTEN Ids: entschiede `photo_id`, kippte die Reihenfolge."""
        ascending = [entry(1, "a.jpg"), entry(2, "b.jpg")]
        inverted = [entry(2, "a.jpg"), entry(1, "b.jpg")]

        assert [planned.relative_path for planned in plan_export(ascending, [], [])] == [
            "a.jpg",
            "b.jpg",
        ]
        assert [planned.relative_path for planned in plan_export(inverted, [], [])] == [
            "a.jpg",
            "b.jpg",
        ]

    def test_days_are_emitted_in_ascending_order(self) -> None:
        plan = plan_export(
            [
                entry(1, "later.jpg", datetime(2026, 11, 2, 8)),
                entry(2, "earlier.jpg", datetime(2026, 10, 31, 8)),
                entry(3, "middle.jpg", datetime(2026, 11, 1, 8)),
            ],
            [],
            [],
        )

        assert [planned.destination_path.split("/")[0] for planned in plan] == [
            "2026-10-31",
            "2026-11-01",
            "2026-11-02",
        ]

    def test_identical_file_names_from_different_folders_stay_distinct(self) -> None:
        plan = plan_export(
            [entry(1, "Tag1/img.jpg", T0), entry(2, "Tag2/img.jpg", T0.replace(minute=1))],
            [],
            [],
        )

        assert len({planned.destination_path for planned in plan}) == 2

    def test_two_different_event_names_with_the_same_slug_stay_distinct(self) -> None:
        plan = plan_export(
            [
                entry(1, "a.jpg", T0, ranked_event_id=1),
                entry(2, "b.jpg", T0.replace(minute=1), ranked_event_id=2),
            ],
            [],
            [facts(1, place_name="A, b"), facts(2, place_name="A / b")],
        )

        assert len({planned.destination_path for planned in plan}) == 2

    @pytest.mark.parametrize(("count", "expected_width"), [(999, 3), (1000, 4)])
    def test_the_width_is_uniform_per_day(self, count: int, expected_width: int) -> None:
        plan = plan_export(
            [
                entry(index, f"{index:04d}.jpg", T0.replace(microsecond=index))
                for index in range(count)
            ],
            [],
            [],
        )

        widths = {len(planned.destination_path.rsplit("_", 1)[1].split(".")[0]) for planned in plan}
        assert widths == {expected_width}
        assert plan[0].destination_path.endswith(f"_{1:0{expected_width}d}.jpg")

    def test_lexicographic_order_of_names_matches_the_time_order(self) -> None:
        moments = [T0.replace(minute=minute) for minute in (3, 1, 2)]
        plan = plan_export(
            [entry(index, f"{index}.jpg", moment) for index, moment in enumerate(moments)],
            [],
            [],
        )

        names = [planned.destination_path.rsplit("/", 1)[1] for planned in plan]
        assert names == sorted(names)

    def test_an_uppercase_suffix_is_lowercased_without_converting_the_format(self) -> None:
        plan = plan_export([entry(1, "IMG.HEIC")], [], [])

        assert plan[0].destination_path == f"{DAY}/{DAY}_001.heic"

    def test_an_unsupported_suffix_is_a_planned_single_failure_with_a_fixed_sentence(self) -> None:
        """S1: Die Endung stammt aus einem Fremdwert. Ein Suffix ausserhalb `IMAGE_EXTENSIONS`
        wird nie als Ziel geschrieben - die Zeile traegt den festen Satz und bleibt Quellpfad."""
        plan = plan_export([entry(1, "a.gif")], [], [])

        assert plan[0].error == UNSUPPORTED_EXTENSION_ERROR
        assert plan[0].destination_path == "a.gif"
        assert not DESTINATION_PATTERN.fullmatch(plan[0].destination_path)

    def test_a_source_without_a_suffix_is_a_single_failure(self) -> None:
        plan = plan_export([entry(1, "ohne_endung")], [], [])

        assert plan[0].error == UNSUPPORTED_EXTENSION_ERROR

    def test_the_worst_case_name_stays_below_the_webdav_segment_limit(self) -> None:
        long_name = "ü" * 80
        plan = plan_export(
            [entry(1, "a.jpg", T0, ranked_event_id=1)],
            [],
            [facts(1, place_kind="landmark", landmark_name=long_name, place_name=long_name)],
        )

        file_name = plan[0].destination_path.split("/", 1)[1]
        assert len(file_name.encode("ascii")) < 255
        part = file_name.split("_", 2)[2].rsplit(".", 1)[0]
        assert len(part) == EVENT_NAME_PART_MAX_LENGTH

    def test_every_destination_is_safe_for_the_remote_path(self) -> None:
        plan = plan_export(
            [
                entry(1, "a.jpg", T0, ranked_event_id=1),
                entry(2, "b.JPG", T0.replace(day=2)),
            ],
            [],
            [facts(1, place_name="../../etc/passwd")],
        )

        for planned in plan:
            assert DESTINATION_PATTERN.fullmatch(planned.destination_path)
            assert planned.destination_path.count("/") == 1
            assert ".." not in planned.destination_path
            assert all(
                not segment.startswith(".") for segment in planned.destination_path.split("/")
            )


class TestRawExtensions:
    def test_the_raw_set_is_exactly_the_eight_documented_suffixes(self) -> None:
        assert RAW_EXTENSIONS == {".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".dng"}

    def test_raw_and_image_suffixes_stay_disjoint(self) -> None:
        """Ein Partner traegt eine Endung, die der Scan NIE als eigenes Foto aufnimmt - sonst
        stuende dieselbe Datei zugleich als Foto und als Begleitdatei im Lauf."""
        assert RAW_EXTENSIONS.isdisjoint(IMAGE_EXTENSIONS)


class TestCompanionsOf:
    @pytest.mark.parametrize(
        ("photo", "file_names", "expected"),
        [
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.CR2", "IMG_1.CR2.xmp", "IMG_1.xmp"],
                [("raw", "IMG_1.CR2"), ("sidecar", "IMG_1.CR2.xmp"), ("sidecar", "IMG_1.xmp")],
                id="alle-drei-restformen",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.CR2", "IMG_1.CR2.XMP", "IMG_1.XMP"],
                [
                    ("raw", "IMG_1.CR2"),
                    ("sidecar", "IMG_1.CR2.XMP"),
                    ("sidecar", "IMG_1.XMP"),
                ],
                id="xmp-endung-ohne-grossschreibung",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.Cr2", "IMG_1.Cr2.Xmp", "IMG_1.Xmp"],
                [
                    ("raw", "IMG_1.Cr2"),
                    ("sidecar", "IMG_1.Cr2.Xmp"),
                    ("sidecar", "IMG_1.Xmp"),
                ],
                id="gemischte-schreibweise-der-xmp-endung",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.NEF", "IMG_1.CR2", "IMG_1.ARW"],
                [("raw", "IMG_1.ARW"), ("raw", "IMG_1.CR2"), ("raw", "IMG_1.NEF")],
                id="mehrere-raw-varianten-nach-name",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.DNG", "IMG_1.CR2", "IMG_1.DNG.xmp", "IMG_1.CR2.xmp", "IMG_1.xmp"],
                [
                    ("raw", "IMG_1.CR2"),
                    ("raw", "IMG_1.DNG"),
                    ("sidecar", "IMG_1.CR2.xmp"),
                    ("sidecar", "IMG_1.DNG.xmp"),
                    ("sidecar", "IMG_1.xmp"),
                ],
                id="erst-raw-dann-sidecars-je-nach-name",
            ),
            pytest.param(
                "a.b.jpg",
                ["a.b.CR2", "a.CR2", "a.b.xmp"],
                [("raw", "a.b.CR2"), ("sidecar", "a.b.xmp")],
                id="stamm-mit-punkt",
            ),
            pytest.param(
                "IMG_1.JPG",
                ["IMG_1.cr2", "IMG_1.Cr2"],
                [("raw", "IMG_1.Cr2"), ("raw", "IMG_1.cr2")],
                id="fotoendung-ohne-grossschreibung-und-schreibweise-bleibt",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.mov", "IMG_1.mp4", "IMG_1.tif", "IMG_1.CR2.bak", "IMG_1.jpeg"],
                [],
                id="nie-begleiter",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.xmp"],
                [],
                id="xmp-ohne-raw",
            ),
            pytest.param(
                "IMG_1.gif",
                ["IMG_1.CR2", "IMG_1.xmp"],
                [],
                id="fotoendung-ausserhalb-der-bildendungen",
            ),
            pytest.param("ohne_endung", ["ohne_endung.CR2"], [], id="foto-ohne-endung"),
            pytest.param("IMG_1.jpg", ["img_1.CR2"], [], id="stamm-zeichengenau"),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.CR2", "IMG_1.cr2.xmp"],
                [("raw", "IMG_1.CR2")],
                id="sidecar-nur-bei-exakt-demselben-raw-namen",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.CR2", "IMG_1.CR2.xmp"],
                [("raw", "IMG_1.CR2"), ("sidecar", "IMG_1.CR2.xmp")],
                id="sidecar-bei-exaktem-raw-namen",
            ),
            pytest.param(
                "IMG_1.jpg",
                ["IMG_1.DNG", "IMG_1.CR2.xmp"],
                [("raw", "IMG_1.DNG")],
                id="cr2-sidecar-ohne-cr2-partner",
            ),
            pytest.param("IMG_1.jpg", ["IMG_1."], [], id="leerer-rest"),
            pytest.param("IMG_1.jpg", ["IMG_1..CR2"], [], id="rest-mit-fuehrendem-punkt"),
            pytest.param("IMG_1.jpg", ["IMG_1.CR2 "], [], id="rest-mit-leerzeichen"),
        ],
    )
    def test_the_three_rest_forms(
        self, photo: str, file_names: list[str], expected: list[tuple[str, str]]
    ) -> None:
        found = companions_of(photo, file_names)

        assert [(companion.kind, companion.name) for companion in found] == expected

    @pytest.mark.parametrize(
        "hostile",
        [
            "..",
            "a/b",
            "%2e%2e",
            "IMG_1\\CR2",
            "IMG_1.CR2\r\n",
            "IMG_1\x00.CR2",
            "IMG_1\u202eCR2",
            "IMG_1\u200bCR2",
            "IMG_1.СR2",
            "IMG_1.CR2/../evil",
            "IMG_1.CR2.bak",
            "IMG_1...xmp",
        ],
    )
    def test_a_hostile_listing_name_is_never_a_companion(self, hostile: str) -> None:
        assert companions_of("IMG_1.jpg", [hostile]) == []

    def test_the_name_from_the_listing_is_returned_unchanged(self) -> None:
        found = companions_of("IMG_1.jpg", ["IMG_1.Cr2"])

        assert [companion.name for companion in found] == ["IMG_1.Cr2"]


class TestPlanCompanions:
    def test_each_companion_gets_the_photo_destination_with_its_own_rest(self) -> None:
        plan = plan_export([entry(1, "Tag1/IMG_1.jpg")], [], [])

        companions = plan_companions(plan, {"Tag1": ["IMG_1.CR2", "IMG_1.CR2.xmp", "IMG_1.xmp"]})

        assert [
            (companion.kind, companion.relative_path, companion.destination_path)
            for companion in companions
        ] == [
            ("raw", "Tag1/IMG_1.CR2", f"{DAY}/{DAY}_001.CR2"),
            ("sidecar", "Tag1/IMG_1.CR2.xmp", f"{DAY}/{DAY}_001.CR2.xmp"),
            ("sidecar", "Tag1/IMG_1.xmp", f"{DAY}/{DAY}_001.xmp"),
        ]
        assert {companion.photo_id for companion in companions} == {1}

    def test_a_photo_directly_in_the_root_keeps_its_bare_relative_path(self) -> None:
        plan = plan_export([entry(1, "IMG_1.jpg")], [], [])

        companions = plan_companions(plan, {"": ["IMG_1.CR2"]})

        assert [companion.relative_path for companion in companions] == ["IMG_1.CR2"]
        assert [companion.destination_path for companion in companions] == [f"{DAY}/{DAY}_001.CR2"]

    def test_a_planned_error_row_gets_no_companions(self) -> None:
        plan = plan_export([entry(1, "a.gif")], [], [])

        assert plan_companions(plan, {"": ["a.CR2", "a.xmp"]}) == []

    def test_two_photos_with_the_same_stem_each_get_their_own_copy(self) -> None:
        plan = plan_export(
            [entry(1, "IMG_1.jpg", T0), entry(2, "IMG_1.heic", T0.replace(minute=1))],
            [],
            [],
        )

        companions = plan_companions(plan, {"": ["IMG_1.CR2"]})

        assert [(companion.photo_id, companion.destination_path) for companion in companions] == [
            (1, f"{DAY}/{DAY}_001.CR2"),
            (2, f"{DAY}/{DAY}_002.CR2"),
        ]
        # Zwei Fotos, zwei Kopien: dasselbe RAW wird zweimal uebertragen und zweimal gezaehlt.
        assert len(companions) == 2

    def test_the_same_name_in_two_folders_reads_its_own_folder_listing(self) -> None:
        plan = plan_export(
            [entry(1, "Tag1/img.jpg", T0), entry(2, "Tag2/img.jpg", T0.replace(minute=1))],
            [],
            [],
        )

        companions = plan_companions(plan, {"Tag1": ["img.CR2"], "Tag2": ["img.CR2", "img.xmp"]})

        assert [
            (companion.kind, companion.relative_path, companion.destination_path)
            for companion in companions
        ] == [
            ("raw", "Tag1/img.CR2", f"{DAY}/{DAY}_001.CR2"),
            ("raw", "Tag2/img.CR2", f"{DAY}/{DAY}_002.CR2"),
            ("sidecar", "Tag2/img.xmp", f"{DAY}/{DAY}_002.xmp"),
        ]

    def test_companions_follow_their_photo_in_plan_order(self) -> None:
        plan = plan_export([entry(1, "a.jpg", T0), entry(2, "b.jpg", T0.replace(minute=1))], [], [])

        companions = plan_companions(plan, {"": ["a.DNG", "a.xmp", "b.CR2", "b.CR2.xmp"]})

        assert [companion.photo_id for companion in companions] == [1, 1, 2, 2]
        assert [companion.kind for companion in companions] == [
            "raw",
            "sidecar",
            "raw",
            "sidecar",
        ]

    def test_all_destinations_of_the_run_stay_pairwise_distinct_and_safe(self) -> None:
        plan = plan_export(
            [entry(1, "IMG_1.jpg", T0), entry(2, "IMG_1.heic", T0.replace(minute=1))],
            [],
            [],
        )
        companions = plan_companions(plan, {"": ["IMG_1.CR2", "IMG_1.CR2.xmp", "IMG_1.xmp"]})

        destinations = [planned.destination_path for planned in plan] + [
            companion.destination_path for companion in companions
        ]

        assert len(set(destinations)) == len(destinations)
        for destination in destinations:
            assert destination.count("/") == 1
            assert re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}/[A-Za-z0-9_.-]+", destination)

    def test_the_worst_case_destination_name_stays_within_236_bytes(self) -> None:
        long_name = "ü" * 80
        plan = plan_export(
            [entry(1, "a.jpg", T0, ranked_event_id=1)],
            [],
            [facts(1, place_kind="landmark", landmark_name=long_name, place_name=long_name)],
        )

        companions = plan_companions(plan, {"": ["a.DNG", "a.DNG.xmp"]})

        assert len(companions) == 2
        for companion in plan_companions(plan, {"": ["a.DNG", "a.DNG.xmp"]}):
            file_name = companion.destination_path.split("/", 1)[1]
            assert len(file_name.encode("ascii")) <= 236

    def test_a_folder_without_a_listing_entry_yields_nothing(self) -> None:
        plan = plan_export([entry(1, "Tag1/a.jpg")], [], [])

        assert plan_companions(plan, {}) == []


SRC_DIR = Path(photosort.__file__).resolve().parent


def _imports(relative_path: str) -> set[str]:
    tree = ast.parse((SRC_DIR / relative_path).read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.add(node.module)
    return modules


def test_the_plan_module_is_pure() -> None:
    """Rein: keine `api/`-, keine DB-Imports - der Plan laeuft im Worker und ist ohne Session
    pruefbar."""
    modules = _imports("export_plan.py")

    assert not {module for module in modules if module.startswith("photosort.api")}
    assert modules.isdisjoint({"photosort.db", "photosort.models"})


def test_the_export_modules_add_no_logging() -> None:
    """S9: Keine neue Logzeile - ein Dateiname aus WebDAV darf Zeilenumbrueche enthalten, und
    Pfade sowie Ortsnamen gehoeren nicht in `docker compose logs`."""
    for module in ("export_plan.py", "worker/export.py", "api/export.py"):
        assert "logging" not in _imports(module)

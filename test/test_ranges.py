"""Tests for kp.ranges: measure cuts by duration, count, and caller distributions."""

import random
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import matplotlib
import numpy as np
from parameterized import parameterized

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import kernpy as kp
from kernpy.core.ranges import (
    MeasureClock,
    _weights,
    pack_count,
    pack_count_by_measures,
    pack_duration,
    parse_meter_duration,
    parse_tempo_mark,
    ranges as compute_ranges,
    read_measure_timeline,
    skip_prefix,
)


RESOURCES = Path(__file__).parent / "resources"
SCORES = RESOURCES / "fragments" / "scores"
GRANDSTAFF = RESOURCES / "grandstaff" / "5901766.krn"
CHORALE = RESOURCES / "legacy" / "chor009.krn"
DIVERTIMENTO = RESOURCES / "mozart" / "divertimento-quartet.krn"
EXPECTED = RESOURCES / "fragments" / "expected"
BULK_LIMIT = 5
# Cuts sit on barlines, so a fragment may run past the requested duration by less than one bar.
# Generated plots and dumped bulk fragments are not part of the repository.
OUTPUT = Path(__file__).parent / "output" / "ranges"


def _load_score(name):
    document, _errors = kp.load(SCORES / name)
    return document


def _measure_seconds(document, tempo):
    """Duration of a reloaded fragment. ``tempo`` is required because dump does not replay ``*MM``."""
    clocks = read_measure_timeline(document, "*M4/4", read_tempo=False)
    return sum(_weights(clocks, Fraction(tempo), require_tempo=True), Fraction(0))


def _assert_cover(test, pairs, measure_count, start=1):
    test.assertTrue(pairs)
    test.assertEqual(start, pairs[0][0])
    test.assertEqual(measure_count, pairs[-1][1])
    for (left, right), (next_left, _next_right) in zip(pairs, pairs[1:]):
        test.assertLessEqual(left, right)
        test.assertEqual(right + 1, next_left)


class ParseMeterTest(unittest.TestCase):
    @parameterized.expand([
        ("*M4/4", Fraction(1)),
        ("*M3/4", Fraction(3, 4)),
        ("*M6/8", Fraction(3, 4)),
        ("*M2/2", Fraction(1)),
        ("*M2/4", Fraction(1, 2)),
        ("*M5/4", Fraction(5, 4)),
        ("*M3/8", Fraction(3, 8)),
        ("*M7/8", Fraction(7, 8)),
        ("*M9/8", Fraction(9, 8)),
        ("*M12/8", Fraction(3, 2)),
        ("*M2+3/8", Fraction(5, 8)),
        ("*M3/4+3/8", Fraction(3, 4) + Fraction(3, 8)),
        ("*met(C)", Fraction(1)),
        ("*met(c)", Fraction(1)),
        ("*M(C)", Fraction(1)),
        ("*M(c)", Fraction(1)),
        ("*met(C|)", Fraction(1)),
        ("*met(c|)", Fraction(1)),
        ("*M(C|)", Fraction(1)),
        ("*M(c|)", Fraction(1)),
    ])
    def test_duration_in_whole_notes(self, encoding, expected):
        self.assertEqual(expected, parse_meter_duration(encoding))

    @parameterized.expand([
        ("*M2/4:3/4",),
        ("*M2/4|3/4",),
        ("*M4/4%2",),
        ("*met(O)",),
        ("4/4",),
        ("",),
        (None,),
    ])
    def test_rejected_meter(self, encoding):
        with self.assertRaisesRegex(ValueError, "meter"):
            parse_meter_duration(encoding)


class ParseTempoTest(unittest.TestCase):
    def test_integer_and_decimal(self):
        self.assertEqual(Fraction(60), parse_tempo_mark("*MM60"))
        self.assertEqual(Fraction("60.5"), parse_tempo_mark("*MM60.5"))
        self.assertEqual(Fraction(70), parse_tempo_mark("*MM70"))

    @parameterized.expand([
        ("*MM60-120",),
        ("*MM",),
        ("MM60",),
        ("",),
    ])
    def test_rejected_tempo(self, encoding):
        with self.assertRaisesRegex(ValueError, "tempo"):
            parse_tempo_mark(encoding)


class PackTest(unittest.TestCase):
    def test_duration_exact_groups(self):
        self.assertEqual(
            [(1, 2), (3, 4)],
            pack_duration([Fraction(4)] * 4, lambda: Fraction(8), keep_tail=True),
        )

    def test_duration_shorter_than_one_bar(self):
        self.assertEqual(
            [(1, 1), (2, 2), (3, 3), (4, 4)],
            pack_duration([Fraction(4)] * 4, lambda: Fraction(1), keep_tail=True),
        )

    def test_tail_policy(self):
        self.assertEqual([(1, 4)], pack_duration([Fraction(4)] * 4, lambda: Fraction(100), keep_tail=True))
        self.assertEqual([], pack_duration([Fraction(4)] * 4, lambda: Fraction(100), keep_tail=False))
        kept = pack_duration([Fraction(3)] * 8, lambda: Fraction(8), keep_tail=True)
        dropped = pack_duration([Fraction(3)] * 8, lambda: Fraction(8), keep_tail=False)
        self.assertEqual([(1, 3), (4, 6), (7, 8)], kept)
        self.assertEqual([(1, 3), (4, 6)], dropped)

    def test_callable_is_sampled_once_per_started_fragment(self):
        draws = iter([Fraction(4), Fraction(12), Fraction(4), Fraction(4)])
        seen = []

        def next_target():
            value = next(draws)
            seen.append(value)
            return value

        pairs = pack_duration([Fraction(4)] * 6, next_target, keep_tail=True)
        self.assertEqual([(1, 1), (2, 4), (5, 5), (6, 6)], pairs)
        self.assertEqual(4, len(seen))

    def test_count_split_and_earlier_tie(self):
        self.assertEqual([(1, 2), (3, 4)], pack_count([Fraction(4)] * 4, 2))
        self.assertEqual([(1, 4)], pack_count([Fraction(4)] * 4, 1))
        self.assertEqual([(1, 1), (2, 2), (3, 3), (4, 4)], pack_count([Fraction(4)] * 4, 4))
        self.assertEqual([(1, 1), (2, 3)], pack_count([Fraction(3), Fraction(2), Fraction(3)], 2))
        seconds = [Fraction(4), Fraction(4), Fraction(2), Fraction(2), Fraction(2), Fraction(2)]
        self.assertEqual([(1, 1), (2, 3), (4, 6)], pack_count(seconds, 3))

    def test_count_rejects_bad_values(self):
        with self.assertRaisesRegex(ValueError, "count"):
            pack_count([Fraction(4)] * 4, 5)

    def test_equal_measure_groups_without_a_clock(self):
        self.assertEqual([(1, 2), (3, 4)], pack_count_by_measures(4, 2))
        self.assertEqual([(1, 2), (3, 4), (5, 5)], pack_count_by_measures(5, 3))
        with self.assertRaisesRegex(ValueError, "count"):
            pack_count_by_measures(3, 4)

    def test_skip_prefix(self):
        seconds = [Fraction(4)] * 4
        self.assertEqual(0, skip_prefix(seconds, Fraction(0)))
        self.assertEqual(1, skip_prefix(seconds, Fraction(4)))
        self.assertEqual(2, skip_prefix(seconds, Fraction(5)))
        self.assertEqual(3, skip_prefix(seconds, Fraction(12)))
        self.assertEqual(4, skip_prefix(seconds, Fraction(16)))


class RangesBehaviorTest(unittest.TestCase):
    def test_four_four_duration_and_tempo_override(self):
        document = _load_score("four_four_4.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=8))
        self.assertEqual([(1, 4)], compute_ranges(document, duration=8, tempo=120))
        self.assertEqual([(1, 1), (2, 2), (3, 3), (4, 4)], compute_ranges(document, duration=4))
        self.assertEqual([(1, 4)], compute_ranges(document, duration=100))
        self.assertEqual([], compute_ranges(document, duration=100, keep_tail=False))

    def test_three_four_takes_more_bars_than_four_four(self):
        four = compute_ranges(_load_score("four_four_4.krn"), duration=8)
        three = compute_ranges(_load_score("three_four_8.krn"), duration=8)
        self.assertEqual([(1, 2), (3, 4)], four)
        self.assertEqual([(1, 3), (4, 6), (7, 8)], three)

    def test_meter_change_and_count(self):
        document = _load_score("meter_change.krn")
        self.assertEqual([(1, 2), (3, 6)], compute_ranges(document, duration=8))
        self.assertEqual([(1, 1), (2, 3), (4, 6)], compute_ranges(document, count=3))

    def test_tempo_change_is_used_until_overwritten(self):
        document = _load_score("tempo_change.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=6))
        self.assertEqual(
            [(1, 1), (2, 2), (3, 3), (4, 4)],
            compute_ranges(document, duration=4, tempo=60),
        )

    def test_dump_replays_the_meter_and_not_an_earlier_metronome_mark(self):
        document = _load_score("three_four_mm90.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=6, tempo=60))
        exported = kp.dumps(document, from_measure=3, to_measure=4)
        self.assertIn("*M3/4", exported)
        self.assertNotIn("*MM90", exported)
        self.assertEqual((EXPECTED / "three_four_from_3.krn").read_text(), exported)

    def test_metronome_inside_the_slice_is_exported(self):
        exported = kp.dumps(_load_score("metronome_inside.krn"), from_measure=3, to_measure=4)
        self.assertIn("*MM90", exported)

    def test_missing_meter_uses_the_fallback(self):
        document = _load_score("no_meter_four.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=8))
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=6, fallback_meter="*M3/4"))

    def test_common_time_and_additive_meter(self):
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(_load_score("common_time.krn"), duration=8))
        additive = _load_score("additive_4.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(additive, duration=5))

    def test_offset_static_and_sampled_once(self):
        document = _load_score("four_four_4.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=8, offset=0))
        self.assertEqual([(2, 3), (4, 4)], compute_ranges(document, duration=8, offset=4))
        self.assertEqual([(3, 4)], compute_ranges(document, duration=8, offset=5))
        self.assertEqual([(4, 4)], compute_ranges(document, duration=8, offset=12))
        self.assertEqual([], compute_ranges(document, duration=8, offset=12, keep_tail=False))
        self.assertEqual([], compute_ranges(document, duration=8, offset=16))
        self.assertEqual([(2, 2), (3, 4)], compute_ranges(document, count=2, offset=4))
        calls = []

        def phase():
            calls.append(1)
            return 4

        self.assertEqual([(2, 3), (4, 4)], compute_ranges(document, duration=8, offset=phase))
        self.assertEqual([1], calls)

    def test_random_uniform_triangular_and_offset(self):
        eight = _load_score("four_four_8.krn")
        uniform = random.Random(0)
        self.assertEqual(
            [(1, 3), (4, 6), (7, 8)],
            compute_ranges(eight, duration=lambda: uniform.uniform(6, 10)),
        )
        triangular = random.Random(0)
        self.assertEqual(
            [(1, 3), (4, 6), (7, 8)],
            compute_ranges(eight, duration=lambda: triangular.triangular(6, 14, 10)),
        )
        twelve = _load_score("four_four_12.krn")
        triangular = random.Random(0)
        self.assertEqual(
            [(1, 3), (4, 6), (7, 9), (10, 12)],
            compute_ranges(twelve, duration=lambda: triangular.triangular(6, 14, 10)),
        )
        phase = random.Random(1)
        length = random.Random(0)
        self.assertEqual(
            [(2, 4), (5, 7), (8, 8)],
            compute_ranges(
                eight,
                offset=lambda: phase.uniform(0, 8),
                duration=lambda: length.uniform(6, 10),
            ),
        )

    def test_numpy_uniform_normal_and_integers_are_deterministic(self):
        document = _load_score("four_four_12.krn")

        def cut(build):
            generator = np.random.default_rng(0)
            return compute_ranges(document, duration=build(generator))

        uniform_a = cut(lambda generator: lambda: generator.uniform(6, 10))
        uniform_b = cut(lambda generator: lambda: generator.uniform(6, 10))
        normal_a = cut(lambda generator: lambda: float(generator.normal(loc=12, scale=1)))
        normal_b = cut(lambda generator: lambda: float(generator.normal(loc=12, scale=1)))
        integer_a = cut(lambda generator: lambda: int(generator.integers(8, 16)))
        integer_b = cut(lambda generator: lambda: int(generator.integers(8, 16)))
        self.assertEqual(uniform_a, uniform_b)
        self.assertEqual(normal_a, normal_b)
        self.assertEqual(integer_a, integer_b)
        _assert_cover(self, uniform_a, 12)
        _assert_cover(self, normal_a, 12)
        _assert_cover(self, integer_a, 12)

    def test_count_keeps_every_measure(self):
        document = _load_score("four_four_4.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, count=2, keep_tail=False))

    def test_count_without_a_kern_spine_splits_barlines(self):
        document = _load_score("dynam_four.krn")
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, count=2))
        self.assertEqual([(1, 4)], compute_ranges(document, count=1))

    def test_kern_beside_dynam_uses_the_kern_clock(self):
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(_load_score("kern_and_dynam.krn"), duration=8))

    def test_a_slice_keeps_a_column_for_spines_without_a_signature(self):
        document = _load_score("kern_and_dynam.krn")
        exported = kp.dumps(document, from_measure=2, to_measure=3)
        rows = [line.split("\t") for line in exported.splitlines() if line]
        self.assertTrue(rows)
        self.assertTrue(all(len(row) == len(rows[0]) for row in rows))
        reloaded, errors = kp.loads(exported)
        self.assertEqual([], errors)
        self.assertEqual(2, reloaded.measures_count())

    def test_spine_disagreement(self):
        with self.assertRaisesRegex(ValueError, "meter"):
            compute_ranges(_load_score("disagree_meter.krn"), duration=4, tempo=60)
        with self.assertRaisesRegex(ValueError, "tempo"):
            compute_ranges(_load_score("disagree_tempo.krn"), duration=4)
        self.assertEqual([(1, 1)], compute_ranges(_load_score("disagree_tempo.krn"), duration=4, tempo=60))

    def test_no_metronome_mark(self):
        document = _load_score("no_mm.krn")
        with self.assertRaisesRegex(ValueError, "tempo"):
            compute_ranges(document, duration=8)
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, count=2))
        self.assertEqual([(1, 2), (3, 4)], compute_ranges(document, duration=8, tempo=60))


class RangesErrorTest(unittest.TestCase):
    def setUp(self):
        self.document = _load_score("four_four_4.krn")

    def test_document_type(self):
        with self.assertRaisesRegex(TypeError, "Document"):
            compute_ranges("**kern", duration=8)

    def test_no_measures(self):
        with self.assertRaisesRegex(ValueError, "measure"):
            compute_ranges(_load_score("empty_kern.krn"), count=1)

    def test_duration_and_offset_require_a_kern_spine(self):
        document = _load_score("dynam_two.krn")
        with self.assertRaisesRegex(ValueError, "kern"):
            compute_ranges(document, duration=8, tempo=60)
        with self.assertRaisesRegex(ValueError, "kern"):
            compute_ranges(document, count=1, offset=1)
        self.assertEqual([(1, 1), (2, 2)], compute_ranges(document, count=2))

    def test_budget_is_exclusive(self):
        with self.assertRaisesRegex(ValueError, "duration"):
            compute_ranges(self.document, duration=8, count=2)
        with self.assertRaisesRegex(ValueError, "duration"):
            compute_ranges(self.document)

    @parameterized.expand([
        (True,),
        (0,),
        (-1,),
        (float("nan"),),
        (float("inf"),),
        ("8",),
    ])
    def test_bad_duration_number(self, value):
        with self.assertRaisesRegex(ValueError, "duration"):
            compute_ranges(self.document, duration=value)

    def test_bad_duration_callable(self):
        for value in (0, -1, float("nan"), float("inf"), True, "8"):
            with self.assertRaisesRegex(ValueError, "duration"):
                compute_ranges(self.document, duration=lambda value=value: value)

    def test_duration_callable_type_error_propagates(self):
        def needs_an_argument(value):
            return value

        with self.assertRaises(TypeError):
            compute_ranges(self.document, duration=needs_an_argument)

    @parameterized.expand([(True,), (2.5,), (0,), (-1,)])
    def test_bad_count(self, value):
        with self.assertRaisesRegex(ValueError, "count"):
            compute_ranges(self.document, count=value)

    def test_count_larger_than_the_score(self):
        with self.assertRaisesRegex(ValueError, "count"):
            compute_ranges(self.document, count=5)
        with self.assertRaisesRegex(ValueError, "count"):
            compute_ranges(self.document, count=4, offset=4)

    @parameterized.expand([(True,), (0,), (-1,), (float("nan"),), (float("inf"),)])
    def test_bad_tempo(self, value):
        with self.assertRaisesRegex(ValueError, "tempo"):
            compute_ranges(self.document, duration=8, tempo=value)

    def test_tempo_range_mark(self):
        with self.assertRaisesRegex(ValueError, "tempo"):
            compute_ranges(_load_score("tempo_range.krn"), duration=4)

    @parameterized.expand([
        ("meter_alternating.krn",),
        ("meter_interchanging.krn",),
        ("meter_percent.krn",),
        ("meter_mensural.krn",),
    ])
    def test_unsupported_meter_in_a_score(self, name):
        with self.assertRaisesRegex(ValueError, "meter"):
            compute_ranges(_load_score(name), duration=4)

    @parameterized.expand([("4/4",), ("",), (None,)])
    def test_bad_fallback(self, fallback):
        with self.assertRaisesRegex(ValueError, "meter"):
            compute_ranges(_load_score("no_meter_one.krn"), duration=4, fallback_meter=fallback)

    def test_tempo_does_not_flow_backward(self):
        with self.assertRaisesRegex(ValueError, "tempo"):
            compute_ranges(_load_score("late_mm.krn"), duration=8)

    @parameterized.expand([(True,), (-1,), (float("nan"),), (float("inf"),), ("1",)])
    def test_bad_offset(self, value):
        with self.assertRaisesRegex(ValueError, "offset"):
            compute_ranges(self.document, duration=8, offset=value)

    def test_bad_offset_callable(self):
        with self.assertRaisesRegex(ValueError, "offset"):
            compute_ranges(self.document, duration=8, offset=lambda: -1)

        def needs_an_argument(value):
            return value

        with self.assertRaises(TypeError):
            compute_ranges(self.document, duration=8, offset=needs_an_argument)


class MockLayerTest(unittest.TestCase):
    def test_public_function_forwards_arguments(self):
        document = _load_score("four_four_2.krn")
        with patch("kernpy.io.public.compute_ranges", return_value=[(1, 2)]) as compute:
            result = kp.ranges(
                document,
                duration=8,
                tempo=60,
                offset=1,
                fallback_meter="*M3/4",
                keep_tail=False,
            )
        self.assertEqual([(1, 2)], result)
        compute.assert_called_once_with(
            document,
            duration=8,
            count=None,
            tempo=60,
            offset=1,
            fallback_meter="*M3/4",
            keep_tail=False,
        )

    def test_duration_and_count_dispatch_to_different_packers(self):
        document = _load_score("four_four_4.krn")
        with patch("kernpy.core.ranges.pack_duration", return_value=[(1, 4)]) as duration_packer:
            with patch("kernpy.core.ranges.pack_count") as count_packer:
                compute_ranges(document, duration=8)
        duration_packer.assert_called_once()
        count_packer.assert_not_called()

        with patch("kernpy.core.ranges.pack_count", return_value=[(1, 4)]) as count_packer:
            with patch("kernpy.core.ranges.pack_duration") as duration_packer:
                compute_ranges(document, count=1)
        count_packer.assert_called_once()
        duration_packer.assert_not_called()

    def test_timeline_can_be_replaced_without_parsing(self):
        document = _load_score("four_four_2.krn")
        clocks = [MeasureClock(Fraction(1), Fraction(60)), MeasureClock(Fraction(1), Fraction(60))]
        with patch("kernpy.core.ranges.read_measure_timeline", return_value=clocks):
            self.assertEqual([(1, 2)], compute_ranges(document, duration=8))

    def test_the_callers_callable_is_forwarded_unchanged(self):
        document = _load_score("four_four_2.krn")

        def owned_by_the_caller():
            return 8

        with patch("kernpy.io.public.compute_ranges", return_value=[]) as compute:
            kp.ranges(document, duration=owned_by_the_caller)
        self.assertIs(compute.call_args.kwargs["duration"], owned_by_the_caller)

    def test_offset_is_applied_by_the_skip_layer(self):
        document = _load_score("four_four_4.krn")
        with patch("kernpy.core.ranges.skip_prefix", return_value=1) as skipped:
            compute_ranges(document, duration=8, offset=4)
        self.assertEqual(Fraction(4), skipped.call_args.args[1])

    def test_kernpy_does_not_import_a_distribution_library(self):
        source = Path(compute_ranges.__code__.co_filename).read_text()
        self.assertNotIn("import random", source)
        self.assertNotIn("import numpy", source)
        self.assertNotIn("import matplotlib", source)


class BulkFragmentTest(unittest.TestCase):
    """Dump at most five fragments, reload them, and compare durations.

    The sampled numbers belong to the test, the same way they belong to your code.
    kernpy only calls the function it was given. A reloaded fragment can run past the
    request by less than one of its bars, because the cut stays on a barline.
    ``dump`` does not copy ``*MM``, so the reload is measured with the same tempo
    the cut used. A spine with no signature keeps its column as ``*``.
    """

    SCORES = (
        ("chorale", CHORALE, 60),
        ("divertimento", DIVERTIMENTO, 70),
        ("fantasia", GRANDSTAFF, 60),
    )

    def _plot(self, name, requested, measured):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        figure, axis = plt.subplots()
        positions = list(range(1, len(requested) + 1))
        axis.bar([position - 0.15 for position in positions], [float(value) for value in requested], width=0.3, label="requested by your code")
        axis.bar([position + 0.15 for position in positions], [float(value) for value in measured], width=0.3, label="reloaded fragment")
        axis.set_xlabel("fragment")
        axis.set_ylabel("seconds")
        axis.set_title(name)
        axis.legend()
        path = OUTPUT / f"{name}.png"
        figure.savefig(path)
        plt.close(figure)
        self.assertGreater(path.stat().st_size, 0)

    def _reload(self, document, pairs, tempo, directory):
        directory.mkdir(parents=True, exist_ok=True)
        measured = []
        longest_bars = []
        for index, (start, end) in enumerate(pairs, start=1):
            path = directory / f"{index:02d}_{start}-{end}.krn"
            kp.dump(document, path, from_measure=start, to_measure=end)
            fragment, _errors = kp.load(path)
            weights = _weights(
                read_measure_timeline(fragment, "*M4/4", read_tempo=False),
                Fraction(tempo),
                require_tempo=True,
            )
            measured.append(sum(weights, Fraction(0)))
            longest_bars.append(max(weights))
        return measured, longest_bars

    def test_each_score_and_duration_mode_stays_within_one_bar(self):
        for score_name, path, tempo in self.SCORES:
            document, _errors = kp.load(path)
            with self.subTest(score=score_name, mode="fixed"):
                pairs = kp.ranges(document, duration=8, tempo=tempo)[:BULK_LIMIT]
                self._compare_duration(score_name, "fixed", document, pairs, [Fraction(8)] * len(pairs), tempo)

            samples = []
            generator = random.Random(0)

            def uniform():
                value = generator.uniform(6, 10)
                samples.append(Fraction(str(value)))
                return value

            with self.subTest(score=score_name, mode="random_uniform"):
                pairs = kp.ranges(document, duration=uniform, tempo=tempo)
                self._compare_duration(score_name, "random_uniform", document, pairs[:BULK_LIMIT], samples[:BULK_LIMIT], tempo)

            numpy_samples = []
            bitgen = np.random.default_rng(0)

            def numpy_uniform():
                value = float(bitgen.uniform(6, 10))
                numpy_samples.append(Fraction(str(value)))
                return value

            with self.subTest(score=score_name, mode="numpy_uniform"):
                pairs = kp.ranges(document, duration=numpy_uniform, tempo=tempo)
                self._compare_duration(score_name, "numpy_uniform", document, pairs[:BULK_LIMIT], numpy_samples[:BULK_LIMIT], tempo)

    def test_each_score_count_mode_is_within_one_bar_of_an_equal_share(self):
        for score_name, path, tempo in self.SCORES:
            with self.subTest(score=score_name, mode="count"):
                document, _errors = kp.load(path)
                pairs = kp.ranges(document, count=BULK_LIMIT, tempo=tempo)
                self.assertEqual(BULK_LIMIT, len(pairs))
                weights = _weights(
                    read_measure_timeline(document, "*M4/4", read_tempo=False),
                    Fraction(tempo),
                    require_tempo=True,
                )
                ideal = sum(weights, Fraction(0)) / BULK_LIMIT
                # A nearest barline can miss an equal share by as much as the longest bar.
                self._compare_duration(
                    score_name,
                    "count",
                    document,
                    pairs,
                    [ideal] * len(pairs),
                    tempo,
                    allowance=max(weights),
                )

    def _compare_duration(self, score_name, mode, document, pairs, requested, tempo, allowance=None):
        self.assertGreaterEqual(len(pairs), 1)
        self.assertLessEqual(len(pairs), BULK_LIMIT)
        self.assertEqual(len(pairs), len(requested))
        measured, longest_bars = self._reload(document, pairs, tempo, OUTPUT / score_name / mode)
        self._plot(f"{score_name}_{mode}", requested, measured)
        for (start, end), target, seconds, longest in zip(pairs, requested, measured, longest_bars):
            gap = seconds - target
            limit = longest if allowance is None else allowance
            if allowance is not None or end == document.measures_count():
                self.assertLessEqual(abs(gap), limit)
            else:
                self.assertGreaterEqual(seconds, target)
                self.assertLessEqual(gap, limit)


class RealScoreTest(unittest.TestCase):
    def test_chorale_four_four_at_the_marked_tempo(self):
        document, _errors = kp.load(CHORALE)
        pairs = kp.ranges(document, duration=8)
        _assert_cover(self, pairs, document.measures_count())
        self.assertEqual((1, 2), pairs[0])
        self.assertTrue(all(end - start == 1 for start, end in pairs[:-1]))

        def distributed(seed):
            generator = random.Random(seed)
            return kp.ranges(document, duration=lambda: generator.uniform(8, 16))

        self.assertEqual(distributed(0), distributed(0))
        _assert_cover(self, distributed(0), document.measures_count())

        triangular = random.Random(1)
        triangular_pairs = kp.ranges(document, duration=lambda: triangular.triangular(6, 14, 10))
        _assert_cover(self, triangular_pairs, document.measures_count())

    def test_divertimento_three_four_at_mm70(self):
        document, _errors = kp.load(DIVERTIMENTO)
        pairs = kp.ranges(document, duration=8)
        _assert_cover(self, pairs, document.measures_count())
        self.assertEqual((1, 4), pairs[0])
        two_bars = Fraction(36, 7)  # two 3/4 bars at quarter = 70
        exact = kp.ranges(document, duration=two_bars)
        self.assertEqual((1, 2), exact[0])
        self.assertTrue(all(end - start == 1 for start, end in exact[:-1]))

        def numpy_cut():
            generator = np.random.default_rng(0)
            return kp.ranges(document, duration=lambda: generator.uniform(4, 9))

        self.assertEqual(numpy_cut(), numpy_cut())
        _assert_cover(self, numpy_cut(), document.measures_count())

    def test_grandstaff_changing_meters_need_an_explicit_tempo(self):
        document, _errors = kp.load(GRANDSTAFF)
        with self.assertRaisesRegex(ValueError, "tempo"):
            kp.ranges(document, duration=30)
        pairs = kp.ranges(document, duration=8, tempo=60)
        _assert_cover(self, pairs, document.measures_count())
        self.assertEqual((1, 2), pairs[0])
        self.assertTrue(any(end - start != 1 for start, end in pairs))
        quarters = kp.ranges(document, count=4)
        self.assertEqual(4, len(quarters))
        _assert_cover(self, quarters, document.measures_count())

        def normal_cut():
            generator = np.random.default_rng(1)
            return kp.ranges(document, tempo=60, duration=lambda: float(generator.normal(loc=20, scale=2)))

        sampled = normal_cut()
        self.assertEqual(sampled, normal_cut())
        _assert_cover(self, sampled, document.measures_count())

    def test_first_fragments_match_the_stored_exports(self):
        chorale, _errors = kp.load(CHORALE)
        start, end = kp.ranges(chorale, duration=8)[0]
        chorale_text = kp.dumps(chorale, from_measure=start, to_measure=end)
        self.assertEqual((EXPECTED / "chor009_first.krn").read_text(), chorale_text)
        self.assertIn("*M4/4", chorale_text)
        self.assertNotIn("*MM60", chorale_text)

        divertimento, _errors = kp.load(DIVERTIMENTO)
        start, end = kp.ranges(divertimento, duration=Fraction(36, 7))[0]
        divertimento_text = kp.dumps(divertimento, from_measure=start, to_measure=end)
        self.assertEqual((EXPECTED / "divertimento_first.krn").read_text(), divertimento_text)
        self.assertIn("*M3/4", divertimento_text)
        reloaded, errors = kp.loads(divertimento_text)
        self.assertEqual([], errors)
        self.assertEqual(end - start + 1, reloaded.measures_count())

        fantasia, _errors = kp.load(GRANDSTAFF)
        start, end = kp.ranges(fantasia, duration=8, tempo=60)[0]
        fantasia_text = kp.dumps(fantasia, from_measure=start, to_measure=end)
        fantasia_rows = [line.split("\t") for line in fantasia_text.splitlines() if line]
        self.assertTrue(all(len(row) == len(fantasia_rows[0]) for row in fantasia_rows))
        reloaded, errors = kp.loads(fantasia_text)
        self.assertEqual([], errors)
        self.assertEqual(end - start + 1, reloaded.measures_count())

"""Regression tests from a survey of kernpy 1.9.3 over about a million **kern pages (C. Peñarrubia, 2026-12-09).

Each case is the survey's minimal example, read and written with normalizedKern, the **kern spines only and
no global comments, as the survey did.
"""
import unittest

import kernpy as kp


def clean(text: str, encoding=kp.Encoding.normalizedKern) -> str:
    doc, _ = kp.loads(text)
    return kp.dumps(doc, spine_types=["**kern"], exclude={kp.TokenCategory.LINE_COMMENTS}, encoding=encoding,
                    show_measure_numbers=False)


def cell(token: str, encoding=kp.Encoding.normalizedKern) -> str:
    """The exported body of a one-token **kern document ('' if the row was dropped)."""
    out = clean(f"**kern\n{token}\n*-\n", encoding).strip().split("\n")
    return "\n".join(out[1:-1])


class SurveyKeptTokensTest(unittest.TestCase):
    """Sections 1-3: valid tokens that threw, and tokens that vanished without a warning."""

    def test_interpretations_are_kept(self):
        for t in ("*clefX", "*brackettup", "*Xbrackettup", "*met()", "*met(4)", "*met(12)", "*tacet",
                  "*15ma", "*X15ma", "*15ba", "*X15ba"):
            with self.subTest(token=t):
                self.assertEqual(t, cell(t))

    def test_unmodelled_interpretations_round_trip_byte_for_byte(self):
        src = "**kern\t**kern\n*clefG2\t*clefF4\n*tacet\t*15ma\n*Xbrackettup\t*X15ba\n*foo:bar\t*\n4c\t4C\n==\t==\n*-\t*-\n"
        doc, errors = kp.loads(src)
        self.assertEqual([], errors)
        self.assertEqual(src, kp.dumps(doc, encoding=kp.Encoding.normalizedKern, show_measure_numbers=False))

    def test_invisible_barline_is_kept(self):
        self.assertEqual("=-", cell("=-"))
        self.assertEqual("=:|!-", cell("=:|!-"))

    def test_invisible_barline_row_is_kept(self):
        out = clean("**kern\n*clefG2\n*M4/4\n4c\n4d\n4e\n4f\n=-\n4g\n4a\n4b\n4cc\n==\n*-\n")
        self.assertIn("\n=-\n", out)

    def test_tuplet_bracket_off_is_kept(self):
        out = clean("**kern\n*clefG2\n*M4/4\n*Xtuplet\n*Xbrackettup\n4c\n4d\n4e\n4f\n=\n*-\n")
        self.assertIn("*Xbrackettup", out)

    def test_section_label_with_spaces(self):
        self.assertEqual("*>1, 3", cell("*>1, 3"))

    def test_garbage_is_still_an_error(self):
        doc, errors = kp.loads("**kern\n4c%%%\n*-\n")
        self.assertTrue(errors)


class SurveyChordTest(unittest.TestCase):
    """Section 4.1: signs of one note copied to every note of the chord."""

    def test_tie_stays_on_its_note(self):
        self.assertEqual("4d] 4g", cell("4d] 4g"))

    def test_slur_stays_on_its_note(self):
        self.assertEqual("4e( 4g", cell("(4e 4g"))

    def test_articulation_stays_on_its_note(self):
        self.assertEqual("4CC 4C^", cell("4CC 4C^"))

    def test_stem_and_beam_belong_to_the_chord(self):
        self.assertEqual("8GGL 8GL", cell("8GGL 8G"))
        self.assertEqual("4c/ 4e/", cell("4c/ 4e"))


class SurveySignsTest(unittest.TestCase):
    """Sections 4.2-4.3: unpitched notes and signs that were dropped or reduced."""

    def test_doubled_signs(self):
        self.assertEqual("4cc\\^^", cell("4cc\\^^"))
        self.assertIn("::", cell("4E\\::"))

    def test_unpitched_notes(self):
        self.assertIn("R", cell("8ggRL/"))
        self.assertEqual("4ccR 4ggR", cell("4ccR 4ggR"))

    def test_bowing_harmonic_breath(self):
        self.assertIn("u", cell("4a/u"))
        self.assertIn("v", cell("4g/v"))
        self.assertIn("o", cell("4aa)\\o"))
        self.assertIn(",", cell("4dd\\,"))


class SurveyBasicKernTest(unittest.TestCase):
    """Section 4.5: basicKern kept only the first note of a chord with signs."""

    def test_every_chord_note(self):
        for src, want in (("4d] 4g", "4d 4g"), ("(4e 4g", "4e 4g"), ("4c/ 4e", "4c 4e"), ("8GGL 8G", "8GG 8G")):
            with self.subTest(chord=src):
                self.assertEqual(want, cell(src, kp.Encoding.basicKern))


class SurveyQuoteTest(unittest.TestCase):
    """Section 5: `"` read as a CSV quote truncated the document."""

    def test_quote_in_text_spine(self):
        out = clean('**kern\t**text\n*clefG2\t*\n4c\tO\n4d\t"u-\n4e\t-ber\n4f\tla\n=\t=\n*-\t*-\n')
        self.assertEqual("**kern\n*clefG2\n4c\n4d\n4e\n4f\n=\n*-\n", out)


if __name__ == "__main__":
    unittest.main()

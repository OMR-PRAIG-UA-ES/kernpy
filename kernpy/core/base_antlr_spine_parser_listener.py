from .generated.kernSpineParserListener import kernSpineParserListener
from .generated.kernSpineParser import kernSpineParser
from .tokens import BarToken, SimpleToken, TokenCategory, Subtoken, ChordToken, BoundingBox, \
    BoundingBoxToken, ClefToken, KeySignatureToken, TimeSignatureToken, MeterSymbolToken, BarToken, NoteRestToken, \
    KeyToken, InstrumentToken

from typing import List


class BaseANTLRSpineParserListener(kernSpineParserListener):
    def __init__(self):
        self.token = None

        self.first_chord_element = None
        self.chord_tokens = None
        self.duration_subtokens = []
        self.diatonic_pitch_and_octave_subtoken = None
        self.accidental_subtoken = None
        # self.decorations = {}  # in order to standardize the order of decorators, we map the different properties to their class names
        # We cannot order it using the class name because there are rules with subrules, such as ties, or articulations. We order it using the encoding itself
        self.decorations: List[Subtoken] = []
        self.in_chord = False
        # self.page_start_rows = [] # TODO
        self.measure_start_rows = []
        self.last_bounding_box = None

    def _add_decoration(self, new_decoration: Subtoken):
        """
        Private method for ensuring there are no duplicated decorations.

        It's like a set sorted data structure.

        Args:
            new_decoration (Subtoken): The new decoration to add.

        Returns (None):
            None
        """
        for i, existing_decoration in enumerate(self.decorations):
            if existing_decoration.encoding == new_decoration.encoding:
                # a doubled sign means something else: `^^` is a heavy accent, `::` an arpeggio across staves
                if new_decoration.encoding in self._DOUBLED:   # doubled once; a third one adds nothing
                    self.decorations[i] = Subtoken(new_decoration.encoding * 2, new_decoration.category)
                return
            if existing_decoration.encoding == new_decoration.encoding * 2:
                return
        self.decorations.append(new_decoration)

    #: Signs whose doubling is a sign of its own, so a repeated one is not a duplicate.
    _DOUBLED = {'^', ':'}

    def enterNote(self, ctx: kernSpineParser.NoteContext):
        # Each note of a chord has its own signs (`4d] 4g`: only the D is tied); the list used to be
        # shared by the whole chord, so every note got every other note's ties, slurs and articulations.
        self.decorations = []

    def enterRest(self, ctx: kernSpineParser.RestContext):
        self.decorations = []

    def enterStart(self, ctx: kernSpineParser.StartContext):
        self.token = None
        self.duration_subtokens = []
        self.diatonic_pitch_and_octave_subtoken = None
        self.accidental_subtoken = None
        # self.decorations = {}
        self.decorations = []

    # def process_decorations(self, ctx: ParserRuleContext):
    #     # in order to standardize the order of note decorators, we map the different properties to their class names
    #     decorations = {}
    #
    #     for child in ctx.getChildren():
    #         # all decorations have just a child
    #         if child.getChildCount() != 1:
    #             raise Exception('Only 1 decoration child expected, and found ' + child.getChildCount() + ', check '
    #                                                                                                      'the '
    #                                                                                                      'grammar')
    #         clazz = type(child.getChild(0))
    #         decoration_type = clazz.__name__
    #         if decoration_type in decorations:
    #             logging.warning(
    #                 f'The decoration {decoration_type} is duplicated')  # TODO Dar información de línea, columna - ¿lanzamos excepción? - hay algunas que sí pueden estar duplicadas? Barrados?
    #         decorations[decoration_type] = child.getText()
    #     for key in sorted(decorations.keys()):
    #         subtoken = Subtoken(decorations[key], TokenCategory.DECORATION)
    #         self.duration_subtoken.append(subtoken)

    def exitDuration(self, ctx: kernSpineParser.DurationContext):
        self.duration_subtokens = [Subtoken(ctx.modernDuration().getText(), TokenCategory.DURATION)]
        for i in range(len(ctx.augmentationDot())):
            self.duration_subtokens.append(Subtoken(".", TokenCategory.DURATION))  # TODO: Add a new TokenCategory for dots, inherit from DURATION.

        if ctx.graceNote():
            self.duration_subtokens.append(Subtoken(ctx.graceNote().getText(), TokenCategory.DURATION))  # TODO: Add a new TokenCategory for grace notes, inherit from DURATION.

        if ctx.appoggiatura():
            self.duration_subtokens.append(Subtoken(ctx.appoggiatura().getText(), TokenCategory.DURATION))  # TODO: Add a new TokenCategory for appoggiaturas, inherit from DURATION.

    def exitDiatonicPitchAndOctave(self, ctx: kernSpineParser.DiatonicPitchAndOctaveContext):
        self.diatonic_pitch_and_octave_subtoken = Subtoken(ctx.getText(), TokenCategory.PITCH)

    def exitNoteDecoration(self, ctx: kernSpineParser.NoteDecorationContext):
        # clazz = type(ctx.getChild(0))
        # decoration_type = clazz.__name__
        # if decoration_type in self.decorations:
        #    logging.warning(
        #        f'The decoration {decoration_type} is duplicated after reading {ctx.getText()}')  # TODO Dar información de línea, columna - ¿lanzamos excepción? - hay algunas que sí pueden estar duplicadas? Barrados?

        # self.decorations[decoration_type] = ctx.getText()
        # We cannot order it using the class name because there are rules with subrules, such as ties, or articulations. We order it using the encoding itself. NOT YET!
        decoration_encoding = ctx.getText()
        decoration_subtoken = Subtoken(decoration_encoding, TokenCategory.DECORATION)
        self._add_decoration(decoration_subtoken)

    def exitRestDecoration(self, ctx: kernSpineParser.NoteDecorationContext):
        # clazz = type(ctx.getChild(0))
        # decoration_type = clazz.__name__
        # if decoration_type in self.decorations:
        #    logging.warning(
        #        f'The decoration {decoration_type} is duplicated after reading {ctx.getText()}')  # TODO Dar información de línea, columna - ¿lanzamos excepción? - hay algunas que sí pueden estar duplicadas? Barrados?

        # self.decorations[decoration_type] = ctx.getText()
        # We cannot order it using the class name because there are rules with subrules, such as ties, or articulations. We order it using the encoding itself
        decoration = ctx.getText()
        if decoration != '/' and decoration != '\\':
            decoration_encoding = ctx.getText()
            decoration_subtoken = Subtoken(decoration_encoding, TokenCategory.DECORATION)
            self._add_decoration(decoration_subtoken)

    def addNoteRest(self, ctx, pitchduration_subtokens):
        # subtoken = Subtoken(self.decorations[key], TokenCategory.DECORATION)
        token = NoteRestToken(ctx.getText(), pitchduration_subtokens, self.decorations)
        if self.in_chord:
            self.chord_tokens.append(token)
        else:
            self.token = token

    def exitNote(self, ctx: kernSpineParser.NoteContext):
        pitch_duration_tokens = []
        for duration_subtoken in self.duration_subtokens:
            pitch_duration_tokens.append(duration_subtoken)
        pitch_duration_tokens.append(self.diatonic_pitch_and_octave_subtoken)
        # Humdrum does not fix where the accidental goes (`4c#`, `#4c`), so the rule may hold it anywhere.
        for alteration in ctx.alteration():
            pitch_duration_tokens.append(Subtoken(alteration.getText(), TokenCategory.ALTERATION))

        self.addNoteRest(ctx, pitch_duration_tokens)

    def exitRest(self, ctx: kernSpineParser.RestContext):
        pitch_duration_tokens = []
        for duration_subtoken in self.duration_subtokens:
            pitch_duration_tokens.append(duration_subtoken)
        pitch_duration_tokens.append(Subtoken('r', TokenCategory.REST))
        self.addNoteRest(ctx, pitch_duration_tokens)

    def enterChord(self, ctx: kernSpineParser.ChordContext):
        self.in_chord = True
        self.chord_tokens = []

    #: Signs that belong to the chord, not to one of its notes: the stem and the beams. Humdrum writes them
    #: on any note (often only the first), and every note of the chord carries them on export.
    _CHORD_SIGNS = set('/\\LJKk')

    def exitChord(self, ctx: kernSpineParser.ChordContext):
        self.in_chord = False
        comunes = []
        for nota in self.chord_tokens:
            for d in getattr(nota, 'decoration_subtokens', None) or []:
                if (d.encoding[:1] in self._CHORD_SIGNS and set(d.encoding[1:]) <= self._CHORD_SIGNS | {'<', '>'}
                        and all(c.encoding != d.encoding for c in comunes)):   # `L<`: a beam with its marker
                    comunes.append(d)
        for nota in self.chord_tokens:
            propias = getattr(nota, 'decoration_subtokens', None)
            if propias is None:
                continue
            for d in comunes:
                if all(p.encoding != d.encoding for p in propias):
                    propias.append(Subtoken(d.encoding, d.category))
        self.token = ChordToken(ctx.getText(), TokenCategory.CHORD, self.chord_tokens)

    def exitEmpty(self, ctx: kernSpineParser.EmptyContext):
        self.token = SimpleToken(ctx.getText(), TokenCategory.EMPTY)

    def exitNonVisualTandemInterpretation(self, ctx: kernSpineParser.NonVisualTandemInterpretationContext):
        # Keep child-specific tokens (for example InstrumentToken) if already created.
        if self.token is None:
            self.token = SimpleToken(ctx.getText(), TokenCategory.OTHER)

    def exitVisualTandemInterpretation(self, ctx: kernSpineParser.VisualTandemInterpretationContext):
        self.token = SimpleToken(ctx.getText(), TokenCategory.ENGRAVED_SYMBOLS)

    def exitOtherContextual(self, ctx: kernSpineParser.ContextualContext):
        self.token = SimpleToken(ctx.getText(), TokenCategory.OTHER_CONTEXTUAL)

    def exitClef(self, ctx: kernSpineParser.ClefContext):
        self.token = ClefToken(ctx.getText())

    def exitKeySignature(self, ctx: kernSpineParser.KeySignatureContext):
        self.token = KeySignatureToken(ctx.getText())

    def exitKeyCancel(self, ctx: kernSpineParser.KeyCancelContext):
        self.token = KeySignatureToken(ctx.getText())

    def exitKey(self, ctx: kernSpineParser.KeyContext):
        self.token = KeyToken(ctx.getText())

    def exitTimeSignature(self, ctx: kernSpineParser.TimeSignatureContext):
        self.token = TimeSignatureToken(ctx.getText())

    def exitMeterSymbol(self, ctx: kernSpineParser.MeterSymbolContext):
        self.token = MeterSymbolToken(ctx.getText())

    def exitStructural(self, ctx: kernSpineParser.StructuralContext):
        self.token = SimpleToken(ctx.getText(), TokenCategory.STRUCTURAL)

    def exitXywh(self, ctx: kernSpineParser.XywhContext):
        self.last_bounding_box = BoundingBox(int(ctx.x().getText()), int(ctx.y().getText()), int(ctx.w().getText()),
                                             int(ctx.h().getText()))

    def exitBoundingBox(self, ctx: kernSpineParser.BoundingBoxContext):
        page = ctx.pageNumber().getText()
        bbox = BoundingBox(int(ctx.xywh().x().getText()), int(ctx.xywh().y().getText()), int(ctx.xywh().w().getText()),
                           int(ctx.xywh().h().getText()))
        self.token = BoundingBoxToken(ctx.getText(), page, bbox)

    def exitInstrument(self, ctx: kernSpineParser.InstrumentContext):
        self.token = InstrumentToken(ctx.getText())

    def exitInstrumentTitle(self, ctx: kernSpineParser.InstrumentTitleContext):
        self.token = InstrumentToken(ctx.getText())


    def exitBarline(self, ctx: kernSpineParser.BarlineContext):
        txt_without_number = ''
        if ctx.EQUAL(0) and ctx.EQUAL(1):
            txt_without_number = '=='
        elif ctx.EQUAL(0):
            txt_without_number = '='
        if ctx.barLineType():
            txt_without_number += ctx.barLineType().getText()
        if ctx.fermata():
            txt_without_number += ctx.fermata().getText()

        # correct wrong encodings
        if txt_without_number == ':!:':
            txt_without_number = ':|!|:'
        elif txt_without_number == ':|!|:':
            txt_without_number = ':|!|:'

        # `=-` is an invisible barline: a property of the barline, kept in its encoding. It used to set
        # `hidden`, which the exporter reads as "leave this cell out", so the whole row vanished.
        if "-" in ctx.getText():
            txt_without_number += "-"
        self.token = BarToken(txt_without_number)


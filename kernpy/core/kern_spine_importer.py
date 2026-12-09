from __future__ import annotations

import re
from typing import List

from antlr4 import InputStream, CommonTokenStream, ParseTreeWalker, BailErrorStrategy, \
    PredictionMode
from typing import Optional

from .base_antlr_importer import BaseANTLRListenerImporter
from .base_antlr_spine_parser_listener import BaseANTLRSpineParserListener
from .error_listener import ErrorListener
from .generated.kernSpineLexer import kernSpineLexer
from .generated.kernSpineParser import kernSpineParser
from .spine_importer import SpineImporter
from .tokens import SimpleToken, TokenCategory, Subtoken, ChordToken, BoundingBox, \
    BoundingBoxToken, ClefToken, KeySignatureToken, TimeSignatureToken, MeterSymbolToken, BarToken, NoteRestToken, \
    KeyToken, InstrumentToken


class KernSpineListener(BaseANTLRSpineParserListener):

    def __init__(self):
        super().__init__()

class KernListenerImporter(BaseANTLRListenerImporter):

    def createListener(self):
        return KernSpineListener()

    def createLexer(self, charStream):
        return kernSpineLexer(charStream)

    def createParser(self, tokenStream):
        return kernSpineParser(tokenStream)

    def startRule(self):
        return self.parser.start()


class KernSpineImporter(SpineImporter):
    def __init__(self, verbose: Optional[bool] = False):
        """
        KernSpineImporter constructor.

        Args:
            verbose (Optional[bool]): Level of verbosity for error messages.
        """
        super().__init__(verbose=verbose)

    def import_listener(self) -> BaseANTLRSpineParserListener:
        return KernSpineListener()

    def import_token(self, encoding: str):
        self._raise_error_if_wrong_input(encoding)
        self.error_listener.errors = []

        tree = self._parse(encoding, kernSpineLexer, kernSpineParser, 'start')
        if self.error_listener.getNumberErrorsFound() > 0 and encoding.startswith('=') and encoding.endswith('-') \
                and len(encoding) > 2:
            # `-` (invisible) after a barline type the grammar does not combine it with (`=:|!-`)
            sin = self.import_token(encoding[:-1])
            if isinstance(sin, BarToken):
                return BarToken(sin.encoding + '-')
        if self.error_listener.getNumberErrorsFound() > 0:
            otra = self._other_interpretation(encoding)
            if otra is not None:
                return otra
            raise ValueError(str(self.error_listener).strip())
        walker = ParseTreeWalker()
        listener = KernSpineListener()
        walker.walk(listener, tree)
        return listener.token

    #: A tandem interpretation the grammar does not model: `*` and a name (`*tacet`, `*15ma`, `*X15ba`,
    #: `*Xbrackettup`), possibly with an argument in brackets or after a colon. Humdrum allows any
    #: interpretation, so these are kept as they are, not reported as errors.
    _OTHER_INTERPRETATION = re.compile(r'^\*(?!\*)[A-Za-z0-9_+#.\-]+(?:[:(\[].*)?$')

    @classmethod
    def _other_interpretation(cls, encoding: str):
        """The token to keep for a tandem interpretation the grammar cannot read whole, or None.

        A section label (`*>` and any text, `*>1, 3`) is kept whole too."""
        if encoding.startswith('*>') or cls._OTHER_INTERPRETATION.match(encoding):
            return SimpleToken(encoding, TokenCategory.OTHER)
        if re.match(r'^={3,}', encoding):   # `===`, `====`: found in corpora, kept as written
            return BarToken(encoding)
        return None

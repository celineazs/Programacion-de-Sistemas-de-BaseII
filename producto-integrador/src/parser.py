import os
import sys
from typing import List

# Añadir la raíz del proyecto al path
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import antlr4
from grammar.generated.ExcelLexer import ExcelLexer as ANTLRExcelLexer
from grammar.generated.ExcelParser import ExcelParser as ANTLRExcelParser
from errors import ParserErrorListener

class Parser:
    def __init__(self, fuente: str) -> None:
        self.fuente:  str       = fuente
        self.errores: List[str] = []
        self._tree              = None   # parse tree de ANTLR

    def parse(self) -> bool:
        """Ejecuta el análisis sintáctico.
        Retorna True si la expresión es sintácticamente válida."""
        # Pipeline ANTLR
        input_stream  = antlr4.InputStream(self.fuente)
        lexer         = ANTLRExcelLexer(input_stream)
        lexer.removeErrorListeners()
        stream        = antlr4.CommonTokenStream(lexer)
        antlr_parser  = ANTLRExcelParser(stream)

        # Listener de errores personalizado
        error_listener = ParserErrorListener()
        antlr_parser.removeErrorListeners()
        antlr_parser.addErrorListener(error_listener)

        # Parsear desde la regla de inicio
        self._tree   = antlr_parser.programa()
        self.errores = error_listener.errores
        return len(self.errores) == 0

    def get_tree(self):
        """Retorna el árbol de parse de ANTLR (para fases posteriores)."""
        return self._tree

    def print_tree(self, parser_ref) -> None:
        """Imprime el árbol de parse en formato LISP-like de ANTLR."""
        if self._tree is not None:
            print(f"  Árbol: {self._tree.toStringTree(recog=parser_ref)}")

    def print_errores(self) -> None:
        """Imprime los errores sintácticos detectados."""
        for err in self.errores:
            print(f"  {err}")

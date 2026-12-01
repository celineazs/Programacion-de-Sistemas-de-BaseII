
# Contiene el listener de errores que ANTLR4 invoca cuando encuentra un símbolo no reconocido

from typing import List

from antlr4.error.ErrorListener import ErrorListener


class LexerErrorListener(ErrorListener):
    
    #  Intercepta los errores léxicos de ANTLR4 sin detener el análisis.

    def __init__(self) -> None:
        super().__init__()
        self.errores: List[str] = []

    # Metodo que es invocado por ANTLR4 cuando encuentra un error léxico
    def syntaxError(self, recognizer, offendingSymbol,
                    line: int, column: int, msg: str, e) -> None:
        self.errores.append(
            f"Error léxico — línea {line}, columna {column + 1}: {msg}"
        )

class ParserErrorListener(ErrorListener):
    """Intercepta errores sintácticos de ANTLR4 sin detener el análisis."""

    def __init__(self) -> None:
        super().__init__()
        self.errores: List[str] = []

    def syntaxError(self, recognizer, offendingSymbol,
                    line: int, column: int, msg: str, e) -> None:
        simbolo = offendingSymbol.text if offendingSymbol else '?'
        self.errores.append(
            f"Error sintáctico — línea {line}, columna {column + 1}: "
            f"símbolo inesperado '{simbolo}'"
        )


def formatear_error_semantico(linea: int, columna: int, mensaje: str) -> str:
    """Formatea un error semántico con el mismo estándar que léxico y sintáctico."""
    return f"Error semántico — línea {linea}, columna {columna}: {mensaje}"


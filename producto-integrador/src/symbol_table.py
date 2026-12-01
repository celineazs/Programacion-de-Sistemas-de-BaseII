from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple


# Límite máximo de celdas al expandir un CELL_RANGE a parámetros individuales
MAX_RANGE_CELLS: int = 25

_CELL_PATTERN = re.compile(r'^\$?([A-Z]+)\$?([0-9]+)$')


class SemanticType(Enum):
    """Sistema de tipos semánticos de ExcelToJava y su mapeo a tipos Java."""

    INT     = "int"
    DOUBLE  = "double"
    BOOLEAN = "boolean"
    STRING  = "String"
    RANGE   = "range"
    ERROR   = "error"

    def es_numerico(self) -> bool:
        return self in (SemanticType.INT, SemanticType.DOUBLE)

    def to_java_type(self) -> str:
        return self.value

    @staticmethod
    def unificar_numerico(t1: SemanticType, t2: SemanticType) -> SemanticType:
        """Promoción numérica estándar: int + double -> double; int + int -> int."""
        if SemanticType.ERROR in (t1, t2):
            return SemanticType.ERROR
        if SemanticType.DOUBLE in (t1, t2):
            return SemanticType.DOUBLE
        return SemanticType.INT

    @staticmethod
    def unificar_tipos(t1: SemanticType, t2: SemanticType) -> Optional[SemanticType]:
        """Unifica dos tipos compatibles (ej. ramas de SI). Retorna None si son incompatibles."""
        if SemanticType.ERROR in (t1, t2):
            return SemanticType.ERROR
        if t1 == t2:
            return t1
        if t1.es_numerico() and t2.es_numerico():
            return SemanticType.DOUBLE
        return None


@dataclass
class SymbolEntry:
    """Entrada individual de la Tabla de Símbolos (parámetro del método Java)."""

    nombre:    str
    tipo:      SemanticType
    categoria: str   # 'CELL_REF', 'CELL_RANGE_ITEM', 'IDENTIFIER'
    linea:     int
    columna:   int


@dataclass(frozen=True)
class FunctionSpec:
    """Especificación semántica de una función Excel soportada."""

    nombre:        str
    min_args:      int
    max_args:      Optional[int]  # None = sin límite superior
    acepta_rangos: bool
    descripcion:   str


# Catálogo de las 15 funciones reconocidas en ExcelLexer.g4
FUNCTION_SPECS: Dict[str, FunctionSpec] = {
    'SUMA':       FunctionSpec('SUMA',       1, None, True,  'Suma de uno o más valores/rangos'),
    'PROMEDIO':   FunctionSpec('PROMEDIO',   1, None, True,  'Promedio aritmético de valores/rangos'),
    'MAX':        FunctionSpec('MAX',        1, None, True,  'Valor máximo de valores/rangos'),
    'MIN':        FunctionSpec('MIN',        1, None, True,  'Valor mínimo de valores/rangos'),
    'CONTAR':     FunctionSpec('CONTAR',     1, None, True,  'Cantidad de elementos numéricos/celdas'),
    'CONCATENAR': FunctionSpec('CONCATENAR', 1, None, False, 'Concatenación de cadenas de texto'),
    'POTENCIA':   FunctionSpec('POTENCIA',   2, 2,    False, 'Potencia Math.pow(base, exponente)'),
    'RAIZ':       FunctionSpec('RAIZ',       1, 1,    False, 'Raíz cuadrada Math.sqrt(x)'),
    'ABS':        FunctionSpec('ABS',        1, 1,    False, 'Valor absoluto Math.abs(x)'),
    'REDONDEAR':  FunctionSpec('REDONDEAR',  2, 2,    False, 'Redondeo a N decimales'),
    'ENTERO':     FunctionSpec('ENTERO',     1, 1,    False, 'Parte entera inferior (int) Math.floor(x)'),
    'SI':         FunctionSpec('SI',         3, 3,    False, 'Condicional ternario (cond) ? v1 : v2'),
    'Y':          FunctionSpec('Y',          2, None, False, 'Conjunción lógica &&'),
    'O':          FunctionSpec('O',          2, None, False, 'Disyunción lógica ||'),
    'NO':         FunctionSpec('NO',         1, 1,    False, 'Negación lógica !'),
}


def columna_a_numero(col: str) -> int:
    """Convierte letras de columna Excel (A=1, B=2, ..., Z=26, AA=27) a entero."""
    resultado = 0
    for ch in col:
        resultado = resultado * 26 + (ord(ch) - ord('A') + 1)
    return resultado


def numero_a_columna(n: int) -> str:
    """Convierte un índice de columna Excel (1-based) a letras (1->A, 27->AA)."""
    letras: List[str] = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letras.append(chr(ord('A') + rem))
    return ''.join(reversed(letras))


def parsear_celda(texto: str) -> Tuple[str, int, str]:
    """Valida y normaliza una referencia a celda (ej. '$A$1' -> ('A', 1, 'A1'))."""
    match = _CELL_PATTERN.match(texto)
    if not match:
        raise ValueError(f"referencia de celda inválida '{texto}'")
    col_str, fila_str = match.group(1), match.group(2)
    fila = int(fila_str)
    if fila < 1:
        raise ValueError(
            f"referencia de celda inválida '{texto}' (el número de fila debe ser mayor o igual a 1)"
        )
    return col_str, fila, f"{col_str}{fila}"


def expandir_rango(rango_texto: str, max_celdas: int = MAX_RANGE_CELLS) -> List[str]:
    """Valida coherencia y límite de un rango Excel, retornando la lista de celdas normalizadas."""
    partes = rango_texto.split(':')
    if len(partes) != 2:
        raise ValueError(f"formato de rango inválido '{rango_texto}'")

    col_ini_str, fila_ini, _ = parsear_celda(partes[0])
    col_fin_str, fila_fin, _ = parsear_celda(partes[1])

    col_ini = columna_a_numero(col_ini_str)
    col_fin = columna_a_numero(col_fin_str)

    if col_ini > col_fin or fila_ini > fila_fin:
        raise ValueError(
            f"rango invertido '{rango_texto}' "
            f"(la celda inicial debe preceder o ser igual a la celda final)"
        )

    total = (col_fin - col_ini + 1) * (fila_fin - fila_ini + 1)
    if total > max_celdas:
        raise ValueError(
            f"rango '{rango_texto}' contiene {total} celdas y excede el límite máximo "
            f"de {max_celdas} celdas para expansión"
        )

    celdas: List[str] = []
    for c in range(col_ini, col_fin + 1):
        col_nombre = numero_a_columna(c)
        for r in range(fila_ini, fila_fin + 1):
            celdas.append(f"{col_nombre}{r}")
    return celdas


class SymbolTable:
    """Tabla de Símbolos que registra variables/celdas únicas en orden de aparición."""

    def __init__(self) -> None:
        self._simbolos: Dict[str, SymbolEntry] = {}

    def registrar(
        self,
        nombre: str,
        tipo: SemanticType,
        categoria: str,
        linea: int,
        columna: int,
    ) -> SymbolEntry:
        """Registra un símbolo si no existe aún; preserva el orden de primera aparición."""
        if nombre not in self._simbolos:
            self._simbolos[nombre] = SymbolEntry(
                nombre=nombre,
                tipo=tipo,
                categoria=categoria,
                linea=linea,
                columna=columna,
            )
        return self._simbolos[nombre]

    def obtener(self, nombre: str) -> Optional[SymbolEntry]:
        return self._simbolos.get(nombre)

    def listar(self) -> List[SymbolEntry]:
        return list(self._simbolos.values())

    def generar_parametros_java(self) -> str:
        """Genera la lista de parámetros para la firma del método Java."""
        return ", ".join(
            f"{entry.tipo.to_java_type()} {entry.nombre}"
            for entry in self._simbolos.values()
        )

    def print_table(self) -> None:
        """Imprime el contenido de la tabla de símbolos en consola."""
        entradas = self.listar()
        if not entradas:
            print("  Tabla de símbolos : (sin parámetros)")
            return

        print(f"  Tabla de símbolos : {len(entradas)} parámetro(s)")
        for entry in entradas:
            print(
                f"    - {entry.nombre:<6} : {entry.tipo.to_java_type():<7} "
                f"({entry.categoria}, línea={entry.linea}, col={entry.columna})"
            )

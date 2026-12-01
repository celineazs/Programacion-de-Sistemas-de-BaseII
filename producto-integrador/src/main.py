
from __future__ import annotations

import io
import os
import sys

# Forzar UTF-8 en stdout para que los caracteres especiales se muestren correctamente
if isinstance(sys.stdout, io.TextIOWrapper) and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# Añadir src/ al path para poder importar Lexer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer
from grammar.generated.ExcelParser import ExcelParser as ANTLRExcelParser




def analizar_linea(numero: int, expresion: str) -> None:
    # Analiza una sola expresión: Fase Léxica, Sintáctica y Semántica + Java.
    expresion = expresion.strip()

    # Ignorar líneas vacías y comentarios
    if not expresion or expresion.startswith('#'):
        return

    print(f"\n  Línea {numero:>2}: {expresion}")
    
    # ── Fase 1: Análisis Léxico ──────────────────────────
    lexer  = Lexer(expresion)
    lexer.scan_tokens()
    lexer.print_tokens()

    # ── Fase 2: Análisis Sintáctico ──────────────────────
    parser = Parser(expresion)
    valido = parser.parse()

    if valido:
        print("  Sintaxis: válida")
        parser.print_tree(ANTLRExcelParser)
    else:
        print("  Sintaxis: errores")
        parser.print_errores()

    # ── Fase 3: Análisis Semántico y Traducción Java ─────
    if lexer.errores or not valido:
        print("  Semántica: omitida (existen errores en fases anteriores)")
        return

    semantico = SemanticAnalyzer(parser.get_tree())
    sem_valido = semantico.analizar()

    if sem_valido:
        print("  Semántica: válida")
        semantico.print_symbol_table()
        semantico.print_java_code()
    else:
        print("  Semántica: errores")
        semantico.print_errores()


def analizar_archivo(ruta: str) -> None:
    nombre = os.path.basename(ruta)
    print(f"============================================================")
    print(f"  Archivo : {nombre}")
    print(f"============================================================")

    try:
        with open(ruta, encoding='utf-8') as f:
            lineas = f.readlines()
    except FileNotFoundError:
        print(f" Archivo no encontrado: {ruta}")
        return

    procesadas = 0
    for i, linea in enumerate(lineas, start=1):
        if linea.strip() and not linea.strip().startswith('#'):
            analizar_linea(i, linea)
            procesadas += 1

    print(f"\n  Expresiones analizadas : {procesadas}")


def main() -> None:
    print(f"\n============================================================")
    print("    Analizador Léxico, Sintáctico y Semántico — ExcelToJava")
    print("    Fórmulas Excel → código Java")
    print(f"============================================================")

    # Si se pasa una ruta por línea de comandos, analizar únicamente ese archivo
    if len(sys.argv) > 1:
        for ruta_arg in sys.argv[1:]:
            analizar_archivo(os.path.abspath(ruta_arg))
        print(f"\n============================================================")
        print("    Análisis léxico, sintáctico y semántico completado.")
        print(f"============================================================")
        return

    # Raíz del proyecto = un nivel arriba de src/
    raiz     = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    test_dir = os.path.join(raiz, 'tests')

    for categoria in ('valid', 'invalid'):
        carpeta = os.path.join(test_dir, categoria)

        if not os.path.isdir(carpeta):
            print(f"\n Carpeta no encontrada: {carpeta}")
            continue

        archivos = sorted(f for f in os.listdir(carpeta) if f.endswith('.txt'))

        if not archivos:
            print(f"\n  No se encontraron archivos .txt en: {carpeta}")
            continue

        print(f"\n============================================================")
        print(f"    Categoría: {categoria.upper()}")
        print(f"============================================================")

        for archivo in archivos:
            analizar_archivo(os.path.join(carpeta, archivo))

    print(f"\n============================================================")
    print("    Análisis léxico, sintáctico y semántico completado.")
    print(f"============================================================")


if __name__ == "__main__":
    main()

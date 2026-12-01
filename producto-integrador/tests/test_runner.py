from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tempfile

# Forzar UTF-8 en stdout en consolas Windows
if isinstance(sys.stdout, io.TextIOWrapper) and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC_DIR  = os.path.join(ROOT_DIR, 'src')
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, ROOT_DIR)

from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer


def leer_expresiones(ruta: str) -> list[tuple[int, str]]:
    expresiones: list[tuple[int, str]] = []
    with open(ruta, encoding='utf-8') as f:
        for num, linea in enumerate(f, start=1):
            texto = linea.strip()
            if texto and not texto.startswith('#'):
                expresiones.append((num, texto))
    return expresiones


def evaluar_expresion(expr: str) -> tuple[str, list[str], str]:
    """Ejecuta el pipeline completo y retorna (fase_resultado, errores, codigo_java)."""
    lex = Lexer(expr)
    lex.scan_tokens()
    if lex.errores:
        return 'LEXER_ERROR', lex.errores, ''

    par = Parser(expr)
    if not par.parse():
        return 'PARSER_ERROR', par.errores, ''

    sem = SemanticAnalyzer(par.get_tree())
    if not sem.analizar():
        return 'SEMANTIC_ERROR', sem.errores, ''

    return 'OK', [], sem.get_java_code()


def verificar_compilacion_java(metodos: list[tuple[str, str]]) -> tuple[bool, str]:
    """Si javac está disponible, compila todos los métodos Java generados en una clase temporal."""
    javac = shutil.which('javac')
    if not javac:
        return True, 'javac no disponible (verificación omitida)'

    bloques: list[str] = []
    for idx, (expr, codigo) in enumerate(metodos, start=1):
        renombrado = codigo.replace('calcular(', f'calcular_{idx}(', 1)
        cuerpo = '\n'.join(f'    {linea}' for linea in renombrado.splitlines())
        bloques.append(f'    // Fórmula {idx}: {expr}\n{cuerpo}')

    fuente_java = (
        'public class ExcelToJavaTestSuite {\n\n'
        + '\n\n'.join(bloques)
        + '\n}\n'
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        ruta_java = os.path.join(tmpdir, 'ExcelToJavaTestSuite.java')
        with open(ruta_java, 'w', encoding='utf-8') as f:
            f.write(fuente_java)

        proc = subprocess.run([javac, ruta_java], capture_output=True, text=True)
        if proc.returncode == 0:
            return True, f'{len(metodos)} métodos compilados con javac sin errores'
        return False, proc.stderr.strip() or 'Error de compilación en javac'


def main() -> int:
    print('=' * 66)
    print('  Suite de Pruebas Automatizadas — ExcelToJava')
    print('=' * 66)

    total_ok = 0
    total_fail = 0
    metodos_generados: list[tuple[str, str]] = []

    # 1. Pruebas válidas (tests/valid y examples)
    for carpeta_rel in (os.path.join('tests', 'valid'), 'examples'):
        carpeta = os.path.join(ROOT_DIR, carpeta_rel)
        if not os.path.isdir(carpeta):
            continue
        print(f'\n[VÁLIDOS] {carpeta_rel}/')
        for archivo in sorted(f for f in os.listdir(carpeta) if f.endswith('.txt')):
            ruta = os.path.join(carpeta, archivo)
            exps = leer_expresiones(ruta)
            fallos_archivo = 0
            for num, expr in exps:
                estado, errores, java_code = evaluar_expresion(expr)
                if estado == 'OK' and java_code:
                    total_ok += 1
                    metodos_generados.append((expr, java_code))
                else:
                    total_fail += 1
                    fallos_archivo += 1
                    print(f'  [FALLO] {archivo}:{num} -> {expr} | {estado}: {errores}')
            if fallos_archivo == 0:
                print(f'  [PASS]  {archivo:<26} ({len(exps)} expresiones válidas -> Java OK)')

    # 2. Pruebas inválidas (tests/invalid) — cada archivo debe fallar en la fase esperada
    fases_esperadas = {
        'errores01.txt':          'LEXER_ERROR',
        'errores02.txt':          'LEXER_ERROR',
        'errores_sintacticos.txt': 'PARSER_ERROR',
        'errores_semanticos.txt': 'SEMANTIC_ERROR',
        'errores_tipos.txt':      'SEMANTIC_ERROR',
    }
    inv_dir = os.path.join(ROOT_DIR, 'tests', 'invalid')
    print('\n[INVÁLIDOS] tests/invalid/')
    for archivo in sorted(f for f in os.listdir(inv_dir) if f.endswith('.txt')):
        ruta = os.path.join(inv_dir, archivo)
        esperado = fases_esperadas.get(archivo)
        exps = leer_expresiones(ruta)
        fallos_archivo = 0
        for num, expr in exps:
            estado, errores, _ = evaluar_expresion(expr)
            cumple = (estado == esperado) if esperado else (estado != 'OK')
            if cumple and errores:
                total_ok += 1
            else:
                total_fail += 1
                fallos_archivo += 1
                print(f'  [FALLO] {archivo}:{num} -> {expr} | esperado={esperado}, obtenido={estado}')
        if fallos_archivo == 0:
            etiqueta = esperado or 'ERROR'
            print(f'  [PASS]  {archivo:<26} ({len(exps)} errores detectados en {etiqueta})')

    # 3. Verificación con compilador Java real (javac)
    print('\n[COMPILACIÓN JAVA]')
    java_ok, java_msg = verificar_compilacion_java(metodos_generados)
    print(f'  [{"PASS" if java_ok else "FALLO"}] {java_msg}')
    if not java_ok:
        total_fail += 1

    print('\n' + '=' * 66)
    print(f'  Resumen: {total_ok} pruebas aprobadas, {total_fail} fallidas')
    print('=' * 66)
    return 0 if total_fail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())

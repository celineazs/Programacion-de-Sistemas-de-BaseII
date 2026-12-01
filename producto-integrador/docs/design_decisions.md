# Decisiones de Diseño — Compilador ExcelToJava

Este documento resume las principales decisiones técnicas tomadas durante el diseño e implementación de las fases de análisis sintáctico, análisis semántico y generación de código Java en **ExcelToJava**.

---

## 1. Elección de ANTLR4 (ALL(*)) frente a un parser LL(1) manual o shift-reduce

- **Decisión**: Utilizar **ANTLR4** con gramáticas separadas (`ExcelLexer.g4` y `ExcelParser.g4`) y generación en Python (`-Dlanguage=Python3 -no-listener -visitor`).
- **Justificación**:
  - La fase léxica del semestre anterior ya estaba construida en ANTLR4; mantener la misma herramienta conserva una sola definición de vocabulario (`tokenVocab = ExcelLexer`) sin duplicar tablas de tokens.
  - ANTLR4 soporta recursión directa izquierda con resolución de precedencia por orden de alternativas (`RELOP < ADDOP < MULOP < POWOP`), lo que evita reescribir manualmente múltiples niveles de reglas auxiliares y produce árboles limpios.
  - Incluye recuperación de errores sintácticos (*inline* y *sync*) con número de línea y columna precisos.

---

## 2. Separación del token `OPERATOR` en 4 subcategorías de precedencia

- **Decisión**: Reemplazar el token único `OPERATOR` por cuatro tokens diferenciados: `RELOP`, `ADDOP`, `MULOP` y `POWOP`.
- **Justificación**:
  - Permite expresar la jerarquía matemática directamente en `ExcelParser.g4` sin ambigüedades: `^` tiene mayor prioridad que `*` y `/`, estos a su vez sobre `+` y `-`, y finalmente los operadores relacionales (`<`, `>`, `<=`, `>=`, `<>`, `=`).
  - Hace que el árbol sintáctico distinga explícitamente cada operación mediante etiquetas (`#exprRelop`, `#exprAdd`, `#exprMul`, `#exprPow`).

---

## 3. Patrón Visitor en lugar de Listener (`-no-listener -visitor`)

- **Decisión**: Eliminar `ExcelParserListener.py` y trabajar exclusivamente con `ExcelParserVisitor.py` heredado por `ExcelSemanticVisitor`.
- **Justificación**:
  - Un *Listener* recorre el árbol de forma automática con métodos `void`, lo que obliga a mantener pilas externas para pasar tipos y fragmentos de código entre nodos.
  - El patrón *Visitor* permite devolver un valor estructurado (`ExprResult(tipo, codigo_java, ...)`) desde cada nodo hijo hacia su padre (atributos sintetizados), controlando explícitamente la validación y traducción de cada construcción.

---

## 4. Estrategia para la expansión de rangos (`CELL_RANGE`)

- **Decisión**: Expandir rangos de celdas a parámetros individuales del método Java (`SUMA(A1:A3)` → `double A1, double A2, double A3`), normalizando referencias absolutas (`$A$1` → `A1`) y aplicando un límite configurable `MAX_RANGE_CELLS = 25`.
- **Justificación**:
  - Cumple directamente con el formato objetivo del traductor (métodos legibles donde cada celda del rango es un parámetro explícito).
  - Evita firmas inmanejables en rangos masivos (como `A1:Z100` con 2,600 celdas) reportando un error semántico claro antes de generar código.
  - Valida coherencia geométrica: rechaza rangos invertidos (`B5:A1`) y filas menores a 1 (`A0:A3`).

---

## 5. Inferencia de tipos y firma del método Java

- **Decisión**: Inferir dinámicamente el tipo de retorno (`double`, `int`, `boolean`, `String`) a partir del análisis semántico del árbol y generar los parámetros desde la Tabla de Símbolos sin duplicados y en orden de aparición.
- **Justificación**:
  - En Excel una fórmula es una expresión aislada, pero Java exige que toda expresión ejecutable viva dentro de un método. La regla raíz `programa` envuelve la expresión traducida en `public <tipo> calcular(<parametros>) { return <cuerpo>; }`.
  - La división entre literales enteros se promueve explícitamente a punto flotante (`(double) a / b`) para preservar la semántica matemática de Excel frente a la división entera de Java.
  - La comparación de cadenas con `=` y `<>` se traduce a `.equals(...)` y `!.equals(...)` en lugar de `==` / `!=`, evitando errores comunes en Java.

---

## 6. Separación de responsabilidades por módulo

- `src/lexer.py` y `src/tokens.py`: tokenización y detección de identificadores inválidos pegados a números (`123abc`).
- `src/parser.py`: construcción del Parse Tree y captura de errores sintácticos.
- `src/symbol_table.py`: sistema de tipos (`SemanticType`), tabla de símbolos, catálogo de las 15 funciones y expansor de rangos.
- `src/semantic.py`: recorrido Visitor, validaciones semánticas y ensamblaje del método Java.
- `src/errors.py`: formato homogéneo de errores con fase, línea y columna en todo el pipeline.

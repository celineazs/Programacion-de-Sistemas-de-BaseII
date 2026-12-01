# ExcelToJava — Compilador Completo (Léxico, Sintáctico, Semántico y Traducción a Java)

Compilador educativo en Python + ANTLR4 que traduce fórmulas matemáticas, lógicas y de texto de Microsoft Excel a métodos Java compilables (`public <tipo> calcular(...)`).

---

## Información del Curso

| Campo       | Detalle                                                            |
| ----------- | ------------------------------------------------------------------ |
| Materia     | Programación de Sistemas de Base 2                                 |
| Institución | Universidad Autónoma de Tamaulipas. Facultad de Ingeniería Tampico |
| Semestre    | 9°N (2026-2)                                                       |
| Profesor    | Muñoz Quintero Dante Adolfo                                        |

## Integrantes del Equipo (Equipo 4)

| Nombre                         | Matrícula  | Rol Principal                              |
| ------------------------------ | ---------- | ------------------------------------------ |
| Díaz Villarreal Celine Michelle| 2223339025 | Gramática ANTLR4 y Análisis Sintáctico     |
| Martínez Acuña Brandon         | 2223330174 | Análisis Semántico, Visitor y Traducción   |
| Ibarra Loredo Juan Jesús       | 2223330167 | Tabla de Símbolos, Rangos y Validaciones   |
| Cabrera Reyes Carlos Alberto   | 2223330142 | Integración, Manejo de Errores y Pruebas   |

---

## Descripción del Lenguaje

**ExcelToJava** toma expresiones escritas con la sintaxis de funciones de Microsoft Excel (operadores aritméticos y relacionales, referencias relativas y absolutas como `A1` o `$A$1:$C$3`, literales y 15 funciones integradas) y genera como salida un método Java equivalente con firma tipada y parámetros deducidos automáticamente.

**Ejemplo:**

Entrada Excel:
```text
SI(A1<>10, SUMA(B1:B5), 0)
```

Salida Java generada:
```java
public double calcular(double A1, double B1, double B2, double B3, double B4, double B5) {
    return (A1 != 10) ? (B1 + B2 + B3 + B4 + B5) : 0;
}
```

---

## Fases del Compilador

1. **Análisis Léxico** (`ExcelLexer.g4` + `src/lexer.py`) — Tokenización en 17 categorías y detección de errores léxicos.
2. **Análisis Sintáctico** (`ExcelParser.g4` + `src/parser.py`) — Parser LL(\*) en ANTLR4 con precedencia implícita (`RELOP < ADDOP < MULOP < POWOP`) y construcción del Parse Tree.
3. **Análisis Semántico** (`src/symbol_table.py` + `src/semantic.py`) — Recorrido con `ExcelParserVisitor` (generado con `-no-listener -visitor`), Tabla de Símbolos, validación de tipos, aridad de las 15 funciones, no-asociatividad relacional, división entre cero y validación/expansión de rangos.
4. **Generación de Código Java** (`SemanticAnalyzer` en `src/semantic.py`) — Ensamblado del método `public <tipo> calcular(<parámetros>)` verificado directamente con `javac`.

---

## Tokens Reconocidos

| Token      | Descripción                          | Ejemplo              |
| ---------- | ------------------------------------ | -------------------- |
| FUNCTION   | Función Excel reconocida (15)        | `SUMA`, `SI`, `RAIZ` |
| CELL_RANGE | Rango de celdas                      | `A1:B5`, `$A$1:$C$3` |
| CELL_REF   | Referencia a celda individual        | `A1`, `$B$2`         |
| FLOAT      | Número de punto flotante             | `3.14`               |
| INTEGER    | Número entero                        | `42`                 |
| STRING     | Cadena de texto entre comillas       | `"Hola"`             |
| IDENTIFIER | Identificador genérico               | `subtotal`, `tasa`   |
| ADDOP      | Suma y resta                         | `+`, `-`             |
| MULOP      | Multiplicación y división            | `*`, `/`             |
| POWOP      | Potencia                             | `^`                  |
| RELOP      | Operador relacional                  | `<`, `>`, `<>`, `=`  |
| LPAREN     | Paréntesis de apertura               | `(`                  |
| RPAREN     | Paréntesis de cierre                 | `)`                  |
| COMMA      | Coma (separador de argumentos)       | `,`                  |
| SEMICOLON  | Punto y coma (separador alternativo) | `;`                  |
| EOF        | Fin de entrada                       | —                    |
| ERROR      | Símbolo desconocido (error léxico)   | `@`, `#`             |

---

## Estructura del Proyecto

```text
Proy_Final_Excel_JAVA/
├── src/
│   ├── main.py          ← Punto de entrada (pipeline completo o archivo individual)
│   ├── lexer.py         ← Analizador léxico
│   ├── parser.py        ← Analizador sintáctico (Parse Tree + errores)
│   ├── symbol_table.py  ← Tabla de símbolos, tipos, funciones y expansor de rangos
│   ├── semantic.py      ← ExcelSemanticVisitor (ANTLR Visitor) + SemanticAnalyzer
│   ├── tokens.py        ← Definición de TokenType y Token
│   └── errors.py        ← Reporte unificado de errores (léxicos, sintácticos, semánticos)
├── grammar/
│   ├── ExcelLexer.g4    ← Gramática léxica ANTLR4
│   ├── ExcelParser.g4   ← Gramática sintáctica ANTLR4
│   └── generated/       ← Código Python generado con -no-listener -visitor
├── tests/
│   ├── valid/           ← 5 archivos de pruebas válidas (test01.txt .. test05.txt)
│   ├── invalid/         ← 5 archivos de errores (léxicos, sintácticos, semánticos y de tipo)
│   └── test_runner.py   ← Suite automatizada (incluye verificación con javac)
├── examples/            ← Ejemplos completos (financiero, académico y estadísticas)
├── docs/
│   ├── entregable_final.pdf
│   ├── architecture.png
│   ├── grammar_diagram.png
│   ├── ast_ejemplo.png
│   └── design_decisions.md
└── README.md
```

---

## Cómo Ejecutar

### Requisitos

- Python 3.10+
- Runtime de ANTLR4:
  ```bash
  pip install antlr4-python3-runtime==4.13.2
  ```
- *(Opcional)* JDK (`javac`) para verificar compilación real de los métodos Java generados en `test_runner.py`.

### Comandos

Desde la **raíz del proyecto** (`Proy_Final_Excel_JAVA/`):

```bash
# Ejecutar el pipeline completo sobre todos los archivos de tests/
python src/main.py

# Ejecutar sobre un archivo específico
python src/main.py tests/valid/test01.txt
python src/main.py examples/calculo_financiero.txt

# Ejecutar la suite automatizada de pruebas (incluye compilación con javac)
python tests/test_runner.py
```

---

## Reportes de Error

El compilador reporta la fase, línea, columna y descripción exacta en cada etapa:

```text
Error léxico — línea 1, columna 1: símbolo desconocido '@'
Error sintáctico — línea 1, columna 12: símbolo inesperado '<EOF>'
Error semántico — línea 1, columna 6: rango invertido 'B5:A1' (la celda inicial debe preceder o ser igual a la celda final)
Error semántico — línea 1, columna 8: el operador '+' requiere operandos numéricos, se recibió String y int
```

---

## Resumen de Evolución del Proyecto

| Aspecto        | Entrega Anterior (Léxico) | Entrega Final (Compilador Completo) |
| -------------- | ------------------------- | ----------------------------------- |
| Alcance        | Solo analizador léxico    | Léxico + Sintáctico + Semántico + Generación Java |
| Módulos clave  | `lexer.py`, `tokens.py`   | + `parser.py`, `symbol_table.py`, `semantic.py`, `ExcelParser.g4` |
| Patrón ANTLR   | Solo `ExcelLexer`         | `ExcelParser` + `ExcelParserVisitor` (`-no-listener -visitor`) |
| Pruebas        | 2 válidos, 2 inválidos    | 5 válidos + 3 ejemplos + 5 inválidos + `test_runner.py` |
| Salida         | Lista de tokens           | Tokens, Parse Tree, Tabla de Símbolos y método Java compilable |
| Documentación  | Especificación léxica     | Entregable completo + diagramas en `docs/` + `design_decisions.md` |

Para más detalles técnicos y decisiones arquitectónicas, consultar [docs/design_decisions.md](docs/design_decisions.md) y [docs/entregable_final.pdf](docs/entregable_final.pdf).

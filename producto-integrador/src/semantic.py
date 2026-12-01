from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import List, Optional, Union

# Añadir la raíz del proyecto al path para importar grammar.generated.*
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from grammar.generated.ExcelParser import ExcelParser
from grammar.generated.ExcelParserVisitor import ExcelParserVisitor
from errors import formatear_error_semantico
from symbol_table import (
    FUNCTION_SPECS,
    MAX_RANGE_CELLS,
    SemanticType,
    SymbolTable,
    expandir_rango,
    parsear_celda,
)


RELOP_TO_JAVA: dict[str, str] = {
    '<>': '!=',
    '=':  '==',
    '<':  '<',
    '>':  '>',
    '<=': '<=',
    '>=': '>=',
}


@dataclass
class ExprResult:
    """Resultado tipado y código Java parcial producido al visitar un nodo del Parse Tree."""

    tipo:                 SemanticType
    codigo_java:          str
    es_rango:             bool                       = False
    celdas_rango:         List[str]                  = field(default_factory=list)
    es_relop:             bool                       = False
    necesita_parentesis:  bool                       = False
    valor_literal:        Optional[Union[int, float, str]] = None
    linea:                int                        = 1
    columna:              int                        = 1

    def codigo_agrupado(self) -> str:
        """Envuelve el código en paréntesis solo si la precedencia lo requiere."""
        if self.necesita_parentesis:
            return f"({self.codigo_java})"
        return self.codigo_java


class ExcelSemanticVisitor(ExcelParserVisitor):
    """Visitor de ANTLR4 que realiza el análisis semántico y genera la traducción Java."""

    def __init__(self, max_range_cells: int = MAX_RANGE_CELLS) -> None:
        super().__init__()
        self.symbol_table:    SymbolTable = SymbolTable()
        self.errores:         List[str]   = []
        self.max_range_cells: int         = max_range_cells

    def _error(self, linea: int, columna: int, mensaje: str) -> ExprResult:
        self.errores.append(formatear_error_semantico(linea, columna, mensaje))
        return ExprResult(
            tipo=SemanticType.ERROR,
            codigo_java="",
            linea=linea,
            columna=columna,
        )

    def _pos(self, token) -> tuple[int, int]:
        return token.line, token.column + 1

    # ── Regla de inicio ───────────────────────────────────────

    def visitPrograma(self, ctx: ExcelParser.ProgramaContext) -> ExprResult:
        res: ExprResult = self.visit(ctx.expr())
        if res.es_rango:
            return self._error(
                res.linea,
                res.columna,
                f"un rango de celdas ('{res.codigo_java}') no puede evaluarse por sí solo; "
                f"debe usarse dentro de una función de agregación (SUMA, PROMEDIO, MAX, MIN o CONTAR)",
            )
        return res

    # ── Expresiones ───────────────────────────────────────────

    def visitExprParen(self, ctx: ExcelParser.ExprParenContext) -> ExprResult:
        inner: ExprResult = self.visit(ctx.expr())
        if inner.tipo == SemanticType.ERROR:
            return inner
        if inner.es_rango:
            return self._error(
                inner.linea,
                inner.columna,
                f"un rango de celdas ('{inner.codigo_java}') no puede encerrarse entre paréntesis "
                f"como expresión independiente",
            )
        return ExprResult(
            tipo=inner.tipo,
            codigo_java=f"({inner.codigo_java})",
            es_relop=inner.es_relop,
            necesita_parentesis=False,
            valor_literal=inner.valor_literal,
            linea=inner.linea,
            columna=inner.columna,
        )

    def visitExprRelop(self, ctx: ExcelParser.ExprRelopContext) -> ExprResult:
        izq: ExprResult = self.visit(ctx.expr(0))
        der: ExprResult = self.visit(ctx.expr(1))
        op_tok = ctx.RELOP().symbol
        op_excel = op_tok.text
        linea, col = self._pos(op_tok)

        if SemanticType.ERROR in (izq.tipo, der.tipo):
            return ExprResult(SemanticType.ERROR, "", linea=linea, columna=col)

        if izq.es_rango or der.es_rango:
            rango = izq.codigo_java if izq.es_rango else der.codigo_java
            return self._error(
                linea,
                col,
                f"no se puede usar el rango de celdas '{rango}' con el operador relacional '{op_excel}'",
            )

        if izq.es_relop or der.es_relop:
            return self._error(
                linea,
                col,
                f"el operador relacional '{op_excel}' no es asociativo; "
                f"use Y(...) para encadenar comparaciones",
            )

        op_java = RELOP_TO_JAVA[op_excel]

        if op_excel in ('<', '>', '<=', '>='):
            if not (izq.tipo.es_numerico() and der.tipo.es_numerico()):
                return self._error(
                    linea,
                    col,
                    f"el operador '{op_excel}' requiere operandos numéricos, "
                    f"se recibió {izq.tipo.to_java_type()} y {der.tipo.to_java_type()}",
                )
            codigo = f"{izq.codigo_agrupado()} {op_java} {der.codigo_agrupado()}"
            return ExprResult(
                tipo=SemanticType.BOOLEAN,
                codigo_java=codigo,
                es_relop=True,
                necesita_parentesis=True,
                linea=linea,
                columna=col,
            )

        # Operadores de igualdad: '=' y '<>'
        if izq.tipo.es_numerico() and der.tipo.es_numerico():
            codigo = f"{izq.codigo_agrupado()} {op_java} {der.codigo_agrupado()}"
        elif izq.tipo == SemanticType.BOOLEAN and der.tipo == SemanticType.BOOLEAN:
            codigo = f"{izq.codigo_agrupado()} {op_java} {der.codigo_agrupado()}"
        elif izq.tipo == SemanticType.STRING and der.tipo == SemanticType.STRING:
            if op_excel == '=':
                codigo = f"{izq.codigo_agrupado()}.equals({der.codigo_java})"
            else:
                codigo = f"!{izq.codigo_agrupado()}.equals({der.codigo_java})"
        else:
            return self._error(
                linea,
                col,
                f"no se pueden comparar tipos incompatibles "
                f"({izq.tipo.to_java_type()} y {der.tipo.to_java_type()}) con '{op_excel}'",
            )

        return ExprResult(
            tipo=SemanticType.BOOLEAN,
            codigo_java=codigo,
            es_relop=True,
            necesita_parentesis=True,
            linea=linea,
            columna=col,
        )

    def visitExprAdd(self, ctx: ExcelParser.ExprAddContext) -> ExprResult:
        izq: ExprResult = self.visit(ctx.expr(0))
        der: ExprResult = self.visit(ctx.expr(1))
        op_tok = ctx.ADDOP().symbol
        op = op_tok.text
        linea, col = self._pos(op_tok)

        if SemanticType.ERROR in (izq.tipo, der.tipo):
            return ExprResult(SemanticType.ERROR, "", linea=linea, columna=col)

        if izq.es_rango or der.es_rango:
            rango = izq.codigo_java if izq.es_rango else der.codigo_java
            return self._error(
                linea,
                col,
                f"no se puede usar el rango de celdas '{rango}' directamente con el operador '{op}'",
            )

        if not (izq.tipo.es_numerico() and der.tipo.es_numerico()):
            return self._error(
                linea,
                col,
                f"el operador '{op}' requiere operandos numéricos, "
                f"se recibió {izq.tipo.to_java_type()} y {der.tipo.to_java_type()}",
            )

        tipo_res = SemanticType.unificar_numerico(izq.tipo, der.tipo)

        # Agrupar el lado derecho si es una expresión aditiva/ternaria en una resta
        der_code = der.codigo_agrupado() if op == '-' else der.codigo_java
        codigo = f"{izq.codigo_java} {op} {der_code}"

        val_lit: Optional[Union[int, float]] = None
        if isinstance(izq.valor_literal, (int, float)) and isinstance(der.valor_literal, (int, float)):
            val_lit = izq.valor_literal + der.valor_literal if op == '+' else izq.valor_literal - der.valor_literal

        return ExprResult(
            tipo=tipo_res,
            codigo_java=codigo,
            necesita_parentesis=True,
            valor_literal=val_lit,
            linea=linea,
            columna=col,
        )

    def visitExprMul(self, ctx: ExcelParser.ExprMulContext) -> ExprResult:
        izq: ExprResult = self.visit(ctx.expr(0))
        der: ExprResult = self.visit(ctx.expr(1))
        op_tok = ctx.MULOP().symbol
        op = op_tok.text
        linea, col = self._pos(op_tok)

        if SemanticType.ERROR in (izq.tipo, der.tipo):
            return ExprResult(SemanticType.ERROR, "", linea=linea, columna=col)

        if izq.es_rango or der.es_rango:
            rango = izq.codigo_java if izq.es_rango else der.codigo_java
            return self._error(
                linea,
                col,
                f"no se puede usar el rango de celdas '{rango}' directamente con el operador '{op}'",
            )

        if not (izq.tipo.es_numerico() and der.tipo.es_numerico()):
            return self._error(
                linea,
                col,
                f"el operador '{op}' requiere operandos numéricos, "
                f"se recibió {izq.tipo.to_java_type()} y {der.tipo.to_java_type()}",
            )

        if op == '/':
            if isinstance(der.valor_literal, (int, float)) and der.valor_literal == 0:
                return self._error(linea, col, "división entre cero detectada")

            izq_code = izq.codigo_agrupado()
            der_code = der.codigo_agrupado()
            if izq.tipo == SemanticType.INT and der.tipo == SemanticType.INT:
                codigo = f"(double) {izq_code} / {der_code}"
            else:
                codigo = f"{izq_code} / {der_code}"

            val_lit: Optional[float] = None
            if isinstance(izq.valor_literal, (int, float)) and isinstance(der.valor_literal, (int, float)):
                val_lit = izq.valor_literal / der.valor_literal

            return ExprResult(
                tipo=SemanticType.DOUBLE,
                codigo_java=codigo,
                necesita_parentesis=False,
                valor_literal=val_lit,
                linea=linea,
                columna=col,
            )

        # Multiplicación '*'
        tipo_res = SemanticType.unificar_numerico(izq.tipo, der.tipo)
        codigo = f"{izq.codigo_agrupado()} * {der.codigo_agrupado()}"

        val_lit_mul: Optional[Union[int, float]] = None
        if isinstance(izq.valor_literal, (int, float)) and isinstance(der.valor_literal, (int, float)):
            val_lit_mul = izq.valor_literal * der.valor_literal

        return ExprResult(
            tipo=tipo_res,
            codigo_java=codigo,
            necesita_parentesis=False,
            valor_literal=val_lit_mul,
            linea=linea,
            columna=col,
        )

    def visitExprPow(self, ctx: ExcelParser.ExprPowContext) -> ExprResult:
        izq: ExprResult = self.visit(ctx.expr(0))
        der: ExprResult = self.visit(ctx.expr(1))
        op_tok = ctx.POWOP().symbol
        linea, col = self._pos(op_tok)

        if SemanticType.ERROR in (izq.tipo, der.tipo):
            return ExprResult(SemanticType.ERROR, "", linea=linea, columna=col)

        if izq.es_rango or der.es_rango:
            rango = izq.codigo_java if izq.es_rango else der.codigo_java
            return self._error(
                linea,
                col,
                f"no se puede usar el rango de celdas '{rango}' con el operador '^'",
            )

        if not (izq.tipo.es_numerico() and der.tipo.es_numerico()):
            return self._error(
                linea,
                col,
                f"el operador '^' requiere operandos numéricos, "
                f"se recibió {izq.tipo.to_java_type()} y {der.tipo.to_java_type()}",
            )

        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=f"Math.pow({izq.codigo_java}, {der.codigo_java})",
            linea=linea,
            columna=col,
        )

    def visitExprFuncCall(self, ctx: ExcelParser.ExprFuncCallContext) -> ExprResult:
        func_tok = ctx.FUNCTION().symbol
        nombre = func_tok.text
        linea, col = self._pos(func_tok)

        args: List[ExprResult] = self.visit(ctx.arg_list())

        spec = FUNCTION_SPECS.get(nombre)
        if spec is None:
            return self._error(linea, col, f"función desconocida '{nombre}'")

        # 1. Validación de aridad
        n_args = len(args)
        if spec.max_args is not None and spec.min_args == spec.max_args:
            if n_args != spec.min_args:
                return self._error(
                    linea,
                    col,
                    f"la función '{nombre}' requiere exactamente {spec.min_args} argumento(s), "
                    f"se recibieron {n_args}",
                )
        else:
            if n_args < spec.min_args:
                return self._error(
                    linea,
                    col,
                    f"la función '{nombre}' requiere al menos {spec.min_args} argumento(s), "
                    f"se recibieron {n_args}",
                )
            if spec.max_args is not None and n_args > spec.max_args:
                return self._error(
                    linea,
                    col,
                    f"la función '{nombre}' acepta como máximo {spec.max_args} argumento(s), "
                    f"se recibieron {n_args}",
                )

        # Si algún argumento ya produjo error semántico, detener cascada
        if any(a.tipo == SemanticType.ERROR for a in args):
            return ExprResult(SemanticType.ERROR, "", linea=linea, columna=col)

        # 2. Validación de uso de rangos en funciones que no los aceptan
        if not spec.acepta_rangos:
            for a in args:
                if a.es_rango:
                    return self._error(
                        a.linea,
                        a.columna,
                        f"la función '{nombre}' no acepta rangos de celdas ('{a.codigo_java}')",
                    )

        # 3. Despacho semántico y traducción por familia de función
        if nombre in ('SUMA', 'PROMEDIO', 'MAX', 'MIN', 'CONTAR'):
            return self._traducir_agregada(nombre, args, linea, col)
        if nombre == 'CONCATENAR':
            return self._traducir_concatenar(args, linea, col)
        if nombre == 'POTENCIA':
            return self._traducir_potencia(args, linea, col)
        if nombre == 'RAIZ':
            return self._traducir_raiz(args, linea, col)
        if nombre == 'ABS':
            return self._traducir_abs(args, linea, col)
        if nombre == 'REDONDEAR':
            return self._traducir_redondear(args, linea, col)
        if nombre == 'ENTERO':
            return self._traducir_entero(args, linea, col)
        if nombre == 'SI':
            return self._traducir_si(args, linea, col)
        if nombre in ('Y', 'O'):
            return self._traducir_logica_naria(nombre, args, linea, col)
        if nombre == 'NO':
            return self._traducir_no(args, linea, col)

        return self._error(linea, col, f"función no soportada '{nombre}'")

    # ── Traductores por función ───────────────────────────────

    def _aplanar_elementos_agregada(
        self,
        nombre: str,
        args: List[ExprResult],
    ) -> Optional[List[ExprResult]]:
        """Expande rangos, registra sus celdas en la Tabla de Símbolos y valida tipos numéricos."""
        elementos: List[ExprResult] = []
        for a in args:
            if a.es_rango:
                for celda in a.celdas_rango:
                    self.symbol_table.registrar(
                        nombre=celda,
                        tipo=SemanticType.DOUBLE,
                        categoria='CELL_RANGE_ITEM',
                        linea=a.linea,
                        columna=a.columna,
                    )
                    elementos.append(
                        ExprResult(
                            tipo=SemanticType.DOUBLE,
                            codigo_java=celda,
                            linea=a.linea,
                            columna=a.columna,
                        )
                    )
            else:
                if not a.tipo.es_numerico():
                    self._error(
                        a.linea,
                        a.columna,
                        f"la función '{nombre}' requiere argumentos numéricos o rangos, "
                        f"se recibió {a.tipo.to_java_type()}",
                    )
                    return None
                elementos.append(a)
        return elementos

    def _traducir_agregada(
        self,
        nombre: str,
        args: List[ExprResult],
        linea: int,
        col: int,
    ) -> ExprResult:
        elementos = self._aplanar_elementos_agregada(nombre, args)
        if elementos is None:
            return ExprResult(SemanticType.ERROR, "", linea=linea, columna=col)

        todos_int = all(e.tipo == SemanticType.INT for e in elementos)
        tipo_num = SemanticType.INT if todos_int else SemanticType.DOUBLE

        if nombre == 'SUMA':
            codigo = " + ".join(e.codigo_agrupado() for e in elementos)
            return ExprResult(
                tipo=tipo_num,
                codigo_java=codigo,
                necesita_parentesis=len(elementos) > 1,
                linea=linea,
                columna=col,
            )

        if nombre == 'PROMEDIO':
            suma = " + ".join(e.codigo_agrupado() for e in elementos)
            cantidad = float(len(elementos))
            if len(elementos) == 1:
                codigo = f"({suma}) / 1.0" if todos_int else suma
            else:
                codigo = f"({suma}) / {cantidad}"
            return ExprResult(
                tipo=SemanticType.DOUBLE,
                codigo_java=codigo,
                linea=linea,
                columna=col,
            )

        if nombre in ('MAX', 'MIN'):
            java_fn = "Math.max" if nombre == 'MAX' else "Math.min"
            if len(elementos) == 1:
                codigo = elementos[0].codigo_java
            else:
                codigo = elementos[-1].codigo_java
                for elem in reversed(elementos[:-1]):
                    codigo = f"{java_fn}({elem.codigo_java}, {codigo})"
            return ExprResult(
                tipo=tipo_num,
                codigo_java=codigo,
                linea=linea,
                columna=col,
            )

        # CONTAR
        lista = ", ".join(e.codigo_java for e in elementos)
        return ExprResult(
            tipo=SemanticType.INT,
            codigo_java=f"new double[]{{{lista}}}.length",
            linea=linea,
            columna=col,
        )

    def _traducir_concatenar(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        partes: List[str] = []
        for i, a in enumerate(args):
            if i == 0 and a.tipo != SemanticType.STRING:
                # En Java, si el primer operando no es String, '+' sería suma aritmética
                partes.append(f"String.valueOf({a.codigo_java})")
            else:
                partes.append(a.codigo_agrupado())
        return ExprResult(
            tipo=SemanticType.STRING,
            codigo_java=" + ".join(partes),
            necesita_parentesis=len(partes) > 1,
            linea=linea,
            columna=col,
        )

    def _traducir_potencia(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        base, exp = args
        if not (base.tipo.es_numerico() and exp.tipo.es_numerico()):
            return self._error(
                linea,
                col,
                f"la función 'POTENCIA' requiere 2 argumentos numéricos, "
                f"se recibió {base.tipo.to_java_type()} y {exp.tipo.to_java_type()}",
            )
        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=f"Math.pow({base.codigo_java}, {exp.codigo_java})",
            linea=linea,
            columna=col,
        )

    def _traducir_raiz(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        x = args[0]
        if not x.tipo.es_numerico():
            return self._error(
                x.linea,
                x.columna,
                f"la función 'RAIZ' requiere un argumento numérico, se recibió {x.tipo.to_java_type()}",
            )
        if isinstance(x.valor_literal, (int, float)) and x.valor_literal < 0:
            return self._error(
                x.linea,
                x.columna,
                f"la función 'RAIZ' no acepta un valor negativo ({x.valor_literal})",
            )
        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=f"Math.sqrt({x.codigo_java})",
            linea=linea,
            columna=col,
        )

    def _traducir_abs(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        x = args[0]
        if not x.tipo.es_numerico():
            return self._error(
                x.linea,
                x.columna,
                f"la función 'ABS' requiere un argumento numérico, se recibió {x.tipo.to_java_type()}",
            )
        return ExprResult(
            tipo=x.tipo,
            codigo_java=f"Math.abs({x.codigo_java})",
            linea=linea,
            columna=col,
        )

    def _traducir_redondear(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        num, dec = args
        if not num.tipo.es_numerico():
            return self._error(
                num.linea,
                num.columna,
                f"el primer argumento de 'REDONDEAR' debe ser numérico, se recibió {num.tipo.to_java_type()}",
            )
        if dec.tipo != SemanticType.INT:
            return self._error(
                dec.linea,
                dec.columna,
                f"el segundo argumento de 'REDONDEAR' (decimales) debe ser entero, "
                f"se recibió {dec.tipo.to_java_type()}",
            )
        if isinstance(dec.valor_literal, int) and dec.valor_literal < 0:
            return self._error(
                dec.linea,
                dec.columna,
                f"el número de decimales en 'REDONDEAR' no puede ser negativo ({dec.valor_literal})",
            )

        if dec.valor_literal == 0:
            codigo = f"(double) Math.round({num.codigo_java})"
        else:
            factor = f"Math.pow(10, {dec.codigo_java})"
            codigo = f"Math.round({num.codigo_agrupado()} * {factor}) / {factor}"

        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=codigo,
            linea=linea,
            columna=col,
        )

    def _traducir_entero(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        x = args[0]
        if not x.tipo.es_numerico():
            return self._error(
                x.linea,
                x.columna,
                f"la función 'ENTERO' requiere un argumento numérico, se recibió {x.tipo.to_java_type()}",
            )
        return ExprResult(
            tipo=SemanticType.INT,
            codigo_java=f"(int) Math.floor({x.codigo_java})",
            linea=linea,
            columna=col,
        )

    def _traducir_si(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        cond, val_true, val_false = args
        if cond.tipo != SemanticType.BOOLEAN:
            return self._error(
                cond.linea,
                cond.columna,
                f"la condición de 'SI' debe ser booleana, se recibió {cond.tipo.to_java_type()}",
            )

        tipo_comun = SemanticType.unificar_tipos(val_true.tipo, val_false.tipo)
        if tipo_comun is None:
            return self._error(
                linea,
                col,
                f"las ramas verdadera y falsa de 'SI' deben ser de tipos compatibles "
                f"(se recibió {val_true.tipo.to_java_type()} y {val_false.tipo.to_java_type()})",
            )

        cond_code = f"({cond.codigo_java})" if not (
            cond.codigo_java.startswith('(') and cond.codigo_java.endswith(')')
        ) else cond.codigo_java

        codigo = f"{cond_code} ? {val_true.codigo_agrupado()} : {val_false.codigo_agrupado()}"
        return ExprResult(
            tipo=tipo_comun,
            codigo_java=codigo,
            necesita_parentesis=True,
            linea=linea,
            columna=col,
        )

    def _traducir_logica_naria(
        self,
        nombre: str,
        args: List[ExprResult],
        linea: int,
        col: int,
    ) -> ExprResult:
        op_java = " && " if nombre == 'Y' else " || "
        partes: List[str] = []
        for a in args:
            if a.tipo != SemanticType.BOOLEAN:
                return self._error(
                    a.linea,
                    a.columna,
                    f"la función '{nombre}' requiere argumentos booleanos, "
                    f"se recibió {a.tipo.to_java_type()}",
                )
            partes.append(a.codigo_agrupado())

        return ExprResult(
            tipo=SemanticType.BOOLEAN,
            codigo_java=op_java.join(partes),
            necesita_parentesis=True,
            linea=linea,
            columna=col,
        )

    def _traducir_no(self, args: List[ExprResult], linea: int, col: int) -> ExprResult:
        c = args[0]
        if c.tipo != SemanticType.BOOLEAN:
            return self._error(
                c.linea,
                c.columna,
                f"la función 'NO' requiere un argumento booleano, se recibió {c.tipo.to_java_type()}",
            )
        return ExprResult(
            tipo=SemanticType.BOOLEAN,
            codigo_java=f"!{c.codigo_agrupado()}",
            linea=linea,
            columna=col,
        )

    # ── Lista de argumentos ───────────────────────────────────

    def visitArgListItems(self, ctx: ExcelParser.ArgListItemsContext) -> List[ExprResult]:
        return [self.visit(arg_ctx) for arg_ctx in ctx.arg()]

    def visitArgListEmpty(self, ctx: ExcelParser.ArgListEmptyContext) -> List[ExprResult]:
        return []

    def visitArg(self, ctx: ExcelParser.ArgContext) -> ExprResult:
        return self.visit(ctx.expr())

    # ── Átomos ────────────────────────────────────────────────

    def visitExprAtomic(self, ctx: ExcelParser.ExprAtomicContext) -> ExprResult:
        return self.visit(ctx.atomico())

    def visitAtomCellRange(self, ctx: ExcelParser.AtomCellRangeContext) -> ExprResult:
        tok = ctx.CELL_RANGE().symbol
        linea, col = self._pos(tok)
        try:
            celdas = expandir_rango(tok.text, max_celdas=self.max_range_cells)
        except ValueError as err:
            return self._error(linea, col, str(err))

        return ExprResult(
            tipo=SemanticType.RANGE,
            codigo_java=tok.text,
            es_rango=True,
            celdas_rango=celdas,
            linea=linea,
            columna=col,
        )

    def visitAtomCellRef(self, ctx: ExcelParser.AtomCellRefContext) -> ExprResult:
        tok = ctx.CELL_REF().symbol
        linea, col = self._pos(tok)
        try:
            _, _, normalizada = parsear_celda(tok.text)
        except ValueError as err:
            return self._error(linea, col, str(err))

        self.symbol_table.registrar(
            nombre=normalizada,
            tipo=SemanticType.DOUBLE,
            categoria='CELL_REF',
            linea=linea,
            columna=col,
        )
        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=normalizada,
            linea=linea,
            columna=col,
        )

    def visitAtomFloat(self, ctx: ExcelParser.AtomFloatContext) -> ExprResult:
        tok = ctx.FLOAT().symbol
        linea, col = self._pos(tok)
        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=tok.text,
            valor_literal=float(tok.text),
            linea=linea,
            columna=col,
        )

    def visitAtomInt(self, ctx: ExcelParser.AtomIntContext) -> ExprResult:
        tok = ctx.INTEGER().symbol
        linea, col = self._pos(tok)
        return ExprResult(
            tipo=SemanticType.INT,
            codigo_java=tok.text,
            valor_literal=int(tok.text),
            linea=linea,
            columna=col,
        )

    def visitAtomString(self, ctx: ExcelParser.AtomStringContext) -> ExprResult:
        tok = ctx.STRING().symbol
        linea, col = self._pos(tok)
        return ExprResult(
            tipo=SemanticType.STRING,
            codigo_java=tok.text,
            valor_literal=tok.text[1:-1],
            linea=linea,
            columna=col,
        )

    def visitAtomIdent(self, ctx: ExcelParser.AtomIdentContext) -> ExprResult:
        tok = ctx.IDENTIFIER().symbol
        linea, col = self._pos(tok)
        self.symbol_table.registrar(
            nombre=tok.text,
            tipo=SemanticType.DOUBLE,
            categoria='IDENTIFIER',
            linea=linea,
            columna=col,
        )
        return ExprResult(
            tipo=SemanticType.DOUBLE,
            codigo_java=tok.text,
            linea=linea,
            columna=col,
        )


class SemanticAnalyzer:
    """Fachada del Analizador Semántico y Traductor a método Java (consistente con Lexer y Parser)."""

    def __init__(self, tree, max_range_cells: int = MAX_RANGE_CELLS) -> None:
        self._tree = tree
        self._visitor = ExcelSemanticVisitor(max_range_cells=max_range_cells)
        self.errores: List[str] = []
        self._resultado: Optional[ExprResult] = None
        self._java_code: str = ""

    def analizar(self) -> bool:
        """Recorre el Parse Tree con el Visitor. Retorna True si no hubo errores semánticos."""
        self._resultado = self._visitor.visit(self._tree)
        self.errores = self._visitor.errores

        if len(self.errores) == 0 and self._resultado is not None:
            tipo_retorno = self._resultado.tipo.to_java_type()
            params = self._visitor.symbol_table.generar_parametros_java()
            cuerpo = self._resultado.codigo_java
            self._java_code = (
                f"public {tipo_retorno} calcular({params}) {{\n"
                f"    return {cuerpo};\n"
                f"}}"
            )
            return True

        self._java_code = ""
        return False

    def get_java_code(self) -> str:
        """Retorna el método Java generado (cadena vacía si hubo errores)."""
        return self._java_code

    def get_symbol_table(self) -> SymbolTable:
        """Retorna la Tabla de Símbolos construida durante el recorrido."""
        return self._visitor.symbol_table

    def print_symbol_table(self) -> None:
        self._visitor.symbol_table.print_table()

    def print_java_code(self) -> None:
        if self._java_code:
            print("  Código Java generado:")
            for linea in self._java_code.splitlines():
                print(f"    {linea}")

    def print_errores(self) -> None:
        for err in self.errores:
            print(f"  {err}")

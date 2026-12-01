parser grammar ExcelParser;
options { tokenVocab = ExcelLexer; }

// ── Regla de inicio ───────────────────────────────────────
programa
    : expr EOF
    ;

// ── Expresiones con precedencia implícita ─────────────────
// Orden (menor → mayor precedencia):
//   RELOP < ADDOP < MULOP < POWOP < átomos/llamadas
expr
    : expr RELOP expr                           # exprRelop
    | expr ADDOP expr                           # exprAdd
    | expr MULOP expr                           # exprMul
    | expr POWOP expr                           # exprPow
    | FUNCTION LPAREN arg_list RPAREN           # exprFuncCall
    | LPAREN expr RPAREN                        # exprParen
    | atomico                                   # exprAtomic
    ;

// ── Lista de argumentos ───────────────────────────────────
arg_list
    : arg (separador arg)*                      # argListItems
    |                                           # argListEmpty
    ;

arg
    : expr
    ;

separador
    : COMMA
    | SEMICOLON
    ;

// ── Átomos (valores terminales) ───────────────────────────
atomico
    : CELL_RANGE                                # atomCellRange
    | CELL_REF                                  # atomCellRef
    | FLOAT                                     # atomFloat
    | INTEGER                                   # atomInt
    | STRING                                    # atomString
    | IDENTIFIER                                # atomIdent
    ;

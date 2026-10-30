from typing import Any, Callable
from orm_for_postgres.src.dls.constraint import _ColumnProxy, ConstraintExpression

def _strip_outer_parens(sql: str) -> str:
    while sql.startswith("(") and sql.endswith(")"):
        depth = 0
        for i, ch in enumerate(sql):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                # o primeiro par fecha antes do fim: não é um par externo
                if depth == 0 and i < len(sql) - 1:
                    return sql
        sql = sql[1:-1]
    return sql

def Constraint(builder: Callable[[Any], ConstraintExpression]):
    def decorator(func: Callable):
        expression = _strip_outer_parens(str(builder(_ColumnProxy())))
        func.__constraint__ = (
            f"CONSTRAINT {func.__name__.lower()} CHECK ({expression})"
        )
        return func
    return decorator
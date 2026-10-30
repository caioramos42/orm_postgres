from typing import Any, Callable
from orm_for_postgres.src.constraints.constraints import _ColumnListConstraint, DBConstraint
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

ConstraintResult = ConstraintExpression | _ColumnListConstraint


def Constraint(builder: Callable[[_ColumnProxy], ConstraintResult]):
    def decorator(func: Callable):
        result = builder(_ColumnProxy())
        if isinstance(result, DBConstraint):
            if not result.table_level:
                raise TypeError(
                    f"{type(result).__name__} cannot be used in @Constraint; "
                    "declare it in the column annotation instead"
                )
            body = result.table_sql()
        else:
            body = f"CHECK ({_strip_outer_parens(str(result))})"
        func.__constraint__ = f"CONSTRAINT {func.__name__.lower()} {body}"
        return func
    return decorator
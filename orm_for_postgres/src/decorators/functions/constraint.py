from typing import Any, Callable
from orm_for_postgres.src.dls.constraint import _ColumnProxy, ConstraintExpression


def Constraint(builder: Callable[[Any], ConstraintExpression]):
    def decorator(func: Callable):
        expression = builder(_ColumnProxy())
        func.__constraint__ = (
            f"CONSTRAINT {func.__name__.upper()} CHECK ({expression})"
        )
        return func
    return decorator
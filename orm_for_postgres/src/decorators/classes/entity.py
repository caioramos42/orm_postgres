import inspect
from typing import dataclass_transform
from orm_for_postgres.src.types.checkers import get_sql_type
from orm_for_postgres.src.types.sql_types import Collumn

from types import UnionType
from typing import Annotated, Union, get_args, get_origin

from orm_for_postgres.src.constraints.constraints import DBConstraint, Nullable
from orm_for_postgres.src.types.checkers import get_sql_type


def parse_column(annotation):
    """Retorna (tipo_base, nullable, [marcadores])."""
    nullable = False
    markers = []
    while True:
        origin = get_origin(annotation)
        if origin is Annotated:
            base, *meta = get_args(annotation)
            markers.extend(m for m in meta if isinstance(m, DBConstraint))
            annotation = base
        elif origin is Union or origin is UnionType:
            args = get_args(annotation)
            rest = [a for a in args if a is not type(None)]
            if len(rest) == len(args) or len(rest) != 1:
                raise TypeError(
                    f"unsupported union {annotation!r}; only Optional[X] is supported"
                )
            nullable = True
            annotation = rest[0]
        else:
            return annotation, nullable, markers


def get_column_sql(name: str, annotation) -> str:
    base, nullable, markers = parse_column(annotation)
    if any(isinstance(m, Nullable) for m in markers):
        nullable = True
    markers = [m for m in markers if not isinstance(m, Nullable)]

    if nullable:
        for m in markers:
            if m.implies_not_null:
                raise TypeError(
                    f"column {name!r}: {type(m).__name__} cannot be nullable"
                )

    parts = [get_sql_type(name, base)]   # aqui chega só o tipo base: int, str...
    if not nullable and not any(m.implies_not_null for m in markers):
        parts.append("NOT NULL")
    parts.extend(m.column_sql() for m in markers)
    return " ".join(parts)

@dataclass_transform()
def Entity(cls):
    """
        Base decorator for make a Entity class for any model
        Example:
        
        @Entity
        class table:
            id: int
            name: str
            
        Table result: 
            CREATE TABLE IF NOT EXISTS my_table(
                id INT,
                name TEXT    
            );
    """
    cls.__entity__ = True
    cls.__table_name__ = cls.__name__.lower()
    annotations = inspect.get_annotations(cls, eval_str=True)

    columns = [get_column_sql(name, t) for name, t in annotations.items()]

    constraints = []
    for attr in vars(cls).values():
        fn = getattr(attr, "__func__", attr)  # desembrulha staticmethod/classmethod
        constraint = getattr(fn, "__constraint__", None)
        if constraint:
            constraints.append(constraint)

    cls.__constraints__ = constraints
    body = ",\n    ".join(columns + constraints)
    cls.__query__ = f"CREATE TABLE IF NOT EXISTS {cls.__table_name__}(\n    {body}\n);"
    return cls
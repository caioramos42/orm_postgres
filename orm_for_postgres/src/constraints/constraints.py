import re
from types import UnionType
from typing import Annotated, Union, get_args, get_origin

from orm_for_postgres.src.dls.constraint import ConstraintColumn
from orm_for_postgres.src.types.checkers import get_sql_type

def _column_name(column) -> str:
    if isinstance(column, ConstraintColumn):
        return column.name
    if isinstance(column, str):
        return column
    raise TypeError(
        f"expected a column (c.name) or a str, got {column!r}; "
        "use the lambda argument, e.g. lambda c: PrimaryKey(c.id)"
    )

class DBConstraint:
    keyword = ""
    marker_args = 0            # quantos argumentos extras o subscript aceita
    implies_not_null = False
    table_level = False        # pode ser usado em @Constraint(lambda c: X(c.col))?

    def __init__(self, *args):
        self.args = args

    def __class_getitem__(cls, params):
        if not isinstance(params, tuple):
            params = (params,)
        base, *extra = params
        if len(extra) != cls.marker_args:
            raise TypeError(f"{cls.__name__}[...] expects a type and "
                            f"{cls.marker_args} extra argument(s), got {len(extra)}")
        return Annotated[base, cls(*extra)]   # novo objeto a cada subscript

    def column_sql(self) -> str:
        return self.keyword

    def __str__(self) -> str:
        return self.column_sql()
class _ColumnListConstraint(DBConstraint):
    table_level = True

    def __init__(self, *columns):
        super().__init__(*columns)
        self.columns = [_column_name(c) for c in columns]

    def table_sql(self) -> str:
        if not self.columns:
            raise ValueError(f"{type(self).__name__} requires at least one column")
        return f"{self.keyword} ({', '.join(self.columns)})"

    def __str__(self) -> str:
        return self.table_sql() if self.columns else self.column_sql()


class PrimaryKey(_ColumnListConstraint):
    keyword = "PRIMARY KEY"
    implies_not_null = True

class Unique(_ColumnListConstraint):
    keyword = "UNIQUE"

class Identity(DBConstraint):
    keyword = "GENERATED ALWAYS AS IDENTITY"
    implies_not_null = True

class Nullable(DBConstraint): ...

class ForeignKey(DBConstraint):
    marker_args = 1
    _REF = re.compile(r"^(\w+)\.(\w+)$")

    def __init__(self, reference: str):
        if not isinstance(reference, str) or not self._REF.match(reference):
            raise ValueError("ForeignKey reference must be a 'table.column' string")
        super().__init__(reference)
        self.table, self.column = reference.split(".")

    def column_sql(self) -> str:
        return f"REFERENCES {self.table}({self.column})"
    
def parse_column(annotation):
    nullable, markers = False, []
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
                raise TypeError(f"unsupported union {annotation!r}; only Optional[X] is supported")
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
                raise TypeError(f"column {name!r}: {type(m).__name__} cannot be nullable")

    parts = [get_sql_type(name, base)]   # seu get_sql_type, agora só com o tipo base
    if not nullable and not any(m.implies_not_null for m in markers):
        parts.append("NOT NULL")
    parts.extend(m.column_sql() for m in markers)
    return " ".join(parts)
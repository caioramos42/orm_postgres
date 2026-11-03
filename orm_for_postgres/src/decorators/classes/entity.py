import inspect
from typing import TypeVar, dataclass_transform
from orm_for_postgres.src.decorators.classes.base_entity import set_entity_base, EntityBase
from orm_for_postgres.src.types.checkers import get_sql_type
#from orm_for_postgres.src.types.sql_types import Collumn

from types import UnionType
from typing import Annotated, Union, get_args, get_origin
#from orm_for_postgres.src.migrations.make_migration import make_migration
from orm_for_postgres.src.constraints.constraints import DBConstraint, ForeignKey, Nullable, PrimaryKey
from orm_for_postgres.src.types.checkers import get_sql_type
from orm_for_postgres.src.types.sql_types import DBType

T = TypeVar("T", bound="EntityBase")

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
    print(base.__dict__)
    raise
    if (
        isinstance(base, type)
        and issubclass(base, EntityBase)
    ):
        result = next(
            (
                arg
                for annotation in base.__dict__["__annotations_cache__"].values()
                for arg in (
                    get_args(annotation)[0]
                    if get_origin(annotation) is Annotated
                    else annotation,
                )
                if isinstance(arg, type) and issubclass(arg, DBType)
            ),
            None
        )
        print(result)
        fk = ForeignKey(
            reference=base,
            table_column=name,
            reference_column="id"
        )

        sql_type = "INTEGER"  # Temporário: idealmente inferir pelo PK

        parts = [f"{name} {sql_type}"]

        if nullable:
            pass
        else:
            parts.append("NOT NULL")

        parts.append(fk.column_sql())

        return " ".join(parts)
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

def get_query(cls) -> str:
    if not getattr(cls, "__entity__", False):
        raise TypeError(f"{cls.__name__} is not an Entity class")
    return cls.__query__

@dataclass_transform()
def Entity(cls: type[T]) -> type[EntityBase]:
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
    #cls.__bases__ = (EntityBase, *cls.__bases__)
    
    cls = set_entity_base(cls)
    cls.__table_name__ = cls.__name__.lower()
    annotations = inspect.get_annotations(cls, eval_str=True)

    columns = [get_column_sql(name, t) for name, t in annotations.items()]
    constraints = []
    for attr in vars(cls).values():
        fn = getattr(attr, "__func__", attr)  # desembrulha staticmethod/classmethod
        constraint = getattr(fn, "__constraint__", None)
        if constraint:
            constraints.append(constraint)
    has_primary_key = any(
        isinstance(c, PrimaryKey)
        for c in constraints
    )
    has_id = any(
        name == "id"
        for name in annotations
    )
    if not has_primary_key:
        if not has_id:
            columns.insert(0, "id SERIAL")
        constraints.insert(0, "PRIMARY KEY (id)")
    cls.__constraints__ = constraints
    body = ",\n    ".join(columns + constraints)
    cls.__query__ = f"CREATE TABLE IF NOT EXISTS {cls.__table_name__}(\n    {body}\n);"
    cls.get_query = classmethod(get_query)
    return cls
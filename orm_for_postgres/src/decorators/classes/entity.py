import inspect
from typing import dataclass_transform
from orm_for_postgres.src.types.checkers import get_sql_type
from orm_for_postgres.src.types.sql_types import Collumn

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
    annotations = inspect.get_annotations(cls)

    columns = [get_sql_type(name, t) for name, t in annotations.items()]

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
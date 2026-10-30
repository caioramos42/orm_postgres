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
    print(inspect.getfile(cls))
    # print(next(
    #     (name for name, annotation in annotations.items()
    #     if getattr(annotation, "__origin__", None) is Collumn),
    #     None
    # ))
    columns = ",\n    ".join(
        get_sql_type(name, type_var) for name, type_var in annotations.items()
    )
    cls.__query__ = f"""CREATE TABLE IF NOT EXISTS {cls.__table_name__}(\n    {columns}\n);"""
    return cls

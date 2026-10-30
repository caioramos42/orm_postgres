

from typing import dataclass_transform

from orm_for_postgres.src.decorators.functions.query import Query


@dataclass_transform()
def Transaction(cls):
    
    #query_list = [getattr(cls, method).__query__ for method in dir(cls) if callable(getattr(cls, method)) and not method.startswith("__")]
    for method in  dir(cls):
        if callable(getattr(cls, method)) and not method.startswith("__"):
            getattr(cls, method).__query__
    start = "BEGIN;\n    "
    end = "\nCOMMIT;"
    transaction = start +\
                  "\n    ".join(query_list) +\
                  end
    print(transaction)
    def execute(*args, **keywords) -> dict:...
    cls.execute = execute
    return cls
    
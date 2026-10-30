from datetime import datetime
from orm_for_postgres.src.types.sql_types import *

def checkType(candidate, expected: type) -> bool:
    """Aceita tanto a classe quanto uma instância."""
    if isinstance(candidate, type):
        return issubclass(candidate, expected)
    return isinstance(candidate, expected)

TEXT_CHECK = lambda name, type_var: f'{name} TEXT' if checkType(type_var, str) else None
INT_CHECK = lambda name, type_var: f'{name} INT' if type_var is int else None
DATETIME_CHECK = lambda name, type_var: f'{name} DATE' if checkType(type_var, datetime) else None
JSON_CHECK = lambda name, type_var: f'{name} JSON' if checkType(type_var, dict) else None
FLOAT_CHECK = lambda name, type_var: f'{name} FLOAT' if checkType(type_var, float) else None


DOUBLE_CHECK = lambda name, type_var: f'{name} {str(type_var)}' if checkType(type_var, Double) else None
BITINT_CHECK = lambda name, type_var: f'{name} {str(type_var)}' if checkType(type_var, BigInt) else None
SMALLINT_CHECK = lambda name, type_var: f'{name} {str(type_var)}' if checkType(type_var, SmallInt) else None
BIT_CHECK = lambda name, type_var: f'{name} {str(type_var)}' if checkType(type_var, bool) else None
NUMERIC_CHECK = lambda name, type_var: f"{name} {str(type_var)}" if checkType(type_var, Numeric) else None

all_variables = [name for name in globals() if '_CHECK' in name]
all_checkers = [globals()[var]for var in all_variables]
    
def get_sql_type(name: str, type_var) -> str:
    for check in all_checkers:
        if (text := check(name, type_var)) is not None:
            return text
    raise TypeError(f"Tipo não suportado para '{name}': {type_var!r}")
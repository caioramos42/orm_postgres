from typing import Any


class DBType(type):    
    def __str__(cls) -> str:
        return cls.__name__.upper()


class Collumn:
    """Wrapper for a SQL type value used in an entity annotation."""

    def __init__(self, type_value: Any):
        self.type_value = type_value

    def __class_getitem__(cls, params):
        if isinstance(params, tuple):
            if len(params) != 1:
                raise TypeError("Collumn[...] expects exactly one SQL type")
            params = params[0]
        return cls(params)

    def __repr__(self) -> str:
        return f"Collumn[{self.type_value!r}]"

class Serial(metaclass=DBType): pass

class Money(metaclass=DBType): pass

class Xml(metaclass=DBType): pass

class BigInt(int, metaclass=DBType): pass

class Bit(metaclass=DBType): pass

class SmallInt(int, metaclass=DBType): pass

class Real(float, metaclass=DBType): pass

class Varchar(metaclass=DBType):
    def __init__(self, lenght: int):
        self.lenght: int = lenght
        
    def __str__(self) -> str:
        return f"{type(self).__name__.upper()}({self.lenght})"
    
    def __repr__(self) -> str:
        return f"{type(self).__name__.upper()}({self.lenght})"
    
    def __len__(self) -> int:
        return self.lenght

class Numeric(metaclass=DBType):
    def __init__(self, pressision: int, scale: int):
        self.precision = pressision
        self.scale = scale
        
    def __str__(self) -> str:
        return f"{type(self).__name__.upper()}({self.precision},{self.scale})"

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.precision}, {self.scale})"
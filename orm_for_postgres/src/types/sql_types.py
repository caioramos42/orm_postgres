class DBType(type):    
    def __str__(cls) -> str:
        return cls.__name__.upper()

class DBConstraint(type):
    def __str__(cls) -> str:
            return cls.__name__.upper()
    def __class_getitem__(cls, params):

        if not isinstance(params, tuple):
            cls.params = (params,)
        else:
            cls.params = params
        return cls

class PrimaryKey(DBConstraint): pass

class ForeignKey(DBConstraint): pass

class Nullable(DBConstraint): pass

class Identity(DBConstraint):
    def __str__(self) -> str:
        return f"GENERATED ALWAYS AS IDENTITY"

class Collumn:
    def __class_getitem__(cls, params):
        if not isinstance(params, tuple):
            cls.params = (params,)
        else:
            cls.params = params
        return cls

class Serial(metaclass=DBType): pass

class Money(metaclass=DBType): pass

class Xml(metaclass=DBType): pass

class BigInt(int, metaclass=DBType): pass

class Bit(metaclass=DBType): pass

class SmallInt(int, metaclass=DBType): pass

class Real(float, metaclass=DBType): pass

class Varchar(str, metaclass=DBType):
    def __init__(self, lenght: int):
        self.lenght: int = lenght
        
    def __str__(self) -> str:
        return f"{type(self).__name__.upper()}({self.lenght})"
    
    def __repr__(self) -> str:
        return f"{type(self).__name__.upper()}({self.lenght})"
    
    def __len__(self) -> int:
        return self.lenght

class Numeric(float, metaclass=DBType):
    def __init__(self, pressision: int, scale: int):
        self.precision = pressision
        self.scale = scale
        
    def __str__(self) -> str:
        return f"{type(self).__name__.upper()}({self.precision},{self.scale})"

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.precision}, {self.scale})"
from typing import Any, Optional
from dotenv import load_dotenv
from orm_for_postgres.src.constraints.constraints import Identity, PrimaryKey, Unique #, ForeignKey
from orm_for_postgres.src.decorators.classes.entity import Entity
from orm_for_postgres.src.decorators.functions.transactions import Transaction
from orm_for_postgres.src.decorators.functions.constraint import Constraint
from orm_for_postgres.src.decorators.functions.query import Query
#from orm_for_postgres.src.decorators.functions.transactions import Rollback
from orm_for_postgres.src.migrations.make_migration import make_migration
from orm_for_postgres.src.types.sql_types import BigInt, Collumn, Numeric, SmallInt
from datetime import datetime
load_dotenv()

@Entity
class FazendaTriste:
    id: PrimaryKey[Identity[int]]
    alqueres: BigInt
    money: Collumn[Numeric(1,2)]
    value: Identity[SmallInt]
    name : Optional[str] = "flamengooo"
    

    @Constraint(lambda c: (c.id > 0) & (c.id != 0))
    def id_bigger_then_zero():...

    @Constraint(lambda c: Unique(c.value))
    def value_unique():...


@Entity
class FazendaFeliz:
    id: PrimaryKey[Identity[BigInt]]
    name : Optional[str]
    value: Unique[SmallInt]
    data_now: datetime
    
    fazenda_triste_value_fk: Optional[FazendaTriste]
    
    @Constraint(lambda c: (c.id > 0) & (c.id != 0))
    def id_bigger_then_zero():...

    @Constraint(lambda c: Unique(c.value))
    def value_unique_fazenda_feliz():...
    
    @Query(
           "SELECT *",
           "FROM fazenda_feliz"
        )
    def get_all_farm(self) -> list[dict[str, Any]]:...

    @staticmethod
    @Query(
           "SELECT *",
           "FROM fazenda_feliz",
           "WHERE id = %s",
           "LIMIT 1"
        )
    def get_farm_by_id(id: int) -> list[dict[str, Any]]:...

    @staticmethod
    @Query(
           "SELECT *", 
           "FROM fazenda_feliz", 
           "WHERE name LIKE %s", 
           "LIMIT %s"
        )
    def get_farm_by_name_with_limit(name: str, limit: int) -> dict:...
    
    @staticmethod
    @Query(
        "INSERT INTO fazenda_feliz",
        "(name, value, data_now, fazenda_triste_value_fk)",
        "VALUES (%s, %s, %s, %s)"
    )
    def insert_farm(name: str, value: float, data_now: datetime, fazenda_triste_value_fk: Optional[FazendaTriste]) -> None:...
    
    @staticmethod
    @Query("DELETE FROM fazenda_feliz WHERE id = %s")
    def delete_farm(id: int) -> None:...
    
    @Query("UPDATE fazenda_feliz SET value = %s WHERE id = %s")
    def update_farm(self, value: str, id: int): ...

    @Query("SELECT * FROM fazenda_feliz WHERE id = %s")
    def find_farm(self, id: int): ...

    @Transaction(find_farm, update_farm)
    def new_transaction(self, id: int, value: int): ...
    
make_migration(FazendaFeliz)
make_migration(FazendaTriste)

#FazendaFeliz.insert_farm("Fazenda", 100.0, datetime.now(), None)
#FazendaFeliz.delete_farm(8)

# @Transaction
# class Transaction_test():
#     @staticmethod
#     @Query("SELECT * FROM fazenda WHERE id = %s LIMIT 1")
#     def get_farm_by_id(id: int) -> list[dict[str, Any]]:...
#     @staticmethod
#     @Query("SELECT * FROM fazenda WHERE nome LIKE %s LIMIT %s")
#     @Rollback(get_farm_by_id)
#     def get_farm_by_name_with_limit(name: str, limit: int) -> dict:...

# Transaction_test.execute()

print(FazendaFeliz.__query__)
ff = FazendaFeliz()
ff.new_transaction(9, 123)
print(FazendaFeliz.get_farm_by_name_with_limit('Fazenda%',1))


from typing import Any, Optional
from dotenv import load_dotenv
from orm_for_postgres.src.constraints.constraints import ForeignKey, Identity, PrimaryKey, Unique
from orm_for_postgres.src.decorators.classes.entity import Entity
from orm_for_postgres.src.decorators.classes.transaction import Transaction
from orm_for_postgres.src.decorators.functions.constraint import Constraint
from orm_for_postgres.src.decorators.functions.query import Query
from orm_for_postgres.src.decorators.functions.transactions import Rollback
from orm_for_postgres.src.migrations.make_migration import make_migration
from orm_for_postgres.src.types.sql_types import BigInt
from datetime import datetime

load_dotenv()

@Entity
class FazendaTriste:
    id: PrimaryKey[Identity[BigInt]]
    name : Optional[str]
    value: float

    @Constraint(lambda c: (c.id > 0) & (c.id != 0))
    def id_bigger_then_zero():...

    @Constraint(lambda c: Unique(c.value))
    def value_unique():...


@Entity
class FazendaFeliz:
    id: PrimaryKey[Identity[BigInt]]
    name : Optional[str]
    value: Unique[float]
    data_now: datetime
    fazenda_triste_id: Optional[FazendaTriste]
    
    # @Constraint(lambda c: ForeignKey(FazendaTriste, "id"))
    # def fazenda_triste_id_fk():...
    
    @Constraint(lambda c: (c.id > 0) & (c.id != 0))
    def id_bigger_then_zero():...

    # @Constraint(lambda c: Unique(c.value))
    # def value_unique():...
    
    @Query(
           "SELECT *",
           "FROM fazenda"
        )
    def get_all_farm() -> list[dict[str, Any]]:...

    @staticmethod
    @Query(
           "SELECT *",
           "FROM fazenda",
           "WHERE id = %s",
           "LIMIT 1"
        )
    def get_farm_by_id(id: int) -> list[dict[str, Any]]:...

    @staticmethod
    @Query(
           "SELECT *", 
           "FROM fazenda", 
           "WHERE nome LIKE %s", 
           "LIMIT %s"
        )
    def get_farm_by_name_with_limit(name: str, limit: int) -> dict:...
    
make_migration(FazendaFeliz)
make_migration(FazendaTriste)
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

#print(FazendaFeliz.__query__)
#print(FazendaFeliz.get_farm_by_name_with_limit('Fazenda%',1))


from functools import wraps
from typing import Any, Callable

from orm_for_postgres.src.decorators.functions.with_context import With_context
def Query(sql: str) -> Callable:
    """
        Decorator for make query for functions
        Example:
        
        @Query("SELECT * FROM table")
        def get_all_from_table() -> dict:...
        
        @Query(SELECT * FROM table WHERE id = %s LIMIT %s)
        def get_table_by_id_limitaded(id: int, limit: int) -> dict:...
    """
    def decorator(func: Callable) -> Callable:
        func.__query__ = sql
        func.__original__ = func
        @wraps(func)
        @With_context()
        def wrapper(ctx, *args, **kwargs) -> list[dict[str, Any]]:
            ctx.cursor.execute(sql if sql[-1] == ';' else sql + ';', args)
            return [dict(row) for row in ctx.cursor.fetchall()]
        wrapper.__query__ = sql
        wrapper.__original__ = func
        return wrapper
    return decorator


from functools import wraps
from typing import Any, Callable

from orm_for_postgres.src.decorators.functions.with_context import With_context
def Query(*sql: str) -> Callable:
    """
        Decorator for make query for functions
        Example:
        
        @Query("SELECT * FROM table")
        def get_all_from_table() -> dict:...
        
        @Query(SELECT * FROM table WHERE id = %s LIMIT %s)
        def get_table_by_id_limitaded(id: int, limit: int) -> dict:...
    """
    def decorator(func: Callable) -> Callable:
        func.__query = sql
        func.__original = func
        @wraps(func)
        @With_context()
        def wrapper(ctx, *args, **kwargs) -> list[dict[str, Any]]:
            query = " ".join(part.strip() for part in sql)
            ctx.cursor.execute(query if query[-1] == ';' else query + ';', args)
            return [dict(row) for row in ctx.cursor.fetchall()]
        wrapper.__query = sql
        wrapper.__original = func
        return wrapper
    return decorator


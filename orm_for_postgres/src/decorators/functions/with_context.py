from functools import wraps

from orm_for_postgres.src.context.context import Context


def With_context(database=None):
    """
    Decorator for load the context for make any request query for db
    Example:
    
        @With_context()
        def selector(ctx):
            ctx.cursor.execute("SELECT * FROM table")
            return [dict(row) for row in ctx.cursor.fetchall()]
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with Context(database) as ctx:
                return func(ctx, *args, **kwargs)
        return wrapper
    return decorator
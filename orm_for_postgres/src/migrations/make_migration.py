from orm_for_postgres.src.decorators.classes.base_entity import EntityBase
from pathlib import Path
import inspect
import os
from typing import Optional

import inspect
from pathlib import Path

def get_stack_call() -> Path:
    orm_root = Path(__file__).resolve().parents[3]

    for frame in inspect.stack()[1:]:
        caller_file = Path(frame.filename).resolve()

        if orm_root not in caller_file.parents:
            return caller_file.parent

    return Path.cwd()

migration_generic_path = os.path.join(get_stack_call())

def make_migration(table: type[EntityBase], migration_path: Optional[Path] = None, migration_name: Optional[str] = None):
    """
        Create a migration file with the table
    """
    if migration_path is None:
        migration_path = Path("migrations")
    if migration_name is None:
        migration_name = f"{table.__name__}_migration".lower()
    path = Path(migration_generic_path) / migration_path
    path.mkdir(parents=True, exist_ok=True)
    with open(f"{path}/{migration_name}.sql", "w") as f:
        f.write(table.get_query() + "\n")
        
        
        
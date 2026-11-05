import unittest
from typing import Optional

from orm_for_postgres.src.constraints.constraints import Identity, PrimaryKey
from orm_for_postgres.src.decorators.classes.entity import Entity


class TestEntityDefaults(unittest.TestCase):
    def test_python_field_defaults_are_added_to_ddl(self):
        @Entity
        class Settings:
            id: PrimaryKey[Identity[int]]
            title: str = "O'Brien"
            retries: int = 3
            enabled: bool = True
            config: dict = {"theme": "dark"}

        self.assertEqual(
            Settings.__query__,
            "CREATE TABLE IF NOT EXISTS settings(\n"
            "    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n"
            "    title TEXT NOT NULL DEFAULT 'O''Brien',\n"
            "    retries INT NOT NULL DEFAULT 3,\n"
            "    enabled BOOLEAN NOT NULL DEFAULT TRUE,\n"
            "    config JSON NOT NULL DEFAULT '{\"theme\":\"dark\"}'\n"
            ");",
        )

    def test_nullable_none_default_is_emitted_as_default_null(self):
        @Entity
        class OptionalSettings:
            name: Optional[str] = None

        self.assertIn("name TEXT DEFAULT NULL", OptionalSettings.__query__)

    def test_none_default_on_non_nullable_column_is_rejected(self):
        with self.assertRaisesRegex(TypeError, "default None requires Optional"):
            @Entity
            class InvalidSettings:
                name: str = None

    def test_identity_column_cannot_have_a_python_default(self):
        with self.assertRaisesRegex(TypeError, "identity columns cannot have a default"):
            @Entity
            class InvalidIdentity:
                id: PrimaryKey[Identity[int]] = 10

    def test_unsupported_default_type_is_rejected(self):
        with self.assertRaisesRegex(TypeError, "default value of type object is not supported"):
            @Entity
            class Unsupported:
                value: str = object()

    def test_inherited_field_default_is_preserved(self):
        class BaseSettings:
            retries: int = 5

        @Entity
        class ChildSettings(BaseSettings):
            retries: int

        self.assertIn("retries INT NOT NULL DEFAULT 5", ChildSettings.__query__)


if __name__ == "__main__":
    unittest.main()

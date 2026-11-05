import unittest
from datetime import datetime
from typing import Annotated, Optional, Union, get_args, get_origin

from orm_for_postgres.src.constraints.constraints import DBConstraint, ForeignKey, Identity, Nullable, PrimaryKey, Unique, get_column_sql, parse_column
from orm_for_postgres.src.decorators.classes.entity import Entity
from orm_for_postgres.src.decorators.functions.constraint import Constraint

# Ajuste este import para o(s) módulo(s) onde seu código está.



class TestSubscript(unittest.TestCase):
    def test_returns_annotated_with_marker(self):
        ann = PrimaryKey[int]
        self.assertIs(get_origin(ann), Annotated)
        base, marker = get_args(ann)
        self.assertIs(base, int)
        self.assertIsInstance(marker, PrimaryKey)

    def test_each_subscript_is_independent(self):
        a, b = PrimaryKey[int], PrimaryKey[str]
        self.assertIs(get_args(a)[0], int)
        self.assertIs(get_args(b)[0], str)
        self.assertIsNot(get_args(a)[1], get_args(b)[1])

    def test_nested_markers_are_flattened(self):
        base, *markers = get_args(PrimaryKey[Identity[int]])
        self.assertIs(base, int)
        self.assertEqual([type(m) for m in markers], [Identity, PrimaryKey])

    def test_foreign_key_keeps_reference(self):
        @Entity
        class Fazenda:
            id: PrimaryKey[int]

        marker = get_args(ForeignKey[int, Fazenda])[1]
        self.assertIs(marker.reference, Fazenda)
        self.assertEqual((marker.table, marker.reference_column), ("fazenda", "id"))

    def test_foreign_key_requires_reference(self):
        with self.assertRaises(TypeError):
            ForeignKey[int]

    def test_foreign_key_invalid_reference(self):
        for bad in ("fazenda", "a.b.c", "", "a.", ".b"):
            with self.subTest(ref=bad):
                with self.assertRaises(TypeError):
                    ForeignKey[int, bad]

    def test_extra_args_rejected_where_not_supported(self):
        with self.assertRaises(TypeError):
            PrimaryKey[int, "x"]

    def test_markers_are_db_constraints(self):
        for cls in (PrimaryKey, Unique, Identity, Nullable):
            with self.subTest(cls=cls.__name__):
                self.assertIsInstance(get_args(cls[int])[1], DBConstraint)


class TestParseColumn(unittest.TestCase):
    def test_plain_type(self):
        self.assertEqual(parse_column(int), (int, False, []))

    def test_optional(self):
        base, nullable, markers = parse_column(Optional[int])
        self.assertEqual((base, nullable, markers), (int, True, []))

    def test_pipe_none(self):
        self.assertEqual(parse_column(int | None)[:2], (int, True))

    def test_optional_around_marker(self):
        base, nullable, markers = parse_column(Optional[Unique[str]])
        self.assertIs(base, str)
        self.assertTrue(nullable)
        self.assertIsInstance(markers[0], Unique)

    def test_marker_around_optional(self):
        base, nullable, markers = parse_column(Unique[Optional[str]])
        self.assertIs(base, str)
        self.assertTrue(nullable)
        self.assertIsInstance(markers[0], Unique)

    def test_non_optional_union_rejected(self):
        for bad in (Union[int, str], Union[int, str, None]):
            with self.subTest(ann=bad):
                with self.assertRaises(TypeError):
                    parse_column(bad)


class TestColumnSql(unittest.TestCase):
    def test_not_null_by_default(self):
        self.assertEqual(get_column_sql("id", int), "id INT NOT NULL")

    def test_optional_is_nullable(self):
        self.assertEqual(get_column_sql("name", Optional[str]), "name TEXT")

    def test_pipe_none_is_nullable(self):
        self.assertEqual(get_column_sql("name", str | None), "name TEXT")

    def test_nullable_marker(self):
        self.assertEqual(get_column_sql("name", Nullable[str]), "name TEXT")

    def test_primary_key_implies_not_null_without_repeating_it(self):
        self.assertEqual(get_column_sql("id", PrimaryKey[int]), "id INT PRIMARY KEY")

    def test_unique(self):
        self.assertEqual(get_column_sql("name", Unique[str]), "name TEXT NOT NULL UNIQUE")

    def test_optional_unique(self):
        self.assertEqual(get_column_sql("name", Optional[Unique[str]]), "name TEXT UNIQUE")

    def test_identity(self):
        self.assertEqual(
            get_column_sql("id", Identity[int]),
            "id INT GENERATED ALWAYS AS IDENTITY",
        )

    def test_primary_key_identity(self):
        self.assertEqual(
            get_column_sql("id", PrimaryKey[Identity[int]]),
            "id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY",
        )

    def test_foreign_key(self):
        @Entity
        class Dono:
            id: PrimaryKey[int]

        self.assertEqual(
            get_column_sql("dono_id", ForeignKey[int, Dono]),
            "dono_id INT NOT NULL REFERENCES dono(id)",
        )

    def test_optional_foreign_key(self):
        @Entity
        class Dono:
            id: PrimaryKey[int]

        self.assertEqual(
            get_column_sql("dono_id", Optional[ForeignKey[int, Dono]]),
            "dono_id INT REFERENCES dono(id)",
        )

    def test_nullable_primary_key_is_rejected(self):
        for ann in (Optional[PrimaryKey[int]], Nullable[PrimaryKey[int]], PrimaryKey[Optional[int]]):
            with self.subTest(ann=ann):
                with self.assertRaises(TypeError):
                    get_column_sql("id", ann)

    def test_nullable_identity_is_rejected(self):
        with self.assertRaises(TypeError):
            get_column_sql("id", Optional[Identity[int]])


class TestEntity(unittest.TestCase):
    def test_full_entity(self):
        @Entity
        class Dono:
            id: PrimaryKey[int]

        @Entity
        class Fazenda:
            id: PrimaryKey[Identity[int]]
            name: Unique[str]
            owner: Optional[str]
            value: float
            data_now: datetime
            dono_id: ForeignKey[int, Dono]

        expected = (
            "CREATE TABLE IF NOT EXISTS fazenda(\n"
            "    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n"
            "    name TEXT NOT NULL UNIQUE,\n"
            "    owner TEXT,\n"
            "    value DOUBLE PRECISION NOT NULL,\n"
            "    data_now DATE NOT NULL,\n"
            "    dono_id INT NOT NULL REFERENCES dono(id)\n"
            ");"
        )
        self.assertEqual(Fazenda.__query__, expected)

    def test_nullable_primary_key_fails_at_class_definition(self):
        with self.assertRaises(TypeError):
            @Entity
            class Ruim:
                id: Optional[PrimaryKey[int]]

    def test_column_and_table_constraints_together(self):
        @Entity
        class Produto:
            id: PrimaryKey[int]
            name: str
            value: float

            @staticmethod
            @Constraint(lambda c: c.value >= 0)
            def value_not_negative(): ...

            @staticmethod
            @Constraint(lambda c: Unique(c.name, c.value))
            def name_value_unique(): ...

        expected = (
            "CREATE TABLE IF NOT EXISTS produto(\n"
            "    id INT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,\n"
            "    name TEXT NOT NULL,\n"
            "    value DOUBLE PRECISION NOT NULL,\n"
            "    CONSTRAINT value_not_negative CHECK (value >= 0),\n"
            "    CONSTRAINT name_value_unique UNIQUE (name, value)\n"
            ");"
        )
        self.assertEqual(Produto.__query__, expected)

    def test_composite_primary_key_via_table_constraint(self):
        @Entity
        class Par:
            a: int
            b: int

            @staticmethod
            @Constraint(lambda c: PrimaryKey(c.a, c.b))
            def pk(): ...

        self.assertIn("CONSTRAINT pk PRIMARY KEY (a, b)", Par.__query__)

    def test_column_only_markers_are_rejected_in_constraint_decorator(self):
        for marker in (
            lambda c: Identity(),
            lambda c: ForeignKey(int),
            lambda c: Nullable(),
        ):
            with self.subTest(marker=marker):
                with self.assertRaises(TypeError):
                    @Constraint(marker)
                    def x(): ...


class TestStr(unittest.TestCase):
    def test_str_of_markers(self):
        self.assertEqual(str(PrimaryKey()), "PRIMARY KEY")
        self.assertEqual(str(Unique()), "UNIQUE")
        self.assertEqual(str(Identity()), "GENERATED ALWAYS AS IDENTITY")
        @Entity
        class Fazenda:
            id: PrimaryKey[int]

        self.assertEqual(str(ForeignKey(Fazenda)), "REFERENCES fazenda(id)")

    def test_str_of_table_level(self):
        self.assertEqual(str(PrimaryKey("a", "b")), "PRIMARY KEY (a, b)")


if __name__ == "__main__":
    unittest.main()
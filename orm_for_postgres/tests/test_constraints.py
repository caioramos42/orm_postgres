import unittest
from datetime import datetime

from orm_for_postgres.src.decorators.classes.entity import Entity
from orm_for_postgres.src.decorators.functions.constraint import Constraint, _strip_outer_parens
from orm_for_postgres.src.dls.constraint import _ColumnProxy, ConstraintColumn, ConstraintExpression, _literal

class TestLiteral(unittest.TestCase):
    def test_int(self):
        self.assertEqual(_literal(5), "5")

    def test_float(self):
        self.assertEqual(_literal(1.5), "1.5")

    def test_string_is_quoted(self):
        self.assertEqual(_literal("abc"), "'abc'")

    def test_string_escapes_single_quote(self):
        self.assertEqual(_literal("o'neil"), "'o''neil'")

    def test_none_is_null(self):
        self.assertEqual(_literal(None), "NULL")


class TestConstraintColumn(unittest.TestCase):
    def setUp(self):
        self.col = ConstraintColumn("id")

    def test_operators(self):
        cases = {
            "gt": (self.col > 0, "id > 0"),
            "lt": (self.col < 10, "id < 10"),
            "ge": (self.col >= 1, "id >= 1"),
            "le": (self.col <= 9, "id <= 9"),
            "eq": (self.col == 3, "id = 3"),
            "ne": (self.col != 0, "id <> 0"),
        }
        for name, (expr, expected) in cases.items():
            with self.subTest(op=name):
                self.assertIsInstance(expr, ConstraintExpression)
                self.assertEqual(str(expr), expected)

    def test_string_value(self):
        self.assertEqual(str(ConstraintColumn("name") == "abc"), "name = 'abc'")

    def test_string_value_with_quote_is_escaped(self):
        self.assertEqual(str(ConstraintColumn("name") == "a'b"), "name = 'a''b'")

    def test_column_is_hashable(self):
        self.assertIsNotNone(hash(self.col))


class TestConstraintExpression(unittest.TestCase):
    def setUp(self):
        self.a = ConstraintExpression("a > 1")
        self.b = ConstraintExpression("b < 2")
        self.c = ConstraintExpression("c = 3")

    def test_and(self):
        self.assertEqual(str(self.a & self.b), "(a > 1 AND b < 2)")

    def test_or(self):
        self.assertEqual(str(self.a | self.b), "(a > 1 OR b < 2)")

    def test_nested(self):
        self.assertEqual(
            str((self.a & self.b) | self.c),
            "((a > 1 AND b < 2) OR c = 3)",
        )


class TestColumnProxy(unittest.TestCase):
    def test_any_attribute_becomes_column(self):
        col = _ColumnProxy().anything
        self.assertIsInstance(col, ConstraintColumn)
        self.assertEqual(col.name, "anything")


class TestStripOuterParens(unittest.TestCase):
    def test_no_parens(self):
        self.assertEqual(_strip_outer_parens("id > 0"), "id > 0")

    def test_single_outer_pair(self):
        self.assertEqual(_strip_outer_parens("(id > 0 AND id <> 0)"), "id > 0 AND id <> 0")

    def test_multiple_outer_pairs(self):
        self.assertEqual(_strip_outer_parens("((a > 1))"), "a > 1")

    def test_first_and_last_do_not_match(self):
        sql = "(a > 1) OR (b < 2)"
        self.assertEqual(_strip_outer_parens(sql), sql)

    def test_keeps_inner_parens(self):
        self.assertEqual(
            _strip_outer_parens("((a > 1 AND b < 2) OR c = 3)"),
            "(a > 1 AND b < 2) OR c = 3",
        )

    def test_empty_string(self):
        self.assertEqual(_strip_outer_parens(""), "")


class TestConstraintDecorator(unittest.TestCase):
    def test_returns_original_function(self):
        def fn(): ...
        decorated = Constraint(lambda c: c.id > 0)(fn)
        self.assertIs(decorated, fn)

    def test_simple_expression(self):
        @Constraint(lambda c: c.id > 0)
        def id_positive(): ...

        self.assertEqual(id_positive.__constraint__, "CONSTRAINT id_positive CHECK (id > 0)")

    def test_and_expression_has_no_double_parens(self):
        @Constraint(lambda c: (c.id > 0) & (c.id != 0))
        def id_check(): ...

        self.assertEqual(
            id_check.__constraint__,
            "CONSTRAINT id_check CHECK (id > 0 AND id <> 0)",
        )

    def test_or_expression(self):
        @Constraint(lambda c: (c.a > 1) | (c.b < 2))
        def either(): ...

        self.assertEqual(either.__constraint__, "CONSTRAINT either CHECK (a > 1 OR b < 2)")

    def test_mixed_and_or_keeps_needed_parens(self):
        @Constraint(lambda c: ((c.a > 1) & (c.b < 2)) | (c.c == 3))
        def mixed(): ...

        self.assertEqual(
            mixed.__constraint__,
            "CONSTRAINT mixed CHECK ((a > 1 AND b < 2) OR c = 3)",
        )

    def test_constraint_name_is_function_name(self):
        @Constraint(lambda c: c.value >= 0)
        def value_not_negative(): ...

        self.assertTrue(value_not_negative.__constraint__.startswith("CONSTRAINT value_not_negative "))

    def test_string_comparison(self):
        @Constraint(lambda c: c.name != "")
        def name_not_empty(): ...

        self.assertEqual(
            name_not_empty.__constraint__,
            "CONSTRAINT name_not_empty CHECK (name <> '')",
        )


class TestEntityWithConstraints(unittest.TestCase):
    def test_single_constraint_in_create_table(self):
        @Entity
        class Fazenda:
            id: int
            name: str

            @staticmethod
            @Constraint(lambda c: c.id > 0)
            def id_positive(): ...

        self.assertIn("CONSTRAINT id_positive CHECK (id > 0)", Fazenda.__query__)
        self.assertEqual(Fazenda.__constraints__, ["CONSTRAINT id_positive CHECK (id > 0)"])

    def test_full_query(self):
        @Entity
        class Fazendafeliz:
            id: int
            name: str
            value: float
            data_now: datetime

            @staticmethod
            @Constraint(lambda c: (c.id > 0) & (c.id != 0))
            def id_bigger_then_zero(): ...

        expected = (
            "CREATE TABLE IF NOT EXISTS fazendafeliz(\n"
            "    id INT,\n"
            "    name TEXT,\n"
            "    value DOUBLE PRECISION,\n"
            "    data_now DATE,\n"
            "    CONSTRAINT id_bigger_then_zero CHECK (id > 0 AND id <> 0)\n"
            ");"
        )
        self.assertEqual(Fazendafeliz.__query__, expected)

    def test_multiple_constraints(self):
        @Entity
        class Produto:
            id: int
            value: float

            @staticmethod
            @Constraint(lambda c: c.id > 0)
            def id_positive(): ...

            @staticmethod
            @Constraint(lambda c: c.value >= 0)
            def value_not_negative(): ...

        self.assertEqual(len(Produto.__constraints__), 2)
        self.assertIn("CONSTRAINT id_positive CHECK (id > 0)", Produto.__query__)
        self.assertIn("CONSTRAINT value_not_negative CHECK (value >= 0)", Produto.__query__)

    def test_constraints_come_after_columns(self):
        @Entity
        class Item:
            id: int

            @staticmethod
            @Constraint(lambda c: c.id > 0)
            def id_positive(): ...

        self.assertLess(
            Item.__query__.index("id INT"),
            Item.__query__.index("CONSTRAINT"),
        )

    def test_entity_without_constraints(self):
        @Entity
        class Simples:
            id: int
            name: str

        self.assertEqual(Simples.__constraints__, [])
        self.assertNotIn("CONSTRAINT", Simples.__query__)
        self.assertEqual(
            Simples.__query__,
            "CREATE TABLE IF NOT EXISTS simples(\n    id INT,\n    name TEXT\n);",
        )

    def test_works_without_staticmethod(self):
        @Entity
        class Plain:
            id: int

            @Constraint(lambda c: c.id > 0)
            def id_positive(self): ...

        self.assertIn("CONSTRAINT id_positive CHECK (id > 0)", Plain.__query__)

    def test_ignores_methods_without_constraint(self):
        @Entity
        class Misto:
            id: int

            @staticmethod
            def helper(): ...

            @staticmethod
            @Constraint(lambda c: c.id > 0)
            def id_positive(): ...

        self.assertEqual(len(Misto.__constraints__), 1)

    def test_constraints_are_not_shared_between_entities(self):
        @Entity
        class A:
            id: int

            @staticmethod
            @Constraint(lambda c: c.id > 0)
            def a_check(): ...

        @Entity
        class B:
            id: int

        self.assertEqual(len(A.__constraints__), 1)
        self.assertEqual(B.__constraints__, [])


class TestRegex(unittest.TestCase):
    def setUp(self):
        self.col = ConstraintColumn("email")

    def test_operators(self):
        cases = {
            "regex": (self.col.regex("^a"), "email ~ '^a'"),
            "iregex": (self.col.iregex("^a"), "email ~* '^a'"),
            "not_regex": (self.col.not_regex("^a"), "email !~ '^a'"),
            "not_iregex": (self.col.not_iregex("^a"), "email !~* '^a'"),
        }
        for name, (expr, expected) in cases.items():
            with self.subTest(op=name):
                self.assertIsInstance(expr, ConstraintExpression)
                self.assertEqual(str(expr), expected)

    def test_backslash_is_preserved(self):
        self.assertEqual(str(self.col.regex(r"^\d+$")), r"email ~ '^\d+$'")

    def test_single_quote_in_pattern_is_escaped(self):
        self.assertEqual(str(self.col.regex("o'neil")), "email ~ 'o''neil'")

    def test_non_string_pattern_raises(self):
        for bad in (123, None, b"abc"):
            with self.subTest(pattern=bad):
                with self.assertRaises(TypeError):
                    self.col.regex(bad)

    def test_combined_with_other_expressions(self):
        expr = self.col.regex("@") & (ConstraintColumn("id") > 0)
        self.assertEqual(str(expr), "(email ~ '@' AND id > 0)")

    def test_in_constraint_decorator(self):
        @Constraint(lambda c: c.email.regex(r"^[^@]+@[^@]+$"))
        def email_valid(): ...

        self.assertEqual(
            email_valid.__constraint__,
            "CONSTRAINT email_valid CHECK (email ~ '^[^@]+@[^@]+$')",
        )

    def test_regex_in_entity_query(self):
        @Entity
        class Usuario:
            id: int
            name: str

            @staticmethod
            @Constraint(lambda c: c.name.iregex("^[a-z ]+$") & (c.id > 0))
            def name_valid(): ...

        self.assertIn(
            "CONSTRAINT name_valid CHECK (name ~* '^[a-z ]+$' AND id > 0)",
            Usuario.__query__,
        )


if __name__ == "__main__":
    unittest.main()
import unittest

from orm_for_postgres.src.decorators.classes.entity import Entity
from orm_for_postgres.src.types.sql_types import *

class TestCreateTable(unittest.TestCase):
    def test_text_type(self):
        @Entity
        class test_class:
            name: str
        
        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name TEXT NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )
        
    def test_int_type(self):
        @Entity
        class test_class:
            name: int
        
        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name INT NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )
        
    def test_json_type(self):
        @Entity
        class test_class:
            name: dict
        
        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name JSON NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )
        
    def test_real_type(self):
        @Entity
        class test_class:
            name: Real
        
        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name DOUBLE PRECISION NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )
        
    def test_double_type(self):
        @Entity
        class test_class:
            name: float
        
        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name DOUBLE PRECISION NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )
        
    def test_numeric_type(self):
        @Entity
        class test_class:
            name: Numeric(1,2)
        
        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name NUMERIC(1,2) NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )

    def test_wrapped_parameterized_types(self):
        @Entity
        class test_class:
            name: Collumn[Varchar(50)]
            value: Collumn[Numeric(10, 2)]

        self.assertEqual(
            test_class.__query__,
            "CREATE TABLE IF NOT EXISTS test_class(\n"
            "    id SERIAL,\n"
            "    name VARCHAR(50) NOT NULL,\n"
            "    value NUMERIC(10,2) NOT NULL,\n"
            "    PRIMARY KEY (id)\n"
            ");",
        )
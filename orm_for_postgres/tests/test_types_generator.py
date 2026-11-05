import json
import unittest

from orm_for_postgres.src.types.checkers import get_sql_type
from orm_for_postgres.src.types.sql_types import *

class TestTypeSqlConversors(unittest.TestCase):
    def test_text_type(self):
        sql_type = get_sql_type('var_name', str)
        self.assertEqual(sql_type, 'var_name TEXT')

    def test_int_type(self):
        sql_type = get_sql_type('var_name', int)
        self.assertEqual(sql_type, 'var_name INT')    

    def test_json_type(self):
        sql_type = get_sql_type('var_name', dict)
        self.assertEqual(sql_type, 'var_name JSON')

    def test_numeric_type(self):
        sql_type = get_sql_type('var_name', Numeric(1,2))
        self.assertEqual(sql_type, 'var_name NUMERIC(1,2)')

    def test_varchar_type(self):
        sql_type = get_sql_type('var_name', Varchar(50))
        self.assertEqual(sql_type, 'var_name VARCHAR(50)')

    def test_column_wrapper_unwraps_parameterized_type(self):
        sql_type = get_sql_type('var_name', Collumn[Numeric(1, 2)])
        self.assertEqual(sql_type, 'var_name NUMERIC(1,2)')

    def test_column_wrapper_unwraps_builtin_type(self):
        sql_type = get_sql_type('var_name', Collumn[str])
        self.assertEqual(sql_type, 'var_name TEXT')

    def test_bigint_type(self):
        sql_type = get_sql_type('var_name', BigInt)
        self.assertEqual(sql_type, 'var_name BIGINT')
        
if __name__ == '__main__':
    unittest.main()
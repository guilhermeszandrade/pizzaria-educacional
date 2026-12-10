import unittest
from app.utils import digits, valid_cpf, safe_int, money


class UtilityTests(unittest.TestCase):
    def test_digits_removes_formatting(self):
        self.assertEqual(digits('(11) 99999-9999'), '11999999999')

    def test_valid_cpf(self):
        self.assertTrue(valid_cpf('529.982.247-25'))
        self.assertFalse(valid_cpf('111.111.111-11'))
        self.assertFalse(valid_cpf('123'))

    def test_safe_int_bounds(self):
        self.assertEqual(safe_int('3', default=1), 3)
        self.assertEqual(safe_int('100', default=1), 1)

    def test_money_rounds_to_cents(self):
        self.assertEqual(str(money('12.345')), '12.35')


if __name__ == '__main__':
    unittest.main()

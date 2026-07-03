"""
tests/test_core.py

Unit tests for the modules least dependent on interactive UI: validation,
encryption, hashing, and the tax calculation engine.

Run with:  python3 -m pytest tests/ -v
"""

from __future__ import annotations

import pytest

from security.validation import (
    validate_kra_pin, validate_national_id, validate_phone, validate_email,
    validate_tax_year, sanitize_filename,
)
from security.encryption import encryption_manager
from security.hashing import hash_text, hash_file
from tax.calculations import calculate_paye, calculate_rental_tax, calculate_business_tax, estimate_penalty_and_interest


class TestValidation:
    def test_valid_kra_pin(self):
        ok, _ = validate_kra_pin("A012345678Z")
        assert ok

    def test_invalid_kra_pin(self):
        ok, _ = validate_kra_pin("NOTAPIN")
        assert not ok

    def test_valid_national_id(self):
        ok, _ = validate_national_id("12345678")
        assert ok

    def test_invalid_national_id_too_short(self):
        ok, _ = validate_national_id("123")
        assert not ok

    def test_valid_phone_formats(self):
        for phone in ("0712345678", "+254712345678", "254712345678"):
            ok, _ = validate_phone(phone)
            assert ok, phone

    def test_invalid_phone(self):
        ok, _ = validate_phone("12345")
        assert not ok

    def test_valid_email(self):
        ok, _ = validate_email("someone@example.com")
        assert ok

    def test_invalid_email(self):
        ok, _ = validate_email("not-an-email")
        assert not ok

    def test_tax_year_bounds(self):
        ok, _ = validate_tax_year("2025")
        assert ok
        ok, _ = validate_tax_year("1800")
        assert not ok

    def test_sanitize_filename_strips_path_traversal(self):
        result = sanitize_filename("../../etc/passwd")
        assert "/" not in result
        assert ".." not in result


class TestEncryption:
    def test_round_trip(self):
        original = "sensitive-value-12345"
        token = encryption_manager.encrypt(original)
        assert token != original
        assert encryption_manager.decrypt(token) == original

    def test_empty_string_handled(self):
        assert encryption_manager.encrypt("") == ""
        assert encryption_manager.decrypt("") == ""


class TestHashing:
    def test_hash_text_deterministic(self):
        assert hash_text("hello") == hash_text("hello")
        assert hash_text("hello") != hash_text("world")

    def test_hash_file(self, tmp_path):
        f = tmp_path / "sample.txt"
        f.write_text("test content")
        digest = hash_file(f)
        assert len(digest) == 64  # SHA-256 hex length


class TestTaxCalculations:
    def test_paye_zero_income(self):
        result = calculate_paye(gross_pay=0)
        assert result.paye_payable == 0

    def test_paye_positive_income(self):
        result = calculate_paye(gross_pay=100_000)
        assert result.paye_payable > 0
        assert result.net_pay < result.gross_pay

    def test_paye_relief_reduces_tax(self):
        no_insurance = calculate_paye(gross_pay=100_000, insurance_premium=0)
        with_insurance = calculate_paye(gross_pay=100_000, insurance_premium=5000)
        assert with_insurance.paye_payable <= no_insurance.paye_payable

    def test_rental_tax(self):
        result = calculate_rental_tax(1_200_000)
        assert result.tax_payable == pytest.approx(1_200_000 * 0.075)

    def test_business_tax_tot_eligible(self):
        result = calculate_business_tax(turnover_annual=2_000_000, income=800_000, expenses=500_000)
        assert result.is_tot_eligible
        assert result.net_profit == 300_000

    def test_business_tax_not_tot_eligible(self):
        result = calculate_business_tax(turnover_annual=30_000_000, income=10_000_000, expenses=6_000_000)
        assert not result.is_tot_eligible
        assert result.turnover_tax_payable == 0.0

    def test_penalty_estimate_no_delay(self):
        result = estimate_penalty_and_interest(principal_tax=10_000, months_late=0)
        assert result.penalty == 0.0
        assert result.interest == 0.0

    def test_penalty_estimate_with_delay(self):
        result = estimate_penalty_and_interest(principal_tax=10_000, months_late=2)
        assert result.penalty > 0
        assert result.interest > 0
        assert result.total_due > result.principal_tax

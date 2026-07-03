"""
tests/seed_sample_data.py

Populates the database with a few sample taxpayer profiles and a sample
NIL return, purely for demonstration/testing purposes. Run with:

    python3 -m tests.seed_sample_data

This is safe to run multiple times -- it skips profiles whose PIN already
exists.
"""

from __future__ import annotations

from database.repository import profile_repo, TaxpayerProfile
from tax.nil_return import NilReturnInput, process_nil_return

SAMPLE_PROFILES = [
    dict(full_name="Amina Yusuf", kra_pin="A012345678Z", national_id="23456789",
         phone="0712345678", email="amina.yusuf@example.com", county="Mombasa",
         address="P.O. Box 100, Mombasa", employer="Coastal Traders Ltd"),
    dict(full_name="Brian Otieno", kra_pin="B098765432K", national_id="34567890",
         phone="0722334455", email="brian.otieno@example.com", county="Kisumu",
         address="P.O. Box 200, Kisumu", employer=""),
    dict(full_name="Grace Wanjiru", kra_pin="C111222333D", national_id="45678901",
         phone="0733445566", email="grace.wanjiru@example.com", county="Nairobi",
         address="P.O. Box 300, Nairobi", employer="Wanjiru Enterprises"),
]


def seed() -> None:
    created = 0
    for data in SAMPLE_PROFILES:
        exists, _ = profile_repo.find_by_pin(data["kra_pin"])
        if exists:
            print(f"Skipping {data['full_name']} -- profile already exists.")
            continue
        profile_id = profile_repo.create(TaxpayerProfile(id=None, **data))
        created += 1
        print(f"Created profile: {data['full_name']} ({data['kra_pin']}) -- id={profile_id}")

        if data["full_name"] == "Brian Otieno":
            summary = process_nil_return(
                profile_id,
                NilReturnInput(
                    full_name=data["full_name"], kra_pin=data["kra_pin"], tax_year="2025",
                    declaration_reason="Between jobs for the full tax year.",
                ),
            )
            print(f"  Sample NIL return generated: {summary['pdf_path']}")

    print(f"\nDone. {created} new sample profile(s) created.")


if __name__ == "__main__":
    seed()

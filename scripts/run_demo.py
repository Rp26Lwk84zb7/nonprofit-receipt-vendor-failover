import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.receipt_service import DonorReceiptRequest, create_receipt, environment_client


def main() -> None:
    recipient = os.environ["RECIPIENT_EMAIL"]
    receipt = create_receipt(
        DonorReceiptRequest(
            donor_name="Mina Chen",
            donor_email=recipient,
            amount_usd=35.0,
            campaign="School meals",
        ),
        environment_client(),
    )
    print(f"Receipt for {receipt.donor_email}: ${receipt.amount_usd:.2f}")
    print(receipt.message)


if __name__ == "__main__":
    main()

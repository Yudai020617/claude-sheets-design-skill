#!/usr/bin/env python3
"""Minimal Google auth helper using a Service Account JSON in GOOGLE_SA_KEY env var."""
import json
import os

from google.oauth2 import service_account

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def get_credentials(scopes=None):
    sa_json = os.environ.get("GOOGLE_SA_KEY")
    if not sa_json:
        raise RuntimeError(
            "GOOGLE_SA_KEY environment variable not set. "
            "Set it to the JSON content of your Service Account key."
        )
    return service_account.Credentials.from_service_account_info(
        json.loads(sa_json), scopes=scopes or SCOPES
    )


if __name__ == "__main__":
    c = get_credentials()
    print(f"SA: {c.service_account_email}")

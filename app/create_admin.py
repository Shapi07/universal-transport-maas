"""Provision a local administrator with an interactive password prompt."""

from getpass import getpass

from app.database import get_db_context, init_db
from app.services.auth import create_administrator


def main():
    name = input("Administrator name: ")
    email = input("Administrator email: ")
    password = getpass("Password: ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    init_db()
    try:
        with get_db_context() as db:
            create_administrator(db, name, email, password)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("Administrator created.")


if __name__ == "__main__":
    main()

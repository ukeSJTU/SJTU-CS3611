import argparse
import asyncio
import os
import sys
from typing import Sequence

import aiosqlite


async def clear_all_tables(db_path: str) -> None:
    """Connect to the SQLite database and delete all rows from user-defined tables.

    Args:
        db_path: The path to the SQLite database file.
    """
    db_path = os.path.abspath(db_path)
    if not os.path.exists(db_path):
        print(f"ERROR: Database file not found at {db_path}")
        return

    print("*" * 100)
    print("This script only clears the data inside current database file.")
    print(
        f"To clear the schema, please directly delete the database file: rm -f {db_path}"
    )
    print("*" * 100)

    try:
        async with aiosqlite.connect(db_path) as db:
            # Get all user-defined table names
            cursor = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            )
            tables = await cursor.fetchall()
            table_names = [table[0] for table in tables]

            if not table_names:
                print(f"No user-defined tables found in the database: {db_path}")
                return

            print(f"Found tables: {', '.join(table_names)}")
            print(
                f"WARNING: This script will delete ALL data from the tables in {db_path}."
            )

            # Ask for confirmation
            confirm = input("Are you sure you want to proceed? (y/n): ").strip().lower()
            if confirm != "y":
                print("Operation cancelled by the user.")
                return

            # Temporarily disable foreign key constraints
            await db.execute("PRAGMA foreign_keys = OFF")
            print("Disabled foreign key constraints.")

            for table_name in table_names:
                try:
                    await db.execute(f"DELETE FROM {table_name}")
                    print(f"Successfully deleted all data from table: {table_name}")
                except Exception as e:
                    print(f"ERROR: Could not delete data from table {table_name}: {e}")

            # Re-enable foreign key constraints
            await db.execute("PRAGMA foreign_keys = ON")
            print("Re-enabled foreign key constraints.")

            await db.commit()
            print(f"All data cleared from tables in {db_path}")

    except aiosqlite.Error as e:
        print(f"ERROR: An error occurred with the database operation: {e}")
    except Exception as e:
        print(f"ERROR: An unexpected error occurred: {e}")


async def main(args: Sequence[str] | None = None) -> None:
    """Parse command-line arguments and initiate the database clearing process.

    Args:
        args: Command-line arguments.
    """
    parser = argparse.ArgumentParser(
        description="Clear all data from an SQLite database."
    )
    parser.add_argument(
        "--db_path",
        type=str,
        default="./chat_server.db",
        help="Path to the SQLite database file (default: ./chat_server.db)",
    )
    parsed_args = parser.parse_args(args)

    await clear_all_tables(parsed_args.db_path)


if __name__ == "__main__":
    if sys.platform == "win32" and sys.version_info >= (3, 8):
        # Necessary for `aiosqlite` on Windows with Python 3.8+
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())

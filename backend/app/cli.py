import argparse
import asyncio
import getpass
import sys
from sqlalchemy import func, select
from app.db.session import AsyncSessionLocal
from app.models.user import User, UserRole
from app.core.security import hash_password


async def make_admin(email: str):
    async with AsyncSessionLocal() as session:
        normalized = email.strip().lower()
        result = await session.execute(select(User).where(User.email == normalized))
        user = result.scalar_one_or_none()
        if not user:
            print(f"Error: User with email '{email}' not found.", file=sys.stderr)
            sys.exit(1)
        user.role = UserRole.ADMIN.value
        await session.commit()
        print(f"Success: User '{user.name}' ({user.email}) is now an ADMIN.")


async def remove_admin(email: str):
    async with AsyncSessionLocal() as session:
        normalized = email.strip().lower()
        result = await session.execute(select(User).where(User.email == normalized))
        user = result.scalar_one_or_none()
        if not user:
            print(f"Error: User with email '{email}' not found.", file=sys.stderr)
            sys.exit(1)

        # Protect last active administrator
        if user.role == UserRole.ADMIN.value:
            other_admins_res = await session.execute(
                select(func.count(User.id)).where(
                    User.role == UserRole.ADMIN.value,
                    User.is_active == True,
                    User.id != user.id,
                )
            )
            other_active_admins = other_admins_res.scalar_one() or 0
            if other_active_admins == 0:
                print(
                    "Error: Cannot demote the last active administrator in the system.",
                    file=sys.stderr,
                )
                sys.exit(1)

        user.role = UserRole.USER.value
        await session.commit()
        print(f"Success: User '{user.name}' ({user.email}) is now a USER.")


async def list_admins():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.role == UserRole.ADMIN.value))
        admins = result.scalars().all()
        if not admins:
            print("No administrators found.")
            return
        print(f"Found {len(admins)} administrator(s):")
        for admin in admins:
            print(f" - {admin.id}: {admin.name} <{admin.email}> (active: {admin.is_active})")


async def create_admin(name: str, email: str, password: str):
    async with AsyncSessionLocal() as session:
        normalized = email.strip().lower()
        result = await session.execute(select(User).where(User.email == normalized))
        existing = result.scalar_one_or_none()
        if existing:
            print(f"Error: User with email '{email}' already exists.", file=sys.stderr)
            sys.exit(1)
        admin = User(
            name=name.strip(),
            email=normalized,
            hashed_password=hash_password(password),
            is_active=True,
            role=UserRole.ADMIN.value,
        )
        session.add(admin)
        await session.commit()
        print(f"Success: Admin user '{admin.name}' ({admin.email}) created successfully.")


def main():
    parser = argparse.ArgumentParser(description="Connectify Admin CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    make_admin_parser = subparsers.add_parser("make-admin", help="Promote an existing user to ADMIN")
    make_admin_parser.add_argument("email", help="User email to promote")

    remove_admin_parser = subparsers.add_parser("remove-admin", help="Demote an ADMIN to USER")
    remove_admin_parser.add_argument("email", help="User email to demote")

    subparsers.add_parser("list-admins", help="List all users with the ADMIN role")

    create_admin_parser = subparsers.add_parser("create-admin", help="Create a new administrator directly")
    create_admin_parser.add_argument("--name", required=True, help="Full name")
    create_admin_parser.add_argument("--email", required=True, help="Email address")
    create_admin_parser.add_argument(
        "--password",
        required=False,
        default=None,
        help="Administrator password (if omitted, prompted securely without echoing)",
    )

    args = parser.parse_args()

    if args.command == "make-admin":
        asyncio.run(make_admin(args.email))
    elif args.command == "remove-admin":
        asyncio.run(remove_admin(args.email))
    elif args.command == "list-admins":
        asyncio.run(list_admins())
    elif args.command == "create-admin":
        password = args.password
        if not password:
            try:
                password = getpass.getpass("Enter administrator password: ")
                password_confirm = getpass.getpass("Confirm administrator password: ")
            except (KeyboardInterrupt, EOFError):
                print("\nAborted.", file=sys.stderr)
                sys.exit(1)

            if password != password_confirm:
                print("Error: Passwords do not match.", file=sys.stderr)
                sys.exit(1)

        if not password or len(password) < 6:
            print("Error: Password must be at least 6 characters long.", file=sys.stderr)
            sys.exit(1)

        asyncio.run(create_admin(args.name, args.email, password))


if __name__ == "__main__":
    main()


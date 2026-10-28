"""
MongoDB to PostgreSQL Data Migration Script for Connectify.

This script reads existing user documents from a MongoDB instance (or JSON export),
migrates users, contacts, and connection requests into PostgreSQL with UUID keys,
retaining existing bcrypt password hashes (which will be verified and transparently
upgraded to Argon2id upon subsequent user logins).

Usage:
    python -m scripts.migrate_mongo_to_postgres --mongo-uri mongodb://localhost:27017/connectify
    OR
    python -m scripts.migrate_mongo_to_postgres --json-file mongo_users_dump.json
"""

import argparse
import asyncio
import json
import sys
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from app.core.config import settings
from app.models.user import User
from app.models.connection import ConnectionRequest, UserContact, ConnectionStatus


async def migrate_data(users_data: List[Dict[str, Any]], session: AsyncSession):
    print(f"Starting migration of {len(users_data)} user records...")
    id_map = {}  # Map mongo _id string to postgres user_id

    # Phase 1: Migrate Users
    for u in users_data:
        mongo_id = str(u.get("_id") or u.get("id"))
        email = u["email"].strip().lower()
        name = u["name"].strip()
        hashed_password = u["password"]

        # Check if user already exists in Postgres
        res = await session.execute(select(User).where(User.email == email))
        existing_user = res.scalar_one_or_none()

        if existing_user:
            print(f"User {email} already exists in PostgreSQL, mapping ID.")
            id_map[mongo_id] = existing_user.id
        else:
            new_user = User(
                name=name,
                email=email,
                hashed_password=hashed_password,
                is_active=True,
            )
            session.add(new_user)
            await session.flush()
            id_map[mongo_id] = new_user.id
            print(f"Migrated user: {email} -> {new_user.id}")

    # Phase 2: Migrate Contacts
    contacts_count = 0
    for u in users_data:
        mongo_id = str(u.get("_id") or u.get("id"))
        pg_user_id = id_map.get(mongo_id)
        if not pg_user_id:
            continue

        raw_contacts = u.get("contacts") or []
        for c in raw_contacts:
            contact_mongo_id = str(c.get("userId") or c.get("id") or c.get("_id"))
            pg_contact_id = id_map.get(contact_mongo_id)

            if pg_contact_id and pg_contact_id != pg_user_id:
                # Check duplicate
                res = await session.execute(
                    select(UserContact).where(
                        UserContact.user_id == pg_user_id,
                        UserContact.contact_id == pg_contact_id,
                    )
                )
                if not res.scalar_one_or_none():
                    session.add(UserContact(user_id=pg_user_id, contact_id=pg_contact_id))
                    contacts_count += 1

    print(f"Migrated {contacts_count} contact relations.")

    # Phase 3: Migrate Pending Requests
    requests_count = 0
    for u in users_data:
        mongo_id = str(u.get("_id") or u.get("id"))
        pg_user_id = id_map.get(mongo_id)
        if not pg_user_id:
            continue

        outgoing = u.get("outgoingRequests") or []
        for r in outgoing:
            receiver_mongo_id = str(r.get("id") or r.get("_id"))
            pg_receiver_id = id_map.get(receiver_mongo_id)

            if pg_receiver_id and pg_receiver_id != pg_user_id:
                res = await session.execute(
                    select(ConnectionRequest).where(
                        ConnectionRequest.sender_id == pg_user_id,
                        ConnectionRequest.receiver_id == pg_receiver_id,
                        ConnectionRequest.status == ConnectionStatus.PENDING.value,
                    )
                )
                if not res.scalar_one_or_none():
                    session.add(
                        ConnectionRequest(
                            sender_id=pg_user_id,
                            receiver_id=pg_receiver_id,
                            status=ConnectionStatus.PENDING.value,
                        )
                    )
                    requests_count += 1

    await session.commit()
    print(f"Migrated {requests_count} pending connection requests.")
    print("MongoDB to PostgreSQL migration completed successfully!")


async def main():
    parser = argparse.ArgumentParser(description="Migrate MongoDB data to PostgreSQL")
    parser.add_argument("--json-file", help="Path to JSON dump of MongoDB users collection")
    parser.add_argument("--mongo-uri", help="MongoDB connection URI (requires pymongo)")
    args = parser.parse_args()

    users_data = []
    if args.json_file:
        with open(args.json_file, "r", encoding="utf-8") as f:
            users_data = json.load(f)
    elif args.mongo_uri:
        try:
            from pymongo import MongoClient
            client = MongoClient(args.mongo_uri)
            db = client.get_default_database()
            users_data = list(db.users.find())
        except ImportError:
            print("pymongo is not installed. Please install with: pip install pymongo")
            sys.exit(1)
    else:
        print("Please provide either --json-file or --mongo-uri.")
        sys.exit(1)

    engine = create_async_engine(settings.DATABASE_URL)
    async with AsyncSession(engine) as session:
        await migrate_data(users_data, session)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

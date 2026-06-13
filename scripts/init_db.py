"""
Initialise the database: create all tables, seed companies from config,
and create the bootstrap super-admin user.

Run once after setting DATABASE_URL (and again is safe — it's idempotent):
    python -m scripts.init_db
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import Base, engine, SessionLocal
from models import Company, User  # noqa: F401  (import so tables register)
from config import COMPANIES, get_settings
import auth


def main():
    settings = get_settings()
    print("Creating tables…")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # seed companies
        for c in COMPANIES:
            existing = db.query(Company).filter(Company.code == c["code"]).first()
            if not existing:
                db.add(Company(code=c["code"], name=c["name"]))
                print(f"  + company {c['code']}")
            else:
                existing.name = c["name"]
        db.commit()

        # seed super admin
        admin = db.query(User).filter(User.email == settings.SUPER_ADMIN_EMAIL.lower()).first()
        if not admin:
            db.add(User(
                email=settings.SUPER_ADMIN_EMAIL.lower(),
                name=settings.SUPER_ADMIN_NAME,
                role="super_admin",
                company_id=None,
                password_hash=auth.hash_password(settings.SUPER_ADMIN_PASSWORD),
            ))
            db.commit()
            print(f"  + super admin {settings.SUPER_ADMIN_EMAIL} (password from .env)")
        else:
            print("  · super admin already exists")

        print("Done.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

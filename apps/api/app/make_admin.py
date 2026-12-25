"""Give a registered, confirmed user the administrator role: python -m app.make_admin person@example.com"""

import sys

from sqlalchemy import select

from app.core.db import SessionLocal
from app.deps import audit
from app.models import User

with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == sys.argv[1].lower(), User.email_verified_at.is_not(None)))
    if not user:
        sys.exit("No confirmed account uses that email.")
    user.role = "admin"
    audit(db, user, "user.made_admin", user)
    db.commit()
    print("Done.")

from app.core.database import Base, engine
from app.db.models.user import User
from app.db.models.asset import Asset
from sqlalchemy import text
from app.utils.migrate_asset_v3 import run_asset_v3_migration

def create_tables():
    # Serialize migrations across deployments and record the applied revision.
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(73104821)"))
        connection.execute(text("CREATE TABLE IF NOT EXISTS schema_revisions (revision TEXT PRIMARY KEY)"))
        applied = connection.execute(text("SELECT 1 FROM schema_revisions WHERE revision = 'asset_v3'" )).first()
        if not applied:
            Base.metadata.create_all(bind=connection)
            run_asset_v3_migration(connection)
            connection.execute(text("INSERT INTO schema_revisions (revision) VALUES ('asset_v3')"))


if __name__ == "__main__":
    create_tables()

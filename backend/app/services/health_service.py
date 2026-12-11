from ..database import DatabaseManager


class HealthService:
    def __init__(self, db: DatabaseManager, app_name: str, version: str):
        self.db, self.app_name, self.version = db, app_name, version

    def check_database(self) -> bool:
        return self.db.is_connected()

    def check_application(self) -> dict:
        connected = self.check_database()
        return {
            "status": "healthy" if connected else "unhealthy",
            "application": self.app_name,
            "database": "connected" if connected else "disconnected",
            "version": self.version,
        }

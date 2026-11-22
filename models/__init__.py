from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Import models here to avoid circular imports
from models.branching import ChallengeFlag
from models.notification import Notification
from models.audit_log import AuditLog
from models.access_allowlist import AccessAllowlistEntry

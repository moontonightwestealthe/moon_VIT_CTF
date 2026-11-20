from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Import models here to avoid circular imports
from models.branching import ChallengeFlag, ChallengePrerequisite, ChallengeUnlock
from models.notification import Notification
from models.audit_log import AuditLog

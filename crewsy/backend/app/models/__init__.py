# Импортируем все модели здесь, чтобы при `from app import models`
# (вызывается в create_app()) SQLAlchemy/Alembic увидели все таблицы разом.
from app.models.user import User
from app.models.project import Project, ProjectRole, ProjectMember, ProjectInvite
from app.models.group import Group, GroupRole, GroupMember, GroupInvite
from app.models.task import Task, TaskAssignee, TaskStatusEvent
from app.models.tag import Tag, TaskTag
from app.models.comment import Comment
from app.models.recommendation import RecommendationImpression

__all__ = [
    "User",
    "Project", "ProjectRole", "ProjectMember", "ProjectInvite",
    "Group", "GroupRole", "GroupMember", "GroupInvite",
    "Task", "TaskAssignee", "TaskStatusEvent",
    "Tag", "TaskTag",
    "Comment",
    "RecommendationImpression",
]

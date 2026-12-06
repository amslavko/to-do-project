"""Журнал показов рекомендаций (шаг 14, ML-5): что человеку предлагали и взял ли он это.

Одна строка = один человек × одна задача (сколько бы раз её ни показывали):
когда впервые и последний раз показали, сколько раз, на каком месте и с какой причиной (reason —
kind из app/ml/recommend.py: skill, urgent, experience, free, explore) и когда взял по кнопке «Беру».
По журналу видно, работают ли рекомендации (команда `flask ml stats`). Через API он не отдаётся:
это данные о поведении конкретных людей (раздел 6 плана).
"""
from sqlalchemy.dialects.postgresql import UUID
from app import db
from app.models.base import uuid_pk, utcnow


class RecommendationImpression(db.Model):
    __tablename__ = "recommendation_impressions"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id", ondelete="CASCADE"),
                           nullable=False, index=True)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    task_id = db.Column(UUID(as_uuid=True), db.ForeignKey("tasks.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    reason = db.Column(db.String(20), nullable=False)
    position = db.Column(db.Integer, nullable=False)          # место в списке, с 1 (последний показ)
    times_shown = db.Column(db.Integer, nullable=False, default=1)
    first_shown_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    last_shown_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    taken_at = db.Column(db.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        db.UniqueConstraint("user_id", "task_id", name="uq_recommendation_impression_user_task"),
    )

"""Account and template removal shared by self-service and administration."""

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.jobs import PENDING, finish, queue_lock
from app.models import (
    AttendanceEvent,
    AttendanceRecord,
    Counter,
    Photo,
    RecognitionJob,
    User,
    UserSession,
)
from app.storage import remove_image


def erase_photo(db: Session, photo: Photo):
    for job in db.scalars(select(RecognitionJob).where(RecognitionJob.photo_id == photo.id)):
        if job.status in PENDING:
            finish(db, job, "photo_removed")
    db.flush()
    db.execute(delete(RecognitionJob).where(RecognitionJob.photo_id == photo.id))
    db.delete(photo)


def erase_account(db: Session, user_id: str, *, verified_hash: str | None = None):
    queue_lock(db)
    # Refresh after taking the queue lock: another request may have removed or promoted this user.
    user = db.get(User, user_id, populate_existing=True, with_for_update=True)
    if not user:
        raise HTTPException(404, "账号不存在")
    if user.role != "user":
        raise HTTPException(409, "不能通过页面删除管理员账号")
    if verified_hash is not None and (
        user.status != "active" or user.password_hash != verified_hash
    ):
        raise HTTPException(409, "账号状态已变更，请重新登录")
    photos = list(db.scalars(select(Photo).where(Photo.user_id == user.id)))
    keys = [p.storage_key for p in photos]
    for photo in photos:
        erase_photo(db, photo)
    db.execute(delete(RecognitionJob).where(RecognitionJob.user_id == user.id))
    db.execute(delete(AttendanceRecord).where(AttendanceRecord.user_id == user.id))
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.execute(
        update(AttendanceEvent).where(AttendanceEvent.created_by == user.id).values(created_by=None)
    )
    db.flush()
    db.delete(user)
    db.get(Counter, "registered_users").value -= 1
    db.commit()
    for key in keys:
        remove_image(key)

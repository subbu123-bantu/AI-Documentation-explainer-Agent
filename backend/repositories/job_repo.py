from sqlalchemy.orm import Session

from backend.models.job import Job


def create_job(
    db: Session,
    user_id: int,
    type: str,
    url: str | None = None,
    gh_token: str | None = None,
    store: str | None = None,
    version: str | None = None,
) -> Job:
    job = Job(user_id=user_id, type=type, url=url, gh_token=gh_token, store=store, version=version)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_job(db: Session, job_id: str, user_id: int) -> Job | None:
    return db.query(Job).filter(Job.id == job_id, Job.user_id == user_id).first()


def update_job(
    db: Session,
    job_id: str,
    **kwargs,
) -> Job | None:
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        return None
    for key, value in kwargs.items():
        setattr(job, key, value)
    db.commit()
    db.refresh(job)
    return job


def list_jobs(db: Session, user_id: int, limit: int = 20, offset: int = 0) -> list[Job]:
    return (
        db.query(Job)
        .filter(Job.user_id == user_id)
        .order_by(Job.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def count_pending_jobs(db: Session) -> int:
    return db.query(Job).filter(Job.status == "pending").count()

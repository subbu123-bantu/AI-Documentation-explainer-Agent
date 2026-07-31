import asyncio
import logging

from backend.api.dependencies.database import SessionLocal
from backend.models.job import Job
from backend.repositories.job_repo import update_job
from backend.services.crawl_service import _crawl_stream, pdf_stream
from backend.services.github_service import crawl_github_stream

logger = logging.getLogger(__name__)


class JobWorker:
    def __init__(self):
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._task: asyncio.Task | None = None

    async def start(self):
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="job_worker")
            logger.info("Job worker started")

    async def stop(self):
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
            logger.info("Job worker stopped")

    def enqueue(self, job_id: str):
        self._queue.put_nowait(job_id)

    async def _run(self):
        while True:
            job_id = await self._queue.get()
            try:
                await self._process_job(job_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Unhandled error processing job %s: %s", job_id, exc)
                _fail_job(job_id, str(exc))

    async def _process_job(self, job_id: str):
        db = SessionLocal()
        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if not job:
                logger.warning("Job %s not found, skipping", job_id)
                return

            update_job(db, job_id, status="running")

            store = job.store or None
            version = job.version or None

            if job.type == "web_crawl":
                generator = _crawl_stream(job.url, user_id=job.user_id, store=store, version=version)
            elif job.type == "github_crawl":
                generator = crawl_github_stream(job.url, job.gh_token or None, job.user_id, store=store, version=version)
            elif job.type == "pdf_crawl":
                generator = pdf_stream(job.url, job.user_id, store=store, version=version)
            else:
                update_job(db, job_id, status="failed", error=f"Unknown job type: {job.type}")
                return

            total: int = 0
            completed: int = 0
            results: list[dict] = []

            async for event in generator:
                event_type = event.get("type")

                if event_type == "discovered":
                    total = event.get("count", 0)
                    update_job(db, job_id, status="running", total=total)

                elif event_type in ("processed", "error", "filtered"):
                    completed = event.get("index", completed)
                    progress = min(int(completed * 100 / total), 99) if total else 0
                    update_job(db, job_id, completed=completed, progress=progress)

                    if event_type == "processed":
                        results.append(event)

                elif event_type == "done":
                    update_job(
                        db, job_id,
                        status="completed",
                        progress=100,
                        completed=total,
                        total=total,
                        result=results,
                    )
                    logger.info("Job %s completed: %d results", job_id, len(results))
                    return

            logger.warning("Job %s finished without 'done' event", job_id)
            update_job(db, job_id, status="completed", progress=100, result=results)

        except asyncio.CancelledError:
            update_job(db, job_id, status="cancelled") if db else None
            raise
        except Exception as exc:
            logger.exception("Job %s failed: %s", job_id, exc)
            update_job(db, job_id, status="failed", error=str(exc))
        finally:
            db.close()


def _fail_job(job_id: str, error: str):
    db = SessionLocal()
    try:
        update_job(db, job_id, status="failed", error=error)
    finally:
        db.close()


_worker: JobWorker | None = None


def get_worker() -> JobWorker:
    global _worker
    if _worker is None:
        _worker = JobWorker()
    return _worker

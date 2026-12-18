"""One active inference per process. Retain a bounded set of temporary image results."""
import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4

from fastapi import HTTPException

from . import engines
from .schemas import ImageRequest


@dataclass
class Job:
    id: str
    status: str = "running"
    seed: int | None = None
    png: bytes | None = None
    error: str | None = None
    task: asyncio.Task | None = None

    def info(self):
        return {"id": self.id, "status": self.status, "seed": self.seed, "error": self.error}


class Studio:
    def __init__(self):
        self.busy = False
        self.jobs: dict[str, Job] = {}

    def check_available(self):
        if self.busy:
            raise HTTPException(429, "The CPU is busy. Try again shortly.", {"Retry-After": "5"})

    @contextmanager
    def reserve(self):
        self.check_available()
        self.busy = True
        try:
            yield
        finally:
            self.busy = False

    def submit(self, request: ImageRequest) -> Job:
        self.check_available()
        while len(self.jobs) >= 12:
            self.jobs.pop(next(iter(self.jobs)))
        job = Job(uuid4().hex)
        self.jobs[job.id] = job
        self.busy = True
        job.task = asyncio.create_task(engines.generate(request))
        job.task.add_done_callback(lambda task: self._finish(job, task))
        return job

    def _finish(self, job, task):
        self.busy = False
        if task.cancelled():
            return
        try:
            job.png, job.seed = task.result()
            job.status = "completed"
        except Exception as error:
            job.status = "failed"
            job.error = error.detail if isinstance(error, HTTPException) else "Generation failed."
        job.task = None
        asyncio.get_running_loop().call_later(900, self.jobs.pop, job.id, None)

    def get(self, job_id: str) -> Job:
        if job_id not in self.jobs:
            raise HTTPException(404, "Image job missing or expired.")
        return self.jobs[job_id]

    def delete(self, job_id: str):
        job = self.get(job_id)
        del self.jobs[job_id]
        if job.task:
            job.task.cancel()

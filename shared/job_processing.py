"""Shared job execution logic for the worker."""

from __future__ import annotations

import logging

from shared import storage
from shared.metrics import WORKER_JOBS_PROCESSED

logger = logging.getLogger(__name__)


def process_job_id(job_id: str) -> None:
    job = storage.begin_processing(job_id)
    if job is None:
        existing = storage.get_job(job_id)
        if existing is None:
            raise ValueError(f"unknown job_id={job_id}")
        logger.info("Skipping job not pending job_id=%s status=%s", job_id, existing.status)
        return
    try:
        result = job.input_text.upper()
        storage.mark_job_done(job.id, result)
        WORKER_JOBS_PROCESSED.labels("done").inc()
        logger.info("Job completed job_id=%s", job.id)
    except Exception as exc:
        storage.mark_job_failed(job.id, str(exc))
        WORKER_JOBS_PROCESSED.labels("failed").inc()
        logger.exception("Job failed job_id=%s", job.id)
        raise
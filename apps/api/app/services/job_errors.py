class JobError(Exception):
    """The job cannot succeed as requested."""


class RetryableJobError(JobError):
    """A temporary problem; the job may be queued again."""


class JobCancelled(Exception):
    pass

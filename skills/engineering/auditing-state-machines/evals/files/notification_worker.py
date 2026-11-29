from dataclasses import dataclass
from typing import Literal, Protocol


Status = Literal["queued", "running", "sent"]


@dataclass(frozen=True)
class Job:
    id: str
    recipient: str
    status: Status


class Store(Protocol):
    def get(self, job_id: str) -> Job: ...

    def set_status(self, job_id: str, status: Status) -> None: ...


class Sender(Protocol):
    def send(self, recipient: str) -> None: ...


def deliver(store: Store, sender: Sender, job_id: str) -> None:
    job = store.get(job_id)
    if job.status != "queued":
        return
    store.set_status(job.id, "running")
    sender.send(job.recipient)
    store.set_status(job.id, "sent")


def recover(store: Store, job_id: str) -> None:
    job = store.get(job_id)
    if job.status == "running":
        store.set_status(job.id, "queued")

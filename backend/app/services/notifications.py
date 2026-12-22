"""Notification service — email sender interface + reminder scheduler.

Email sender is an abstract interface (docs/05 §8.2, D-010): SMTP provider is
wired live later; Mock Mode uses a deterministic fake that records sends.
Reminder scheduling stores future jobs in Redis (placeholder adapter here).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailSender(ABC):
    @abstractmethod
    def send(self, message: EmailMessage) -> str: ...


class MockEmailSender(EmailSender):
    """Records sends instead of dispatching real email (Mock Mode)."""

    def __init__(self):
        self.sent: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> str:
        self.sent.append(message)
        return f"mock-{len(self.sent)}"


class ReminderScheduler(ABC):
    @abstractmethod
    def schedule_appointment_reminder(self, appointment_id: str, patient_email: str, when_iso: str) -> str: ...


class MockReminderScheduler(ReminderScheduler):
    def __init__(self):
        self.jobs: list[dict] = []

    def schedule_appointment_reminder(self, appointment_id: str, patient_email: str, when_iso: str) -> str:
        self.jobs.append({"appointment_id": appointment_id, "patient_email": patient_email, "when_iso": when_iso})
        return f"reminder-{len(self.jobs)}"

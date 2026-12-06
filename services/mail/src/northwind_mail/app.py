from fastapi import FastAPI

from northwind_common.app import create_service_app
from northwind_common.clock import Clock
from northwind_common.context import app_context
from northwind_common.seed import load_seed
from northwind_common.settings import ServiceSettings
from northwind_mail.api import mail_admin_router, public_router
from northwind_mail.mailbox import Mailbox
from northwind_mail.release import EventSource, HttpEventSource
from northwind_mail.seed import MailSeed

SERVICE = "mail"


class MailSettings(ServiceSettings):
    exchange_url: str = "http://localhost:8001"
    peer_token: str | None = None


def build_app(
    settings: MailSettings,
    seed: MailSeed,
    clock: Clock | None = None,
    events: EventSource | None = None,
) -> FastAPI:
    app = create_service_app(SERVICE, settings, [public_router, mail_admin_router], clock)
    context = app_context(app)
    mailbox = Mailbox(
        context.engine,
        context.clock,
        settings.start_time,
        events or HttpEventSource({"exchange": settings.exchange_url}, settings.peer_token),
    )
    mailbox.initialize(seed)
    app.state.mailbox = mailbox
    return app


def create_app() -> FastAPI:
    settings = MailSettings()
    return build_app(settings, load_seed(settings.seed_dir, SERVICE, MailSeed))

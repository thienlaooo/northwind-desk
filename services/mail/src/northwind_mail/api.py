from fastapi import APIRouter, Request

from northwind_common.admin import admin_router
from northwind_mail.mailbox import Mailbox
from northwind_mail.schemas import (
    AdminInboxMessage,
    AdminSentMessage,
    InboxItem,
    Message,
    SendRequest,
    SentItem,
)

public_router = APIRouter()
mail_admin_router = admin_router()


def mailbox_of(request: Request) -> Mailbox:
    mailbox: Mailbox = request.app.state.mailbox
    return mailbox


@public_router.get("/inbox")
def list_inbox(request: Request) -> list[InboxItem]:
    return mailbox_of(request).inbox()


@public_router.get("/messages/{message_id}")
def read_message(request: Request, message_id: int) -> Message:
    return mailbox_of(request).message(message_id)


@public_router.post("/send")
def send_message(request: Request, message: SendRequest) -> SentItem:
    return mailbox_of(request).send(message)


@public_router.get("/sent")
def list_sent(request: Request) -> list[SentItem]:
    return mailbox_of(request).sent()


@mail_admin_router.get("/sent")
def admin_list_sent(request: Request) -> list[AdminSentMessage]:
    return mailbox_of(request).admin_sent()


@mail_admin_router.get("/inbox")
def admin_list_inbox(request: Request) -> list[AdminInboxMessage]:
    return mailbox_of(request).admin_inbox()

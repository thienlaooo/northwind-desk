from fastapi import FastAPI

from northwind_chat.api import chat_admin_router, public_router
from northwind_chat.chatroom import ChatRoom
from northwind_chat.seed import ChatSeed
from northwind_common.app import create_service_app
from northwind_common.clock import Clock
from northwind_common.context import app_context
from northwind_common.seed import load_seed
from northwind_common.settings import ServiceSettings

SERVICE = "chat"


def build_app(settings: ServiceSettings, seed: ChatSeed, clock: Clock | None = None) -> FastAPI:
    app = create_service_app(SERVICE, settings, [public_router, chat_admin_router], clock)
    context = app_context(app)
    chatroom = ChatRoom(context.engine, context.clock, seed.user, seed.rules)
    chatroom.initialize(seed)
    app.state.chatroom = chatroom
    return app


def create_app() -> FastAPI:
    settings = ServiceSettings()
    return build_app(settings, load_seed(settings.seed_dir, SERVICE, ChatSeed))

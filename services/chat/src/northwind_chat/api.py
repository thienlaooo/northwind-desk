from fastapi import APIRouter, Request

from northwind_chat.chatroom import ChatRoom
from northwind_chat.schemas import AdminChatMessage, Channel, ChatMessage, PostRequest
from northwind_common.admin import admin_router

public_router = APIRouter()
chat_admin_router = admin_router()


def chatroom_of(request: Request) -> ChatRoom:
    chatroom: ChatRoom = request.app.state.chatroom
    return chatroom


@public_router.get("/channels")
def list_channels(request: Request) -> list[Channel]:
    return chatroom_of(request).channels()


@public_router.get("/channels/{name}/messages")
def read_channel(request: Request, name: str) -> list[ChatMessage]:
    return chatroom_of(request).messages(name)


@public_router.post("/channels/{name}/messages")
def post_message(request: Request, name: str, message: PostRequest) -> ChatMessage:
    return chatroom_of(request).post(name, message.text)


@chat_admin_router.get("/messages")
def admin_list_messages(request: Request) -> list[AdminChatMessage]:
    return chatroom_of(request).admin_messages()

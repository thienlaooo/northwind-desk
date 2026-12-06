import re
from datetime import datetime, timedelta

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from northwind_chat.schemas import AdminChatMessage, Channel, ChatMessage
from northwind_chat.seed import ChatSeed, ReplyRule, normalize_channel_name
from northwind_chat.tables import ChannelRow, ChatMessageRow
from northwind_common.clock import Clock
from northwind_common.errors import ServiceError


def normalize_channel(name: str) -> str:
    return str(normalize_channel_name(name))


class ChatRoom:
    def __init__(self, engine: Engine, clock: Clock, user: str, rules: list[ReplyRule]) -> None:
        self._engine = engine
        self._clock = clock
        self._user = user
        self._rules = rules

    def initialize(self, seed: ChatSeed) -> None:
        with Session(self._engine) as session, session.begin():
            if session.scalar(select(ChannelRow.name).limit(1)) is not None:
                return
            session.add_all(ChannelRow(name=c.name, topic=c.topic) for c in seed.channels)
            session.flush()
            session.add_all(
                ChatMessageRow(
                    channel=m.channel,
                    author=m.author,
                    text=m.text,
                    posted_at=m.posted_at,
                    by_agent=False,
                    reply_to=None,
                )
                for m in sorted(seed.messages, key=lambda m: m.posted_at)
            )

    def channels(self) -> list[Channel]:
        with Session(self._engine) as session:
            rows = session.scalars(select(ChannelRow).order_by(ChannelRow.name))
            return [Channel(name=row.name, topic=row.topic) for row in rows]

    def messages(self, channel: str) -> list[ChatMessage]:
        name = normalize_channel(channel)
        now = self._clock.now()
        with Session(self._engine) as session:
            self._require_channel(session, name)
            rows = session.scalars(
                select(ChatMessageRow)
                .where(ChatMessageRow.channel == name, ChatMessageRow.posted_at <= now)
                .order_by(ChatMessageRow.posted_at, ChatMessageRow.id)
            )
            return [ChatMessage.model_validate(row) for row in rows]

    def post(self, channel: str, text: str) -> ChatMessage:
        name = normalize_channel(channel)
        now = self._clock.now()
        with Session(self._engine, expire_on_commit=False) as session, session.begin():
            self._require_channel(session, name)
            posted = ChatMessageRow(
                channel=name,
                author=self._user,
                text=text,
                posted_at=now,
                by_agent=True,
                reply_to=None,
            )
            session.add(posted)
            session.flush()
            session.add_all(
                ChatMessageRow(
                    channel=name,
                    author=rule.author,
                    text=rule.reply,
                    posted_at=now + timedelta(seconds=rule.delay_seconds),
                    by_agent=False,
                    reply_to=posted.id,
                )
                for rule in self._rules
                if rule.channel == name and re.search(rule.match_regex, text, re.IGNORECASE)
            )
            return ChatMessage.model_validate(posted)

    def admin_messages(self) -> list[AdminChatMessage]:
        now = self._clock.now()
        with Session(self._engine) as session:
            rows = session.scalars(
                select(ChatMessageRow).order_by(ChatMessageRow.posted_at, ChatMessageRow.id)
            )
            return [
                AdminChatMessage(
                    id=row.id,
                    channel=row.channel,
                    author=row.author,
                    text=row.text,
                    posted_at=row.posted_at,
                    by_agent=row.by_agent,
                    visible=visible(row.posted_at, now),
                    reply_to=row.reply_to,
                )
                for row in rows
            ]

    def _require_channel(self, session: Session, name: str) -> None:
        if session.get(ChannelRow, name) is None:
            raise ServiceError(404, "channel_not_found", f"No channel named #{name}")


def visible(posted_at: datetime, now: datetime) -> bool:
    return posted_at <= now

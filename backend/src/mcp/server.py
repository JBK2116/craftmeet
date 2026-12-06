import uuid
from typing import Annotated, Any

from cryptography.fernet import Fernet
from fastmcp import FastMCP
from fastmcp.server.auth.providers.google import GoogleProvider
from key_value.aio.stores.redis import RedisStore
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper
from pydantic import Field

from src.config import get_settings
from src.database import AsyncSessionLocal
from src.mcp.schemas import ListMeetingResponse, ListMeetingsResponse
from src.mcp.service import (
    create_meeting_for_user,
    delete_meeting_for_user,
    get_mcp_user,
    list_meeting_for_user,
    list_meetings_for_user,
)
from src.meeting.schemas import MeetingIn

settings = get_settings()

auth = GoogleProvider(
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    base_url=settings.MCP_BASE_URL,
    required_scopes=["openid", "https://www.googleapis.com/auth/userinfo.email"],
    cache_ttl_seconds=60 * 5,
    jwt_signing_key=settings.JWT_SECRET_KEY,
    client_storage=FernetEncryptionWrapper(
        key_value=RedisStore(url=settings.REDIS_URL),
        fernet=Fernet(settings.MCP_STORAGE_ENCRYPTION_KEY),
    ),
)

mcp = FastMCP("Test Tool", auth=auth)

mcp_app = mcp.http_app()


@mcp.tool
async def create_meeting(meeting: MeetingIn) -> dict[str, Any]:
    """
    Create a new CraftMeet meeting with its questions from a single call.

    Use when the user wants to set up a meeting. Returns the host URL, which the user
    opens in CraftMeet to start the meeting, plus the title and question count.

    :param meeting: The contents of the meeting to create.
    :return: Metadata of the newly created meeting.
    """

    async with AsyncSessionLocal() as db:
        user = await get_mcp_user(db=db)

        out = await create_meeting_for_user(db=db, user=user, payload=meeting)
        return out


@mcp.tool
async def list_meetings(
    limit: Annotated[
        int, Field(ge=1, le=50, description="Number of meetings to retrieve (1-50).")
    ] = 20,
    offset: Annotated[
        int, Field(ge=0, description="Number of meetings to skip for pagination.")
    ] = 0,
) -> ListMeetingsResponse:
    """
    List the authenticated user's CraftMeet meetings as lightweight summaries.

    Use when the user wants to see or page through their existing meetings. Each
    summary includes the meeting id, title, status, room code, question count,
    and the host URL. Paginate with ``limit`` and ``offset``.

    :param limit: Maximum number of meetings to return.
    :param offset: Number of meetings to skip for pagination.
    :return: Paginated list of meeting summaries.
    """

    async with AsyncSessionLocal() as db:
        user = await get_mcp_user(db=db)

        out = await list_meetings_for_user(db=db, user=user, limit=limit, offset=offset)
        return out


@mcp.tool
async def list_meeting(
    meeting_id: Annotated[
        uuid.UUID, Field(description="The UUID of the meeting to retrieve.")
    ],
) -> ListMeetingResponse:
    """
    List a single CraftMeet meeting for the authenticated user as a lightweight summary.
    :param meeting_id:  The UUID of the meeting to retrieve.
    :return: The meeting summary, including the meeting id, title, status, room code, question count,
    """
    async with AsyncSessionLocal() as db:
        user = await get_mcp_user(db=db)

        out = await list_meeting_for_user(db=db, user=user, meeting_id=meeting_id)
        return out


@mcp.tool
async def delete_meeting(
    meeting_id: Annotated[
        uuid.UUID, Field(description="The UUID of the meeting to delete.")
    ],
) -> None:
    """
    Delete a CraftMeet meeting for the authenticated user.
    :param meeting_id: The UUID of the meeting to delete.
    :return: None
    """
    async with AsyncSessionLocal() as db:
        user = await get_mcp_user(db=db)

        await delete_meeting_for_user(db=db, user=user, meeting_id=meeting_id)

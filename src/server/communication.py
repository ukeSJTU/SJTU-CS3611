from abc import ABC, abstractmethod
from typing import Awaitable, Callable, List

from pydantic import BaseModel

from src.common.logger import logger
from src.common.models import UserId
from src.utils.protocol.enums import MessageType


class IClientCommunicator(ABC):
    """
    Interface for abstracting client communication mechanisms.
    Defines how the server sends messages back to clients.
    """

    @abstractmethod
    async def send_response(
        self,
        message_type: MessageType,
        payload: BaseModel,
    ) -> None:
        """
        Sends a direct response to the client that initiated the current request.
        The `correlation_id` is typically handled when the full message envelope is constructed
        by the server core, so this payload is the specific 'payload' field of the message.
        """
        pass

    # @abstractmethod
    # async def broadcast_to_specific_users(
    #     self,
    #     recipient_user_ids: List[str],
    #     message_type: MessageType,
    #     payload: BaseModel,
    # ) -> None:
    #     """
    #     Sends a message to a list of specified users.
    #     Used for targeted notifications like new private messages to recipients,
    #     group messages to members, etc.
    #     """
    #     pass

    # @abstractmethod
    # async def broadcast_user_status_update(
    #     self,
    #     updated_user_id: str,
    #     updated_username: str,
    #     is_online: bool,
    #     # recipient_user_ids: Optional[List[str]] = None # Option 1: Specify recipients
    #     # Option 2: The injected function knows recipients
    # ) -> None:
    #     """
    #     Broadcasts a user's status change (online/offline) to relevant clients.
    #     This method constructs the USER_STATUS_UPDATE_NOTIFICATION payload.
    #     The underlying injected function is responsible for determining the actual recipients
    #     if not explicitly provided.
    #     """
    #     pass


class ClientCommunicator(IClientCommunicator):
    """
    Concrete implementation of IClientCommunicator.
    It uses injected callable functions to perform the actual network sending.
    This decouples the handlers from the specifics of connection management.
    """

    def __init__(
        self,
        send_to_current_client_func: Callable[
            [MessageType, BaseModel], Awaitable[None]
        ],
        send_to_listed_users_func: Callable[
            [List[UserId], MessageType, BaseModel], Awaitable[None]
        ],
        # propagate_user_status_func: Callable[  # This function will receive the full payload
        #     [MessageType, UserStatusUpdateNotificationPayload], Awaitable[None]
        # ],
    ):
        """
        Initializes the ClientCommunicator with specific sender functions.

        Args:
            send_to_current_client_func: A callable that sends a message (type, payload)
                to the client associated with the current request context.
            send_to_listed_users_func: A callable that sends a message (type, payload)
                to a list of specified user_ids. It handles mapping user_ids to connections.
            propagate_user_status_func: A callable that takes the
                USER_STATUS_UPDATE_NOTIFICATION message type and its payload,
                and broadcasts it to all relevant clients.
        """
        self._send_to_current_client_func = send_to_current_client_func
        self._send_to_listed_users_func = send_to_listed_users_func
        # self._propagate_user_status_func = propagate_user_status_func

    async def send_response(
        self,
        message_type: MessageType,
        payload: BaseModel,
    ) -> None:
        logger.info(f"Sending direct response: Type={message_type}, Payload={payload}")
        await self._send_to_current_client_func(message_type, payload)

    # TODO: consider adding send_error_response

    # async def broadcast_to_specific_users(
    #     self,
    #     recipient_user_ids: List[str],
    #     message_type: MessageType,
    #     payload: BaseModel,
    # ) -> None:
    #     if not recipient_user_ids:
    #         logger.warning(
    #             f"broadcast_to_specific_users called with empty recipient_user_ids for {message_type}"
    #         )
    #         return
    #     logger.info(
    #         f"Broadcasting to users {recipient_user_ids}: Type={message_type}, Payload={payload}"
    #     )
    #     await self._send_to_listed_users_func(recipient_user_ids, message_type, payload)

    # async def broadcast_user_status_update(
    #     self,
    #     updated_user_id: str,
    #     updated_username: str,
    #     is_online: bool,
    # ) -> None:
    #     status_payload = UserStatusUpdateNotificationPayload(
    #         user_id=updated_user_id,
    #         username=updated_username,
    #         status=UserStatusInfo(
    #             user_id=updated_user_id,
    #             username=updated_username,
    #             status=UserStatus.ONLINE if is_online else UserStatus.OFFLINE,
    #         ),
    #     )
    #     # self.logger.info(f"Broadcasting user status update: User={updated_username} ({updated_user_id}), Status={'ONLINE' if is_online else 'OFFLINE'}")
    #     await self._propagate_user_status_func(
    #         MessageType.USER_STATUS_UPDATE_NOTIFICATION,  # This is the type from protocol.md
    #         status_payload,
    #     )

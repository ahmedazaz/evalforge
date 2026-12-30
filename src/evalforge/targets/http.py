"""Call an application over HTTP."""

import httpx

from evalforge.json_values import describe_error
from evalforge.models import TargetRequest, TargetResponse
from evalforge.targets.base import TargetError, parse_response


class HttpTarget:
    """POST each case as JSON. Redirects and retries are left out on purpose."""

    def __init__(self, client: httpx.AsyncClient, url: str) -> None:
        self._client = client
        self._url = url

    async def invoke(self, request: TargetRequest) -> TargetResponse:
        try:
            response = await self._client.post(self._url, json=request.model_dump())
        except httpx.RequestError as error:
            raise TargetError(f"request failed: {describe_error(error)}") from error
        if not response.is_success:
            raise TargetError(f"HTTP status {response.status_code}")
        try:
            raw = response.json()
        except (ValueError, RecursionError):
            raise TargetError("invalid response: not valid JSON") from None
        return parse_response(raw)

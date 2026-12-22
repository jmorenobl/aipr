"""HTTP adapter: posts requests to the decision model."""

import http.client
import json
import urllib.error
import urllib.request

from aipr.model import JsonObject
from aipr.ports import HttpReply

DECISION_TIMEOUT_SECONDS = 120


class UrllibDecisionClient:
    """POSTs the body as JSON to the url as given."""

    def post(self, url: str, body: JsonObject) -> HttpReply:
        try:
            request = urllib.request.Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
        except ValueError as error:
            return HttpReply(status=None, text=str(error))
        try:
            with urllib.request.urlopen(request, timeout=DECISION_TIMEOUT_SECONDS) as response:
                return HttpReply(
                    status=response.status, text=response.read().decode("utf-8", "replace")
                )
        except urllib.error.HTTPError as error:
            return HttpReply(status=error.code, text=error.read().decode("utf-8", "replace"))
        except (urllib.error.URLError, OSError) as error:
            return HttpReply(status=None, text=str(getattr(error, "reason", error)))
        except http.client.HTTPException as error:  # a reply that is not HTTP, or cut short
            return HttpReply(status=None, text=str(error) or type(error).__name__)

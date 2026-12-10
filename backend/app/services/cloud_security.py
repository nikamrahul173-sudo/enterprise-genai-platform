import hmac
import os
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class PublicDemoSecurityMiddleware(BaseHTTPMiddleware):
    """
    Public demo protection.

    This is lightweight, per-process protection, not a replacement
    for production authentication or distributed rate limiting.
    """

    def __init__(self, app):
        super().__init__(app)
        self.requests_by_ip = defaultdict(deque)
        self.global_requests = deque()

    async def dispatch(self, request, call_next):
        if os.getenv("PUBLIC_DEMO_MODE", "0") != "1":
            return await call_next(request)

        # Allow browser CORS preflight requests.
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path
        method = request.method.upper()

        protected = (
            (method == "POST" and path == "/tickets")
            or (method == "POST" and path == "/tickets/analyze")
            or (
                method == "POST"
                and path.startswith("/tickets/")
            )
            or (
                method == "PATCH"
                and path.startswith("/tickets/")
            )
            or (
                method == "POST"
                and path == "/documents/upload"
            )
            or (
                method == "DELETE"
                and path.startswith("/documents/")
            )
        )

        if protected:
            expected = os.getenv("ADMIN_API_TOKEN", "")
            provided = request.headers.get("X-Admin-Token", "")

            if (
                not expected
                or not provided
                or not hmac.compare_digest(provided, expected)
            ):
                return JSONResponse(
                    {"detail": "Admin authorization required."},
                    status_code=403,
                )

        # Limit public AI requests to reduce accidental quota abuse.
        # The counters reset when the process restarts.
        ai_endpoint = (
            method == "POST"
            and path in {"/chat", "/rag/chat"}
        )

        if ai_endpoint:
            now = time.monotonic()
            ip = (
                request.client.host
                if request.client
                else "unknown"
            )

            recent = self.requests_by_ip[ip]

            while recent and now - recent[0] > 3600:
                recent.popleft()

            while (
                self.global_requests
                and now - self.global_requests[0] > 86400
            ):
                self.global_requests.popleft()

            if len(recent) >= 10:
                return JSONResponse(
                    {"detail": "Hourly AI demo limit reached."},
                    status_code=429,
                )

            if len(self.global_requests) >= 100:
                return JSONResponse(
                    {"detail": "Daily AI demo limit reached."},
                    status_code=429,
                )

            recent.append(now)
            self.global_requests.append(now)

        return await call_next(request)



class AuthenticationRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.attempts = defaultdict(deque)

    async def dispatch(self, request, call_next):
        if os.getenv("ENTERPRISE_MODE", "0") != "1":
            return await call_next(request)

        if request.method.upper() != "POST":
            return await call_next(request)

        path = request.url.path

        limits = {
            "/auth/login": (10, 60),
            "/auth/register": (5, 300),
        }

        if path not in limits:
            return await call_next(request)

        limit, window = limits[path]

        ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        now = time.monotonic()

        # Remove expired counters.
        for key, timestamps in list(self.attempts.items()):
            key_window = limits[key[1]][1]

            while (
                timestamps
                and now - timestamps[0] >= key_window
            ):
                timestamps.popleft()

            if not timestamps:
                del self.attempts[key]

        key = (ip, path)
        recent = self.attempts[key]

        if len(recent) >= limit:
            retry_after = max(
                1, int(window - (now - recent[0])) + 1
            )

            return JSONResponse(
                {
                    "detail": (
                        "Too many authentication attempts. "
                        "Please try again later."
                    )
                },
                status_code=429,
                headers={
                    "Retry-After": str(retry_after)
                },
            )

        recent.append(now)

        return await call_next(request)


class EnterpriseAIRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.requests = defaultdict(deque)
        self.global_requests = deque()

    async def dispatch(self, request, call_next):
        if os.getenv("ENTERPRISE_MODE", "0") != "1":
            return await call_next(request)

        path = request.url.path.rstrip("/")

        ai_endpoint = (
            path in {"/chat", "/rag/chat", "/tickets/analyze"}
            or (
                path.startswith("/tickets/")
                and path.endswith("/analyze")
            )
        )

        if request.method != "POST" or not ai_endpoint:
            return await call_next(request)

        now = time.monotonic()
        ip = request.client.host if request.client else "unknown"

        for key, timestamps in list(self.requests.items()):
            while timestamps and now - timestamps[0] >= 3600:
                timestamps.popleft()

            if not timestamps:
                del self.requests[key]

        while (
            self.global_requests
            and now - self.global_requests[0] >= 86400
        ):
            self.global_requests.popleft()

        recent = self.requests[ip]

        if len(recent) >= 30:
            return JSONResponse(
                {"detail": "Hourly enterprise AI limit reached."},
                status_code=429,
                headers={"Retry-After": str(
                    max(1, int(3600 - (now - recent[0])) + 1)
                )},
            )

        if len(self.global_requests) >= 300:
            return JSONResponse(
                {"detail": "Daily enterprise AI limit reached."},
                status_code=429,
                headers={"Retry-After": str(
                    max(1, int(86400 - (
                        now - self.global_requests[0]
                    )) + 1)
                )},
            )

        recent.append(now)
        self.global_requests.append(now)

        return await call_next(request)

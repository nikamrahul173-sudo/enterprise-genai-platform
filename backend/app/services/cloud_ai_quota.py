import os
import math
import time

from collections import defaultdict, deque
from threading import Lock

from fastapi import Depends, HTTPException

from backend.app.services.cloud_permissions import (
    require_api_user,
    require_api_admin,
)


class EnterpriseAIQuota:

    def __init__(self):
        self.requests = defaultdict(deque)
        self.global_requests = deque()
        self.lock = Lock()

        self.hourly_limit = 30
        self.daily_limit = 300

    def reset(self):
        with self.lock:
            self.requests.clear()
            self.global_requests.clear()

    def check(self, user_id):

        with self.lock:

            now = time.monotonic()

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

            recent = self.requests[user_id]

            if len(recent) >= self.hourly_limit:

                retry_after = max(
                    1,
                    math.ceil(3600 - (now - recent[0])),
                )

                raise HTTPException(
                    status_code=429,
                    detail="Hourly enterprise AI limit reached.",
                    headers={
                        "Retry-After": str(retry_after)
                    },
                )

            if len(self.global_requests) >= self.daily_limit:

                retry_after = max(
                    1,
                    math.ceil(
                        86400 - (now - self.global_requests[0])
                    ),
                )

                raise HTTPException(
                    status_code=429,
                    detail="Daily enterprise AI limit reached.",
                    headers={
                        "Retry-After": str(retry_after)
                    },
                )

            recent.append(now)
            self.global_requests.append(now)


enterprise_ai_quota = EnterpriseAIQuota()


def require_ai_user(user=Depends(require_api_user)):

    if os.getenv("ENTERPRISE_MODE", "0") == "1":
        enterprise_ai_quota.check(user["id"])

    return user


def require_ai_admin(user=Depends(require_api_admin)):

    if os.getenv("ENTERPRISE_MODE", "0") == "1":
        enterprise_ai_quota.check(user["id"])

    return user

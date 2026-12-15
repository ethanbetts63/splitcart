"""gunicorn's settings in the container on the OVH server (Dockerfile CMD). PythonAnywhere does not use this.

Sized for memory: 2 workers x 2 threads fits the 700 MB cap in config/deploy.yml. WEB_CONCURRENCY changes the
worker count without a rebuild. The throttle counters and the @cache_page caches are per worker (LocMemCache),
so with 2 workers a per-IP rate can let through up to twice its limit; the account lockout, a database row, is
unaffected.
"""

import os

bind = "0.0.0.0:8000"
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
threads = int(os.getenv("GUNICORN_THREADS", "2"))
# Under kamal-proxy's response_timeout (60 s): the cart optimiser's LP solve and the internal exports are the
# slow requests.
timeout = 60
# Matches Kamal's drain_timeout, so in-flight requests finish when an old container stops.
graceful_timeout = 30
# Recycle workers now and then, so a slow leak can't grow without bound.
max_requests = 1000
max_requests_jitter = 100
# Heartbeat files in memory, not on the container's overlay filesystem.
worker_tmp_dir = "/dev/shm"
accesslog = "-"
errorlog = "-"

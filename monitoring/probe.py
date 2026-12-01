"""Sondeos HTTP y alertas para el laboratorio sintético, sin dependencias externas."""
from collections import defaultdict, deque
from datetime import datetime, timezone
from math import ceil
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

WINDOW = 20
INTERVAL_SECONDS = 1
LATENCY_LIMIT_MS = 350
ERROR_LIMIT_PERCENT = 10

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def p95(samples):
    if not samples:
        return None
    return sorted(samples)[ceil(0.95 * len(samples)) - 1]

def request(url):
    started = perf_counter()
    replica = None
    try:
        with urlopen(url, timeout=2) as response:
            status = response.status
            replica = response.headers.get("X-Laboratory-Replica")
            response.read()
    except HTTPError as error:
        status = error.code
        error.close()
    except (TimeoutError, URLError, ConnectionError):
        status = 0
    return {"ms": round((perf_counter() - started) * 1000, 2), "status": status, "replica": replica}

class Observer:
    def __init__(self):
        self.samples = []
        self.events = []
        self.windows = defaultdict(lambda: deque(maxlen=WINDOW))
        self.active = defaultdict(set)

    def probe(self, service, target):
        sample = {"at": utc(), "service": service, **request(target)}
        self.samples.append(sample)
        window = self.windows[service]
        window.append(sample)
        failed = sum(item["status"] != 200 for item in window)
        consecutive = len(window) >= 2 and all(item["status"] != 200 for item in list(window)[-2:])
        latency = p95([item["ms"] for item in window if item["status"] == 200])
        errors = round(100 * failed / len(window), 1)
        rules = {
            "indisponibilidad": consecutive,
            "latencia_p95": len(window) >= 5 and latency is not None and latency > LATENCY_LIMIT_MS,
            "errores": len(window) >= 5 and errors > ERROR_LIMIT_PERCENT,
        }
        for rule, firing in rules.items():
            if firing != (rule in self.active[service]):
                self.events.append({"at": sample["at"], "service": service, "rule": rule,
                                    "state": "ACTIVA" if firing else "RESUELTA"})
                if firing:
                    self.active[service].add(rule)
                else:
                    self.active[service].remove(rule)
        sample.update({"availablePct": 100 - errors, "p95Ms": latency, "errorPct": errors})
        return sample

"""Ejecutar en vm-private-pf mediante Run Command. Utiliza solo los servicios del laboratorio."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from json import dumps
from pathlib import Path
from socket import gethostname
from subprocess import check_output
from sys import path
from time import perf_counter, sleep
from collections import Counter

path.insert(0, str(Path(__file__).resolve().parents[1] / "monitoring"))
from probe import Observer, p95, request, utc

compose = ["docker", "compose", "--env-file", ".env", "-f", "infra/azure/compose.private.yaml",
           "-f", "infra/final/compose.yaml"]
public = "http://10.60.20.4:3000/health"
private = "http://127.0.0.1:8081/health"
service = "public-api"
requests = 240
concurrency = 12

def command(*args):
    return check_output(args, text=True, timeout=180).strip()

def scale(count):
    command(*compose, "up", "-d", "--no-deps", "--no-build", "--wait", "--wait-timeout", "100",
            "--scale", f"{service}={count}", service)
    sleep(4)

def benchmark(count):
    for _ in range(4):
        assert request(public)["status"] == 200, "Falló calentamiento"
    started = perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(request, [public] * requests))
    duration = perf_counter() - started
    ok = [result for result in results if result["status"] == 200]
    replicas = dict(Counter(result["replica"] for result in ok))
    assert None not in replicas and len(replicas) == count, "El gateway debe alcanzar cada réplica"
    return {"replicas": count, "stableBackends": replicas, "requests": requests, "success": len(ok),
            "errors": len(results) - len(ok), "p95Ms": p95([result["ms"] for result in ok]),
            "durationSeconds": round(duration, 3), "requestsPerSecond": round(requests / duration, 1)}

def exercise():
    scale(1)
    baseline = benchmark(1)
    scale(2)
    scaled = benchmark(2)
    stopped, survivor = command(*compose, "ps", "-q", service).splitlines()
    command("docker", "stop", "-t", "3", stopped)
    try:
        sleep(4)
        surviving = benchmark(1)
        assert surviving["errors"] == 0, "La réplica restante debe servir tras convergencia DNS"
    finally:
        command("docker", "start", stopped)
        sleep(4)

    observer = Observer()
    def sample_both():
        observer.probe("publica", public)
        return observer.probe("personal", private)
    for _ in range(5):
        assert sample_both()["status"] == 200
        sleep(1)

    failed_at = perf_counter()
    command(*compose, "stop", "-t", "3", "private-api")
    try:
        failing = []
        for _ in range(4):
            failing.append(sample_both()["status"])
            sleep(1)
        assert all(status != 200 for status in failing)
        assert any(event["rule"] == "indisponibilidad" and event["state"] == "ACTIVA"
                   for event in observer.events), "La alerta debe activarse"
    finally:
        command(*compose, "start", "private-api")
    recovered = None
    for _ in range(23):
        sample = sample_both()
        if sample["status"] == 200 and recovered is None:
            recovered = round(perf_counter() - failed_at, 2)
        if recovered and not observer.active["personal"]:
            break
        sleep(1)
    assert recovered is not None and not observer.active["personal"], "La alerta debe cerrarse"
    assert all(sample["status"] == 200 for sample in observer.samples if sample["service"] == "publica")
    return {"executedAt": utc(), "environment": "Azure vm-private-pf, solo datos sintéticos",
            "endpoint": "/health (Nginx, Node, SELECT 1)", "concurrency": concurrency,
            "scaling": [baseline, scaled, surviving], "staffRecoverySeconds": recovered,
            "staffDownSamples": len(failing), "publicProbeErrors": 0, "alerts": observer.events,
            "samples": observer.samples}

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    assert gethostname() == "vm-private-pf" and Path(".env").is_file()
    result = exercise()
    output.write_text(dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(dumps({key: value for key, value in result.items() if key != "samples"}, ensure_ascii=False))

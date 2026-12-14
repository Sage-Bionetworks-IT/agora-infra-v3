from typing import List

from aws_cdk import Duration as duration
from aws_cdk import aws_ecs as ecs

HEALTH_CHECK_INTERVAL = duration.seconds(15)
HEALTH_CHECK_TIMEOUT = duration.seconds(5)
HEALTH_CHECK_RETRIES = 3
NODE_START_PERIOD = duration.seconds(30)
# Spring Boot can take more than 30 s to start, e.g. while DocumentDB is unreachable
JAVA_START_PERIOD = duration.seconds(90)

# The Java API images are built with Cloud Native Buildpacks, so they have no shell or curl.
# sage-monorepo adds Paketo's health checker at this path instead. It calls the THC_PORT and
# THC_PATH set in each image, which point at Actuator's liveness endpoint. Keep it on liveness, not
# /actuator/health: that includes the MongoDB check, so a short DocumentDB outage would make ECS
# restart every API task.
JAVA_HEALTH_CHECK_COMMAND = ["CMD", "/workspace/health-check"]


def node_health_check_command(port: int) -> List[str]:
    """Calls the Node server's GET /health, which doesn't touch the database."""
    return ["CMD-SHELL", f"curl --fail --silent localhost:{port}/health || exit 1"]


def _health_check(command: List[str], start_period: duration) -> ecs.HealthCheck:
    return ecs.HealthCheck(
        command=command,
        interval=HEALTH_CHECK_INTERVAL,
        timeout=HEALTH_CHECK_TIMEOUT,
        retries=HEALTH_CHECK_RETRIES,
        start_period=start_period,
    )


def node_health_check(port: int) -> ecs.HealthCheck:
    """Container health check for a Node server listening on `port`."""
    return _health_check(node_health_check_command(port), NODE_START_PERIOD)


def java_health_check() -> ecs.HealthCheck:
    """
    Container health check for a Spring Boot API image that includes the health-check binary.
    Images from before sage-monorepo#4330 don't, so the check fails on them.
    """
    return _health_check(JAVA_HEALTH_CHECK_COMMAND, JAVA_START_PERIOD)

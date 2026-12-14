import aws_cdk as cdk
from aws_cdk import assertions as assertions
from aws_cdk import aws_ecs as ecs

from src.container_health_check import (
    HEALTH_CHECK_INTERVAL,
    HEALTH_CHECK_RETRIES,
    HEALTH_CHECK_TIMEOUT,
    JAVA_HEALTH_CHECK_COMMAND,
    JAVA_START_PERIOD,
    NODE_START_PERIOD,
    java_health_check,
    node_health_check,
    node_health_check_command,
)
from src.ecs_stack import EcsStack
from src.network_stack import NetworkStack
from src.service_props import ServiceProps
from src.service_stack import ServiceStack

APP_PORT = 4200
API_PORT = 3333


def synth_service_template(
    container_port: int, health_check: ecs.HealthCheck | None
) -> assertions.Template:
    cdk_app = cdk.App()
    network_stack = NetworkStack(cdk_app, "NetworkStack", vpc_cidr="10.254.192.0/24")
    ecs_stack = EcsStack(
        cdk_app, "EcsStack", vpc=network_stack.vpc, namespace="dev.example.org"
    )
    service_props = ServiceProps(
        container_name="service",
        container_location="ghcr.io/sage-bionetworks/service:edge",
        container_port=container_port,
        container_healthcheck=health_check,
    )
    service_stack = ServiceStack(
        scope=cdk_app,
        construct_id="service",
        vpc=network_stack.vpc,
        cluster=ecs_stack.cluster,
        props=service_props,
    )
    return assertions.Template.from_stack(service_stack)


def expected_health_check(command: list[str], start_period: cdk.Duration) -> dict:
    return {
        "Command": command,
        "Interval": HEALTH_CHECK_INTERVAL.to_seconds(),
        "Timeout": HEALTH_CHECK_TIMEOUT.to_seconds(),
        "Retries": HEALTH_CHECK_RETRIES,
        "StartPeriod": start_period.to_seconds(),
    }


def assert_container_health_check(
    template: assertions.Template, health_check: dict | assertions.Matcher
) -> None:
    template.has_resource_properties(
        "AWS::ECS::TaskDefinition",
        {
            "ContainerDefinitions": [
                assertions.Match.object_like({"HealthCheck": health_check})
            ]
        },
    )


def test_node_health_check_calls_the_server_health_route():
    template = synth_service_template(APP_PORT, node_health_check(APP_PORT))

    assert_container_health_check(
        template,
        expected_health_check(node_health_check_command(APP_PORT), NODE_START_PERIOD),
    )


def test_java_health_check_runs_the_image_health_check_binary():
    template = synth_service_template(API_PORT, java_health_check())

    assert_container_health_check(
        template, expected_health_check(JAVA_HEALTH_CHECK_COMMAND, JAVA_START_PERIOD)
    )


def test_service_without_health_check_declares_none():
    template = synth_service_template(API_PORT, None)

    assert_container_health_check(template, assertions.Match.absent())

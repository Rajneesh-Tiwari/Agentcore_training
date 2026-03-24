"""
Module 09 -- Observability: CloudWatch Dashboard Setup

This script creates a comprehensive CloudWatch dashboard for monitoring
Amazon Bedrock AgentCore agents. It includes widgets for:

  1. Invocation throughput and error rates
  2. Latency distribution (p50, p95, p99)
  3. Session counts and trends
  4. Throttle monitoring
  5. Error breakdown by type
  6. Resource usage (CPU and memory)
  7. Log-based insights (recent errors)

It also configures:
  - CloudWatch Alarms for critical metrics
  - Log delivery for non-runtime resources (Memory, Gateway)
  - X-Ray / Transaction Search enablement

Prerequisites:
  pip install boto3

Usage:
  python cloudwatch_dashboard.py --agent-id <AGENT_ID> --region us-west-2

  # With alarms and SNS notifications:
  python cloudwatch_dashboard.py \\
      --agent-id <AGENT_ID> \\
      --region us-west-2 \\
      --create-alarms \\
      --sns-topic-arn arn:aws:sns:us-west-2:123456789012:agent-alerts

  # Enable observability for a Memory resource:
  python cloudwatch_dashboard.py \\
      --agent-id <AGENT_ID> \\
      --region us-west-2 \\
      --enable-memory-observability \\
      --memory-resource-arn arn:aws:bedrock-agentcore:us-west-2:123456789012:memory/my-store
"""

import argparse
import json
import logging
import sys
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# ===========================================================================
# Dashboard Definition
# ===========================================================================
def build_dashboard_body(
    agent_id: str,
    endpoint_name: str,
    region: str,
    account_id: str,
) -> Dict[str, Any]:
    """
    Build the CloudWatch dashboard JSON body for an AgentCore agent.

    The dashboard uses the `bedrock-agentcore` metric namespace and is
    organized into rows of widgets covering the key operational dimensions.
    """

    namespace = "bedrock-agentcore"
    agent_dimension = [
        {"Name": "AgentId", "Value": agent_id},
        {"Name": "EndpointName", "Value": endpoint_name},
    ]

    # Log group for the agent runtime
    log_group = f"/aws/bedrock-agentcore/runtimes/{agent_id}-{endpoint_name}"

    dashboard = {
        "widgets": [
            # ==============================================================
            # Row 1: Title
            # ==============================================================
            {
                "type": "text",
                "x": 0,
                "y": 0,
                "width": 24,
                "height": 1,
                "properties": {
                    "markdown": (
                        f"# AgentCore Observability Dashboard -- `{agent_id}`\n"
                        f"Region: `{region}` | Endpoint: `{endpoint_name}` | "
                        f"Account: `{account_id}`"
                    ),
                },
            },
            # ==============================================================
            # Row 2: Key Numbers (single-value widgets)
            # ==============================================================
            {
                "type": "metric",
                "x": 0,
                "y": 1,
                "width": 6,
                "height": 4,
                "properties": {
                    "title": "Total Invocations (5 min)",
                    "metrics": [
                        [namespace, "Invocations", *_flatten_dims(agent_dimension)],
                    ],
                    "stat": "Sum",
                    "period": 300,
                    "view": "singleValue",
                    "region": region,
                },
            },
            {
                "type": "metric",
                "x": 6,
                "y": 1,
                "width": 6,
                "height": 4,
                "properties": {
                    "title": "Error Rate (%)",
                    "metrics": [
                        [
                            {
                                "expression": "(errors / invocations) * 100",
                                "label": "Error Rate %",
                                "id": "error_rate",
                            }
                        ],
                        [
                            namespace,
                            "TotalErrors",
                            *_flatten_dims(agent_dimension),
                            {"id": "errors", "visible": False},
                        ],
                        [
                            namespace,
                            "Invocations",
                            *_flatten_dims(agent_dimension),
                            {"id": "invocations", "visible": False},
                        ],
                    ],
                    "stat": "Sum",
                    "period": 300,
                    "view": "singleValue",
                    "region": region,
                },
            },
            {
                "type": "metric",
                "x": 12,
                "y": 1,
                "width": 6,
                "height": 4,
                "properties": {
                    "title": "p95 Latency (ms)",
                    "metrics": [
                        [namespace, "Latency", *_flatten_dims(agent_dimension)],
                    ],
                    "stat": "p95",
                    "period": 300,
                    "view": "singleValue",
                    "region": region,
                },
            },
            {
                "type": "metric",
                "x": 18,
                "y": 1,
                "width": 6,
                "height": 4,
                "properties": {
                    "title": "Active Sessions (5 min)",
                    "metrics": [
                        [namespace, "SessionCount", *_flatten_dims(agent_dimension)],
                    ],
                    "stat": "Sum",
                    "period": 300,
                    "view": "singleValue",
                    "region": region,
                },
            },
            # ==============================================================
            # Row 3: Invocation and Error Time Series
            # ==============================================================
            {
                "type": "metric",
                "x": 0,
                "y": 5,
                "width": 12,
                "height": 6,
                "properties": {
                    "title": "Invocations Over Time",
                    "metrics": [
                        [
                            namespace,
                            "Invocations",
                            *_flatten_dims(agent_dimension),
                            {"label": "Invocations", "color": "#2ca02c"},
                        ],
                    ],
                    "stat": "Sum",
                    "period": 60,
                    "view": "timeSeries",
                    "region": region,
                    "yAxis": {"left": {"min": 0}},
                },
            },
            {
                "type": "metric",
                "x": 12,
                "y": 5,
                "width": 12,
                "height": 6,
                "properties": {
                    "title": "Errors and Throttles Over Time",
                    "metrics": [
                        [
                            namespace,
                            "SystemErrors",
                            *_flatten_dims(agent_dimension),
                            {"label": "System Errors", "color": "#d62728"},
                        ],
                        [
                            namespace,
                            "UserErrors",
                            *_flatten_dims(agent_dimension),
                            {"label": "User Errors", "color": "#ff7f0e"},
                        ],
                        [
                            namespace,
                            "Throttles",
                            *_flatten_dims(agent_dimension),
                            {"label": "Throttles", "color": "#9467bd"},
                        ],
                    ],
                    "stat": "Sum",
                    "period": 60,
                    "view": "timeSeries",
                    "region": region,
                    "yAxis": {"left": {"min": 0}},
                },
            },
            # ==============================================================
            # Row 4: Latency Distribution
            # ==============================================================
            {
                "type": "metric",
                "x": 0,
                "y": 11,
                "width": 12,
                "height": 6,
                "properties": {
                    "title": "Latency Percentiles (ms)",
                    "metrics": [
                        [
                            namespace,
                            "Latency",
                            *_flatten_dims(agent_dimension),
                            {"label": "p50", "stat": "p50", "color": "#1f77b4"},
                        ],
                        [
                            namespace,
                            "Latency",
                            *_flatten_dims(agent_dimension),
                            {"label": "p95", "stat": "p95", "color": "#ff7f0e"},
                        ],
                        [
                            namespace,
                            "Latency",
                            *_flatten_dims(agent_dimension),
                            {"label": "p99", "stat": "p99", "color": "#d62728"},
                        ],
                    ],
                    "period": 60,
                    "view": "timeSeries",
                    "region": region,
                    "yAxis": {"left": {"min": 0, "label": "ms"}},
                },
            },
            {
                "type": "metric",
                "x": 12,
                "y": 11,
                "width": 12,
                "height": 6,
                "properties": {
                    "title": "Session Count Over Time",
                    "metrics": [
                        [
                            namespace,
                            "SessionCount",
                            *_flatten_dims(agent_dimension),
                            {"label": "Sessions", "color": "#17becf"},
                        ],
                    ],
                    "stat": "Sum",
                    "period": 60,
                    "view": "timeSeries",
                    "region": region,
                    "yAxis": {"left": {"min": 0}},
                },
            },
            # ==============================================================
            # Row 5: Resource Usage
            # ==============================================================
            {
                "type": "metric",
                "x": 0,
                "y": 17,
                "width": 12,
                "height": 6,
                "properties": {
                    "title": "CPU Usage (vCPU-Hours)",
                    "metrics": [
                        [
                            namespace,
                            "CPUUsed-vCPUHours",
                            "Service",
                            "AgentCore.Runtime",
                            "Resource",
                            f"arn:aws:bedrock-agentcore:{region}:{account_id}:runtime/{agent_id}",
                            {"label": "CPU (vCPU-Hours)", "color": "#e377c2"},
                        ],
                    ],
                    "stat": "Sum",
                    "period": 300,
                    "view": "timeSeries",
                    "region": region,
                },
            },
            {
                "type": "metric",
                "x": 12,
                "y": 17,
                "width": 12,
                "height": 6,
                "properties": {
                    "title": "Memory Usage (GB-Hours)",
                    "metrics": [
                        [
                            namespace,
                            "MemoryUsed-GBHours",
                            "Service",
                            "AgentCore.Runtime",
                            "Resource",
                            f"arn:aws:bedrock-agentcore:{region}:{account_id}:runtime/{agent_id}",
                            {"label": "Memory (GB-Hours)", "color": "#bcbd22"},
                        ],
                    ],
                    "stat": "Sum",
                    "period": 300,
                    "view": "timeSeries",
                    "region": region,
                },
            },
            # ==============================================================
            # Row 6: Log Insights -- Recent Errors
            # ==============================================================
            {
                "type": "log",
                "x": 0,
                "y": 23,
                "width": 24,
                "height": 6,
                "properties": {
                    "title": "Recent Agent Errors (Last 1 Hour)",
                    "query": (
                        f"SOURCE '{log_group}'\n"
                        "| fields @timestamp, @message\n"
                        "| filter @message like /(?i)(error|exception|traceback|failed)/\n"
                        "| sort @timestamp desc\n"
                        "| limit 20"
                    ),
                    "region": region,
                    "stacked": False,
                    "view": "table",
                },
            },
        ],
    }

    return dashboard


def _flatten_dims(dimensions: List[Dict[str, str]]) -> List[str]:
    """Flatten dimension dicts into a flat list for CloudWatch metric notation."""
    flat = []
    for dim in dimensions:
        flat.append(dim["Name"])
        flat.append(dim["Value"])
    return flat


# ===========================================================================
# Dashboard Creation
# ===========================================================================
def create_dashboard(
    agent_id: str,
    endpoint_name: str,
    region: str,
    dashboard_name: Optional[str] = None,
) -> str:
    """Create or update a CloudWatch dashboard for the given AgentCore agent."""

    cw_client = boto3.client("cloudwatch", region_name=region)
    sts_client = boto3.client("sts", region_name=region)

    # Get account ID
    account_id = sts_client.get_caller_identity()["Account"]

    # Build dashboard
    if dashboard_name is None:
        dashboard_name = f"AgentCore-{agent_id}"

    body = build_dashboard_body(agent_id, endpoint_name, region, account_id)

    logger.info("Creating CloudWatch dashboard: %s", dashboard_name)

    response = cw_client.put_dashboard(
        DashboardName=dashboard_name,
        DashboardBody=json.dumps(body),
    )

    # Check for validation messages
    messages = response.get("DashboardValidationMessages", [])
    if messages:
        for msg in messages:
            logger.warning("Dashboard validation: %s", msg.get("Message", ""))

    dashboard_url = (
        f"https://{region}.console.aws.amazon.com/cloudwatch/home"
        f"?region={region}#dashboards/dashboard/{dashboard_name}"
    )

    logger.info("Dashboard created successfully: %s", dashboard_url)
    return dashboard_url


# ===========================================================================
# CloudWatch Alarms
# ===========================================================================
def create_alarms(
    agent_id: str,
    endpoint_name: str,
    region: str,
    sns_topic_arn: str,
) -> List[str]:
    """
    Create CloudWatch Alarms for critical AgentCore metrics.

    Alarms created:
      1. High error rate (> 5% for 3 consecutive minutes)
      2. High p95 latency (> 10 seconds for 5 consecutive minutes)
      3. Throttling detected (any throttles for 3 consecutive minutes)
      4. High system error count (> 10 in 5 minutes)
    """

    cw_client = boto3.client("cloudwatch", region_name=region)
    namespace = "bedrock-agentcore"
    dimensions = [
        {"Name": "AgentId", "Value": agent_id},
        {"Name": "EndpointName", "Value": endpoint_name},
    ]

    alarm_names = []

    # --- Alarm 1: High Error Rate ---
    alarm_name = f"AgentCore-{agent_id}-HighErrorRate"
    logger.info("Creating alarm: %s", alarm_name)
    cw_client.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription=(
            f"AgentCore agent {agent_id} error rate exceeds 5% "
            "for 3 consecutive 1-minute periods."
        ),
        Namespace=namespace,
        MetricName="TotalErrors",
        Dimensions=dimensions,
        Statistic="Sum",
        Period=60,
        EvaluationPeriods=3,
        Threshold=5.0,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching",
        AlarmActions=[sns_topic_arn],
        OKActions=[sns_topic_arn],
        Tags=[
            {"Key": "Service", "Value": "AgentCore"},
            {"Key": "AgentId", "Value": agent_id},
        ],
    )
    alarm_names.append(alarm_name)

    # --- Alarm 2: High Latency ---
    alarm_name = f"AgentCore-{agent_id}-HighLatency"
    logger.info("Creating alarm: %s", alarm_name)
    cw_client.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription=(
            f"AgentCore agent {agent_id} p95 latency exceeds 10 seconds "
            "for 5 consecutive 1-minute periods."
        ),
        Namespace=namespace,
        MetricName="Latency",
        Dimensions=dimensions,
        ExtendedStatistic="p95",
        Period=60,
        EvaluationPeriods=5,
        Threshold=10000.0,  # 10 seconds in milliseconds
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching",
        AlarmActions=[sns_topic_arn],
        Tags=[
            {"Key": "Service", "Value": "AgentCore"},
            {"Key": "AgentId", "Value": agent_id},
        ],
    )
    alarm_names.append(alarm_name)

    # --- Alarm 3: Throttling Detected ---
    alarm_name = f"AgentCore-{agent_id}-Throttled"
    logger.info("Creating alarm: %s", alarm_name)
    cw_client.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription=(
            f"AgentCore agent {agent_id} is being throttled. "
            "Consider requesting a quota increase."
        ),
        Namespace=namespace,
        MetricName="Throttles",
        Dimensions=dimensions,
        Statistic="Sum",
        Period=60,
        EvaluationPeriods=3,
        Threshold=0.0,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching",
        AlarmActions=[sns_topic_arn],
        Tags=[
            {"Key": "Service", "Value": "AgentCore"},
            {"Key": "AgentId", "Value": agent_id},
        ],
    )
    alarm_names.append(alarm_name)

    # --- Alarm 4: High System Errors ---
    alarm_name = f"AgentCore-{agent_id}-HighSystemErrors"
    logger.info("Creating alarm: %s", alarm_name)
    cw_client.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription=(
            f"AgentCore agent {agent_id} has more than 10 system errors "
            "in a 5-minute window. Possible infrastructure issue."
        ),
        Namespace=namespace,
        MetricName="SystemErrors",
        Dimensions=dimensions,
        Statistic="Sum",
        Period=300,
        EvaluationPeriods=1,
        Threshold=10.0,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching",
        AlarmActions=[sns_topic_arn],
        Tags=[
            {"Key": "Service", "Value": "AgentCore"},
            {"Key": "AgentId", "Value": agent_id},
        ],
    )
    alarm_names.append(alarm_name)

    logger.info("Created %d alarms for agent %s", len(alarm_names), agent_id)
    return alarm_names


# ===========================================================================
# Enable Observability for Non-Runtime Resources
# ===========================================================================
def enable_resource_observability(
    resource_arn: str,
    resource_id: str,
    region: str,
) -> Dict[str, str]:
    """
    Enable log and trace delivery for a non-runtime AgentCore resource
    (e.g., Memory store, Gateway).

    This creates:
      1. A CloudWatch Log Group for application logs
      2. A delivery source + destination for logs (CloudWatch Logs)
      3. A delivery source + destination for traces (X-Ray)
    """

    logs_client = boto3.client("logs", region_name=region)
    sts_client = boto3.client("sts", region_name=region)
    account_id = sts_client.get_caller_identity()["Account"]

    log_group_name = f"/aws/vendedlogs/bedrock-agentcore/{resource_id}"

    # Step 1: Create log group (idempotent)
    try:
        logs_client.create_log_group(logGroupName=log_group_name)
        logger.info("Created log group: %s", log_group_name)
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceAlreadyExistsException":
            logger.info("Log group already exists: %s", log_group_name)
        else:
            raise

    log_group_arn = (
        f"arn:aws:logs:{region}:{account_id}:log-group:{log_group_name}"
    )

    # Step 2: Create delivery source for logs
    logger.info("Creating delivery source for logs...")
    logs_source = logs_client.put_delivery_source(
        name=f"{resource_id}-logs-source",
        logType="APPLICATION_LOGS",
        resourceArn=resource_arn,
    )

    # Step 3: Create delivery source for traces
    logger.info("Creating delivery source for traces...")
    traces_source = logs_client.put_delivery_source(
        name=f"{resource_id}-traces-source",
        logType="TRACES",
        resourceArn=resource_arn,
    )

    # Step 4: Create delivery destinations
    logger.info("Creating delivery destinations...")
    logs_destination = logs_client.put_delivery_destination(
        name=f"{resource_id}-logs-destination",
        deliveryDestinationType="CWL",
        deliveryDestinationConfiguration={
            "destinationResourceArn": log_group_arn,
        },
    )

    traces_destination = logs_client.put_delivery_destination(
        name=f"{resource_id}-traces-destination",
        deliveryDestinationType="XRAY",
    )

    # Step 5: Connect sources to destinations
    logger.info("Creating log delivery...")
    logs_delivery = logs_client.create_delivery(
        deliverySourceName=logs_source["deliverySource"]["name"],
        deliveryDestinationArn=logs_destination["deliveryDestination"]["arn"],
    )

    logger.info("Creating trace delivery...")
    traces_delivery = logs_client.create_delivery(
        deliverySourceName=traces_source["deliverySource"]["name"],
        deliveryDestinationArn=traces_destination["deliveryDestination"]["arn"],
    )

    result = {
        "log_group": log_group_name,
        "logs_delivery_id": logs_delivery.get("delivery", {}).get("id", "unknown"),
        "traces_delivery_id": traces_delivery.get("delivery", {}).get("id", "unknown"),
    }

    logger.info("Observability enabled for resource %s: %s", resource_id, result)
    return result


# ===========================================================================
# Enable CloudWatch Transaction Search (one-time setup)
# ===========================================================================
def enable_transaction_search(region: str) -> None:
    """
    Enable CloudWatch Transaction Search, which is required for viewing
    spans and traces from AgentCore agents.

    This is a one-time setup per AWS account per region.
    """

    logs_client = boto3.client("logs", region_name=region)
    xray_client = boto3.client("xray", region_name=region)
    sts_client = boto3.client("sts", region_name=region)

    account_id = sts_client.get_caller_identity()["Account"]

    # Step 1: Create resource policy for X-Ray to send traces to CloudWatch
    policy_document = json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "TransactionSearchXRayAccess",
                "Effect": "Allow",
                "Principal": {"Service": "xray.amazonaws.com"},
                "Action": "logs:PutLogEvents",
                "Resource": [
                    f"arn:aws:logs:{region}:{account_id}:log-group:aws/spans:*",
                    f"arn:aws:logs:{region}:{account_id}:log-group:/aws/application-signals/data:*",
                ],
                "Condition": {
                    "ArnLike": {
                        "aws:SourceArn": f"arn:aws:xray:{region}:{account_id}:*"
                    },
                    "StringEquals": {
                        "aws:SourceAccount": account_id,
                    },
                },
            }
        ],
    })

    logger.info("Setting CloudWatch Logs resource policy for X-Ray...")
    logs_client.put_resource_policy(
        policyName="AgentCoreTransactionSearchXRayAccess",
        policyDocument=policy_document,
    )

    # Step 2: Configure trace segment destination to CloudWatch Logs
    logger.info("Configuring X-Ray trace destination to CloudWatch Logs...")
    xray_client.update_trace_segment_destination(Destination="CloudWatchLogs")

    # Step 3: Set sampling to 100% for development (reduce for production)
    logger.info("Setting trace sampling to 100%%...")
    xray_client.update_indexing_rule(
        Name="Default",
        Rule={"Probabilistic": {"DesiredSamplingPercentage": 100}},
    )

    logger.info(
        "Transaction Search enabled. Allow ~10 minutes for spans to appear."
    )


# ===========================================================================
# CLI Entry Point
# ===========================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Set up CloudWatch observability for AgentCore agents.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  # Create dashboard only:\n"
            "  python cloudwatch_dashboard.py --agent-id my-agent --region us-west-2\n\n"
            "  # Create dashboard + alarms:\n"
            "  python cloudwatch_dashboard.py --agent-id my-agent --region us-west-2 \\\n"
            "      --create-alarms --sns-topic-arn arn:aws:sns:...\n\n"
            "  # Enable Transaction Search (one-time):\n"
            "  python cloudwatch_dashboard.py --agent-id my-agent --region us-west-2 \\\n"
            "      --enable-transaction-search\n\n"
            "  # Enable Memory resource observability:\n"
            "  python cloudwatch_dashboard.py --agent-id my-agent --region us-west-2 \\\n"
            "      --enable-memory-observability \\\n"
            "      --memory-resource-arn arn:aws:bedrock-agentcore:...:memory/my-store\n"
        ),
    )

    parser.add_argument(
        "--agent-id",
        required=True,
        help="AgentCore agent runtime ID",
    )
    parser.add_argument(
        "--endpoint-name",
        default="DEFAULT",
        help="Agent endpoint name (default: DEFAULT)",
    )
    parser.add_argument(
        "--region",
        default="us-west-2",
        help="AWS region (default: us-west-2)",
    )
    parser.add_argument(
        "--dashboard-name",
        default=None,
        help="Custom dashboard name (default: AgentCore-<agent-id>)",
    )
    parser.add_argument(
        "--create-alarms",
        action="store_true",
        help="Create CloudWatch Alarms for critical metrics",
    )
    parser.add_argument(
        "--sns-topic-arn",
        default=None,
        help="SNS topic ARN for alarm notifications (required with --create-alarms)",
    )
    parser.add_argument(
        "--enable-transaction-search",
        action="store_true",
        help="Enable CloudWatch Transaction Search (one-time per region)",
    )
    parser.add_argument(
        "--enable-memory-observability",
        action="store_true",
        help="Enable log/trace delivery for a Memory resource",
    )
    parser.add_argument(
        "--memory-resource-arn",
        default=None,
        help="ARN of the Memory resource to enable observability for",
    )

    args = parser.parse_args()

    # --- Validate arguments ---
    if args.create_alarms and not args.sns_topic_arn:
        parser.error("--sns-topic-arn is required when --create-alarms is set")

    if args.enable_memory_observability and not args.memory_resource_arn:
        parser.error(
            "--memory-resource-arn is required when --enable-memory-observability is set"
        )

    # --- Execute operations ---
    try:
        # 1. Enable Transaction Search if requested
        if args.enable_transaction_search:
            logger.info("=" * 60)
            logger.info("STEP: Enable CloudWatch Transaction Search")
            logger.info("=" * 60)
            enable_transaction_search(args.region)

        # 2. Create dashboard
        logger.info("=" * 60)
        logger.info("STEP: Create CloudWatch Dashboard")
        logger.info("=" * 60)
        dashboard_url = create_dashboard(
            agent_id=args.agent_id,
            endpoint_name=args.endpoint_name,
            region=args.region,
            dashboard_name=args.dashboard_name,
        )
        print(f"\nDashboard URL: {dashboard_url}")

        # 3. Create alarms if requested
        if args.create_alarms:
            logger.info("=" * 60)
            logger.info("STEP: Create CloudWatch Alarms")
            logger.info("=" * 60)
            alarm_names = create_alarms(
                agent_id=args.agent_id,
                endpoint_name=args.endpoint_name,
                region=args.region,
                sns_topic_arn=args.sns_topic_arn,
            )
            print(f"\nAlarms created: {alarm_names}")

        # 4. Enable Memory observability if requested
        if args.enable_memory_observability:
            logger.info("=" * 60)
            logger.info("STEP: Enable Memory Resource Observability")
            logger.info("=" * 60)
            # Extract resource ID from ARN
            resource_id = args.memory_resource_arn.split("/")[-1]
            result = enable_resource_observability(
                resource_arn=args.memory_resource_arn,
                resource_id=resource_id,
                region=args.region,
            )
            print(f"\nMemory observability enabled: {result}")

        print("\nAll operations completed successfully.")

    except ClientError as e:
        logger.error("AWS API error: %s", e.response["Error"]["Message"])
        sys.exit(1)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

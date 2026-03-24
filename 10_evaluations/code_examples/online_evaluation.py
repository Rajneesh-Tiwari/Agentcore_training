"""
Module 10 - Online Evaluation Example
======================================

This example demonstrates how to set up continuous online evaluation
for a deployed AgentCore agent. Online evaluation automatically samples
and scores live production traffic using built-in and custom evaluators.

Two approaches are shown:
  1. AgentCore Starter Toolkit SDK (higher-level, recommended for quick setup)
  2. AWS SDK (boto3) (lower-level, full control over configuration)

Prerequisites:
  - pip install bedrock-agentcore-starter-toolkit boto3
  - A deployed AgentCore agent (see Module 04)
  - IAM role with permissions for bedrock-agentcore evaluation operations
  - Observability enabled on the agent (traces flowing to CloudWatch)
"""

import boto3
import json
from datetime import datetime


# =============================================================================
# Configuration
# =============================================================================

AWS_REGION = "us-east-1"
ACCOUNT_ID = "123456789012"  # Replace with your AWS account ID

# Agent deployed via AgentCore Runtime
AGENT_ID = "agent_customer_support-ABC123xyz"  # Replace with your agent ID

# IAM role that the evaluation service assumes to read traces and invoke
# the judge model. Must have permissions for:
#   - logs:GetLogEvents, logs:FilterLogEvents (read agent traces)
#   - bedrock:InvokeModel (invoke the judge model)
#   - logs:CreateLogGroup, logs:PutLogEvents (write evaluation results)
EVALUATION_ROLE_ARN = f"arn:aws:iam::{ACCOUNT_ID}:role/AgentCoreEvaluationRole"


# =============================================================================
# Approach 1: AgentCore Starter Toolkit SDK
# =============================================================================

def create_online_eval_with_toolkit():
    """
    Create an online evaluation config using the AgentCore Starter Toolkit.
    This is the simplest approach -- it handles IAM role creation, log group
    discovery, and configuration in a single call.
    """
    from bedrock_agentcore_starter_toolkit import Evaluation

    eval_client = Evaluation()

    # Create the online evaluation configuration.
    # - config_name: Must use underscores (not hyphens), unique in your region.
    # - agent_id: The deployed agent to monitor.
    # - sampling_rate: Percentage of sessions to evaluate (1.0 = 1%).
    # - evaluator_list: Up to 10 evaluators (built-in or custom).
    # - auto_create_execution_role: If True, creates the IAM role for you.
    # - enable_on_create: If True, evaluation starts immediately.

    config = eval_client.create_online_config(
        config_name="customer_support_quality_monitor",
        agent_id=AGENT_ID,
        sampling_rate=10.0,  # Evaluate 10% of production sessions
        evaluator_list=[
            "Builtin.Helpfulness",
            "Builtin.Correctness",
            "Builtin.GoalSuccessRate",
            "Builtin.ToolSelectionAccuracy",
            "Builtin.Harmfulness",
        ],
        config_description="Continuous quality monitoring for customer support agent",
        auto_create_execution_role=True,
        enable_on_create=True,
    )

    print(f"Online evaluation config created:")
    print(f"  Config ID: {config['onlineEvaluationConfigId']}")
    print(f"  Status:    {config['status']}")
    print(f"  Execution: {config.get('executionStatus', 'ENABLED')}")

    return config


# =============================================================================
# Approach 2: AWS SDK (boto3)
# =============================================================================

def create_online_eval_with_boto3():
    """
    Create an online evaluation config using boto3 directly.
    This gives full control over the data source configuration, allowing you
    to evaluate agents that are NOT hosted on AgentCore Runtime (e.g., agents
    running on EC2/ECS that emit traces to CloudWatch).
    """
    client = boto3.client("bedrock-agentcore-control", region_name=AWS_REGION)

    # Option A: Use an AgentCore agent endpoint as data source
    # (The service automatically discovers the agent's CloudWatch log group)

    response_agent_source = client.create_online_evaluation_config(
        onlineEvaluationConfigName="support_agent_eval_v1",
        description="Production quality monitoring with agent endpoint source",
        rule={
            "samplingConfig": {
                "samplingPercentage": 10.0  # Evaluate 10% of traffic
            }
        },
        dataSourceConfig={
            "agentEndpoint": {
                "agentId": AGENT_ID
            }
        },
        evaluators=[
            {"evaluatorId": "Builtin.Helpfulness"},
            {"evaluatorId": "Builtin.Correctness"},
            {"evaluatorId": "Builtin.GoalSuccessRate"},
            {"evaluatorId": "Builtin.ToolSelectionAccuracy"},
            {"evaluatorId": "Builtin.Harmfulness"},
        ],
        evaluationExecutionRoleArn=EVALUATION_ROLE_ARN,
        enableOnCreate=True,
    )

    config_id = response_agent_source["onlineEvaluationConfigId"]
    print(f"Config created (agent source): {config_id}")

    # Option B: Use CloudWatch log groups as data source
    # (For agents hosted outside AgentCore that write traces to CloudWatch)

    LOG_GROUP = "/aws/agentcore/runtimes/my-external-agent"
    SERVICE_NAME = "my_langraph_agent.DEFAULT"

    response_cw_source = client.create_online_evaluation_config(
        onlineEvaluationConfigName="external_agent_eval_v1",
        description="Monitor a LangGraph agent via CloudWatch log groups",
        rule={
            "samplingConfig": {
                "samplingPercentage": 50.0  # Higher sampling for lower traffic
            }
        },
        dataSourceConfig={
            "cloudWatchLogs": {
                "logGroupNames": [LOG_GROUP],
                "serviceNames": [SERVICE_NAME],
            }
        },
        evaluators=[
            {"evaluatorId": "Builtin.Helpfulness"},
            {"evaluatorId": "Builtin.Faithfulness"},
            {"evaluatorId": "Builtin.ResponseRelevance"},
        ],
        evaluationExecutionRoleArn=EVALUATION_ROLE_ARN,
        enableOnCreate=True,
    )

    print(f"Config created (CloudWatch source): {response_cw_source['onlineEvaluationConfigId']}")

    return response_agent_source


# =============================================================================
# Managing Online Evaluation Configurations
# =============================================================================

def list_online_evaluations():
    """List all online evaluation configurations in the region."""
    client = boto3.client("bedrock-agentcore-control", region_name=AWS_REGION)

    response = client.list_online_evaluation_configs()

    print(f"\nOnline Evaluation Configs ({len(response['onlineEvaluationConfigs'])} total):")
    print("-" * 80)

    for config in response["onlineEvaluationConfigs"]:
        print(f"  Name:   {config['onlineEvaluationConfigName']}")
        print(f"  ID:     {config['onlineEvaluationConfigId']}")
        print(f"  Status: {config['executionStatus']}")
        print(f"  Created: {config['createdAt']}")
        print()


def get_online_evaluation_details(config_id: str):
    """Get detailed information about a specific online evaluation config."""
    client = boto3.client("bedrock-agentcore-control", region_name=AWS_REGION)

    response = client.get_online_evaluation_config(
        onlineEvaluationConfigId=config_id
    )

    print(f"\nOnline Evaluation Config Details:")
    print(f"  Name:             {response['onlineEvaluationConfigName']}")
    print(f"  ID:               {response['onlineEvaluationConfigId']}")
    print(f"  Execution Status: {response['executionStatus']}")
    print(f"  Sampling Rate:    {response['rule']['samplingConfig']['samplingPercentage']}%")
    print(f"  Evaluators:")
    for evaluator in response["evaluators"]:
        print(f"    - {evaluator['evaluatorId']}")
    print(f"  Results Log Group: /aws/bedrock-agentcore/evaluations/results/{config_id}")

    return response


def pause_online_evaluation(config_id: str):
    """
    Pause an online evaluation without deleting the configuration.
    When paused, no new traces are evaluated, but the config is preserved.
    Custom evaluators are unlocked when execution is disabled.
    """
    client = boto3.client("bedrock-agentcore-control", region_name=AWS_REGION)

    response = client.update_online_evaluation_config(
        onlineEvaluationConfigId=config_id,
        executionStatus="DISABLED",
    )

    print(f"Evaluation {config_id} paused (DISABLED)")
    return response


def resume_online_evaluation(config_id: str):
    """
    Resume a paused online evaluation.
    Custom evaluators will be locked again when execution is re-enabled.
    """
    client = boto3.client("bedrock-agentcore-control", region_name=AWS_REGION)

    response = client.update_online_evaluation_config(
        onlineEvaluationConfigId=config_id,
        executionStatus="ENABLED",
    )

    print(f"Evaluation {config_id} resumed (ENABLED)")
    return response


# =============================================================================
# Reading Evaluation Results from CloudWatch
# =============================================================================

def query_evaluation_results(config_id: str, minutes_back: int = 60):
    """
    Query evaluation results from the CloudWatch log group created by
    online evaluation. Results are stored in JSON format following
    OpenTelemetry semantic conventions.
    """
    logs_client = boto3.client("logs", region_name=AWS_REGION)

    log_group = f"/aws/bedrock-agentcore/evaluations/results/{config_id}"

    from datetime import timedelta

    end_time = datetime.utcnow()
    start_time = end_time - timedelta(minutes=minutes_back)

    # Use CloudWatch Logs Insights to aggregate scores by evaluator
    query = """
    fields @timestamp, @message
    | parse @message '"evaluatorId":"*"' as evaluator
    | parse @message '"value":*,' as score
    | parse @message '"label":"*"' as label
    | stats avg(score) as avg_score,
            count() as total_evals,
            min(score) as min_score,
            max(score) as max_score
      by evaluator
    | sort evaluator asc
    """

    query_response = logs_client.start_query(
        logGroupName=log_group,
        startTime=int(start_time.timestamp()),
        endTime=int(end_time.timestamp()),
        queryString=query,
    )

    query_id = query_response["queryId"]

    # Poll for query completion
    import time
    while True:
        result = logs_client.get_query_results(queryId=query_id)
        if result["status"] in ("Complete", "Failed"):
            break
        time.sleep(1)

    if result["status"] == "Failed":
        print("Query failed!")
        return

    print(f"\nEvaluation Results Summary (last {minutes_back} minutes):")
    print("-" * 80)
    print(f"{'Evaluator':<35} {'Avg Score':>10} {'Count':>8} {'Min':>8} {'Max':>8}")
    print("-" * 80)

    for row in result["results"]:
        fields = {f["field"]: f["value"] for f in row}
        print(
            f"{fields.get('evaluator', 'N/A'):<35} "
            f"{fields.get('avg_score', 'N/A'):>10} "
            f"{fields.get('total_evals', 'N/A'):>8} "
            f"{fields.get('min_score', 'N/A'):>8} "
            f"{fields.get('max_score', 'N/A'):>8}"
        )

    return result


# =============================================================================
# Setting Up CloudWatch Alarms on Evaluation Metrics
# =============================================================================

def create_quality_alarm(config_id: str):
    """
    Create a CloudWatch Alarm that triggers when the average Helpfulness
    score drops below a threshold. This integrates evaluation results
    into your existing alerting infrastructure.
    """
    cw_client = boto3.client("cloudwatch", region_name=AWS_REGION)

    # Alarm on average Helpfulness score dropping below 0.6 over 1 hour
    cw_client.put_metric_alarm(
        AlarmName=f"AgentEval-Helpfulness-Low-{config_id[:12]}",
        AlarmDescription=(
            "Average Helpfulness score for agent evaluation has dropped "
            "below the acceptable threshold of 0.6. Investigate recent "
            "changes to the agent's system prompt or tool configuration."
        ),
        Namespace="Bedrock-AgentCore/Evaluations",
        MetricName="EvaluationScore",
        Dimensions=[
            {"Name": "EvaluatorId", "Value": "Builtin.Helpfulness"},
            {"Name": "OnlineEvaluationConfigId", "Value": config_id},
        ],
        Statistic="Average",
        Period=3600,  # 1-hour evaluation window
        EvaluationPeriods=1,
        Threshold=0.6,
        ComparisonOperator="LessThanThreshold",
        ActionsEnabled=True,
        AlarmActions=[
            # Replace with your SNS topic ARN for notifications
            f"arn:aws:sns:{AWS_REGION}:{ACCOUNT_ID}:agent-quality-alerts"
        ],
        TreatMissingData="notBreaching",
    )

    print(f"CloudWatch Alarm created for Helpfulness score monitoring")


# =============================================================================
# Main
# =============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("AgentCore Online Evaluation Setup")
    print("=" * 80)

    # Step 1: Create the online evaluation config
    # Uncomment ONE of the approaches below:

    # Approach 1: Starter Toolkit (simpler)
    # config = create_online_eval_with_toolkit()

    # Approach 2: boto3 (full control)
    # config = create_online_eval_with_boto3()

    # Step 2: List all configs
    # list_online_evaluations()

    # Step 3: Check details of a specific config
    # get_online_evaluation_details("your-config-id-here")

    # Step 4: Query recent evaluation results
    # query_evaluation_results("your-config-id-here", minutes_back=60)

    # Step 5: Set up alerting
    # create_quality_alarm("your-config-id-here")

    # Step 6: Pause/resume as needed
    # pause_online_evaluation("your-config-id-here")
    # resume_online_evaluation("your-config-id-here")

    print("\nUncomment the functions above to run each step.")
    print("See README.md for detailed explanations of each approach.")

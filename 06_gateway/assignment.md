# Module 06 — Assignment: Register a REST API and Build an Agent That Uses It

**Estimated time**: 45-60 minutes

## Objective

Register a public REST API as a Gateway Target, synchronize it, and build a simple agent that invokes the API tools through the Gateway's MCP endpoint.

---

## Prerequisites

- AWS account with Bedrock AgentCore access enabled
- Python 3.10+ with the following packages:
  ```bash
  pip install boto3 strands-agents strands-agents-tools-mcp
  ```
- AWS CLI configured (`aws configure`) with a role that has `bedrock-agentcore-gateway:*` permissions
- An S3 bucket in the same region for uploading the OpenAPI spec

---

## Scenario

You are building a customer-support agent that needs to look up weather information for shipping delay explanations. You will connect the free **Open-Meteo weather API** (no API key required) to your agent through Gateway.

Open-Meteo API docs: https://open-meteo.com/en/docs

---

## Tasks

### Task 1: Write the OpenAPI Spec (10 min)

Create an OpenAPI 3.0 spec (`weather-api-openapi.json`) that describes the Open-Meteo current-weather endpoint.

**Requirements:**
- Define `GET /v1/forecast` with the following query parameters:
  - `latitude` (number, required) — geographic latitude
  - `longitude` (number, required) — geographic longitude
  - `current_weather` (boolean, required) — set to `true`
- Server URL: `https://api.open-meteo.com`
- Include meaningful `summary` and `description` fields (these feed into tool discovery)

**Hint**: A minimal spec looks like this (expand it):

```json
{
  "openapi": "3.0.0",
  "info": {
    "title": "Open-Meteo Weather API",
    "version": "1.0.0",
    "description": "Free weather API for current conditions"
  },
  "servers": [
    { "url": "https://api.open-meteo.com" }
  ],
  "paths": {
    "/v1/forecast": {
      "get": {
        "operationId": "getCurrentWeather",
        "summary": "...",
        "description": "...",
        "parameters": [ ... ],
        "responses": { ... }
      }
    }
  }
}
```

Upload the spec to S3:
```bash
aws s3 cp weather-api-openapi.json s3://YOUR_BUCKET/weather-api-openapi.json
```

---

### Task 2: Create a Gateway and Register the API (10 min)

Write a Python script that:

1. Creates a Gateway named `weather-tools-gateway`.
2. Registers the Open-Meteo API as a Gateway Target using the OpenAPI spec from S3.
3. Since Open-Meteo requires no authentication, omit `credentialProviderConfigurations`.
4. Calls `SynchronizeGatewayTargets`.
5. Polls `get_gateway` until status is `ACTIVE`.
6. Calls `search_tools` with the query `"current weather forecast"` and prints the discovered tools.

**Expected output**: You should see at least one tool (e.g., `weather-api__getCurrentWeather`) with a description derived from your OpenAPI spec.

---

### Task 3: Build an Agent That Uses the Weather Tool (15 min)

Write a second Python script (or extend the first) that:

1. Connects to the Gateway's MCP endpoint using `MCPClient` from `strands-agents-tools-mcp`.
2. Creates a `strands.Agent` with the MCP client as its tool source.
3. Sends this prompt to the agent:
   > "What is the current temperature in New York City? Also check the weather in London, UK."
4. The agent should autonomously decide to call the weather tool twice (once per city) and summarize the results.

**Verification**: Confirm that the agent's response includes actual temperature values (not hallucinated) by comparing with https://open-meteo.com.

---

### Task 4: Add a Second Target (10 min)

Extend your Gateway with a second target — a Lambda function that converts temperatures between Celsius and Fahrenheit.

1. Write a simple Lambda function:
   ```python
   def lambda_handler(event, context):
       value = event["temperature"]
       from_unit = event.get("from_unit", "celsius")
       if from_unit.lower() == "celsius":
           converted = (value * 9/5) + 32
           to_unit = "fahrenheit"
       else:
           converted = (value - 32) * 5/9
           to_unit = "celsius"
       return {"converted_temperature": round(converted, 1), "unit": to_unit}
   ```

2. Deploy the Lambda (via CLI or console).

3. Register it as a Lambda Gateway Target with an appropriate `toolSchema`.

4. Call `SynchronizeGatewayTargets` again.

5. Re-run the agent with this prompt:
   > "What is the current temperature in Tokyo? Convert it to Fahrenheit."

   The agent should call the weather tool and then the temperature-conversion tool.

---

### Task 5: Clean Up (5 min)

Delete all resources:
```python
# Delete targets first, then the Gateway
client.delete_gateway_target(gatewayIdentifier=gw_id, targetIdentifier=target_id)
client.delete_gateway(gatewayIdentifier=gw_id)

# Delete the Lambda function
lambda_client.delete_function(FunctionName="temperature-converter")

# Remove the S3 object
s3.delete_object(Bucket="YOUR_BUCKET", Key="weather-api-openapi.json")
```

---

## Deliverables

Submit (or self-check) the following:

| # | Deliverable | Verification |
|---|-------------|-------------|
| 1 | `weather-api-openapi.json` | Valid OpenAPI 3.0 spec with all required fields |
| 2 | Python script for Gateway setup | Creates Gateway, registers target, synchronizes, and discovers tools |
| 3 | Agent script | Agent correctly calls weather tool and returns real temperature data |
| 4 | Extended Gateway with Lambda | Agent calls both weather and conversion tools in a single conversation |
| 5 | Cleanup confirmation | All resources deleted (check with `aws bedrock-agentcore-gateway list-gateways`) |

---

## Bonus Challenges

- **Semantic search test**: Register 5+ OpenAPI specs (use public APIs like JSONPlaceholder, PokéAPI, etc.) in the same Gateway and test whether `search_tools` correctly returns only the relevant tools for different queries.
- **Policy integration**: Create a Cedar policy that allows the weather tool but denies the temperature-conversion tool. Verify the agent receives a denial when it tries to convert.
- **Inbound OAuth**: Configure the Gateway with inbound OAuth using a free identity provider (e.g., Auth0 free tier) and test that unauthenticated requests are rejected.

---

## Common Issues

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `search_tools` returns empty | Forgot to call `SynchronizeGatewayTargets` | Call sync and wait for `ACTIVE` status |
| Sync status is `FAILED` | Invalid OpenAPI spec or unreachable endpoint | Check the spec validates against OpenAPI 3.0; test the endpoint with curl |
| Agent hallucinates instead of calling tools | MCP client not connected or tools not loaded | Verify `mcp_client.list_tools()` returns tools before creating the agent |
| Lambda invocation fails | Gateway IAM role lacks `lambda:InvokeFunction` permission | Update the role's IAM policy to include the Lambda ARN |
| OAuth token error on outbound call | Incorrect `tokenUrl`, `clientId`, or secret ARN | Verify each value; test the token endpoint manually with curl |

# Module 08 -- Assignment: Build a Data Analysis Agent with Code Interpreter

> **Estimated time**: 45-60 minutes
> **Difficulty**: Intermediate
> **Objective**: Build an agent that uses AgentCore Code Interpreter to perform
> multi-step data analysis, including data cleaning, statistical analysis, and
> chart generation.

---

## Scenario

You are building an internal analytics agent for a retail company. The agent
receives a raw sales dataset (CSV), cleans it, computes key business metrics,
and produces a visual summary report. The entire computation must run inside
AgentCore Code Interpreter -- the agent should not perform calculations itself.

---

## Prerequisites

1. **AWS account** with Bedrock AgentCore access enabled
2. **Python 3.10+** with the following packages installed:
   ```bash
   pip install bedrock-agentcore boto3 strands-agents
   ```
3. **IAM permissions** for Code Interpreter (see Module 08 README, Section 1.4)
4. **Model access**: Anthropic Claude Sonnet enabled in Amazon Bedrock console

---

## Dataset

Create (or use the provided) CSV file `sales_raw.csv` with the following structure.
The data intentionally contains quality issues that the agent must handle:

```csv
date,store_id,product,category,quantity,unit_price,discount_pct
2025-01-05,S001,Laptop Pro,Electronics,3,1299.99,10
2025-01-05,S001,USB Cable,Accessories,25,12.99,0
2025-01-05,S002,Laptop Pro,Electronics,2,1299.99,15
2025-01-07,S001,Wireless Mouse,Accessories,10,29.99,5
2025-01-07,S002,Monitor 27",Electronics,4,449.99,0
2025-01-10,S001,Laptop Pro,Electronics,-1,1299.99,0
2025-01-10,S002,USB Cable,Accessories,50,12.99,
2025-01-12,S001,Monitor 27",Electronics,3,449.99,10
2025-01-12,S003,Laptop Pro,Electronics,5,1299.99,20
2025-01-15,S001,Wireless Mouse,Accessories,,29.99,0
2025-01-15,S002,Laptop Pro,Electronics,1,1299.99,0
2025-01-18,S003,USB Cable,Accessories,100,12.99,5
2025-01-18,S001,Monitor 27",Electronics,2,449.99,0
2025-01-20,S002,Wireless Mouse,Accessories,15,29.99,10
2025-01-20,S003,Monitor 27",Electronics,7,449.99,15
2025-01-22,S001,Laptop Pro,Electronics,4,1299.99,0
2025-01-25,S002,USB Cable,Accessories,30,12.99,0
2025-01-25,S003,Wireless Mouse,Accessories,20,29.99,0
2025-01-28,S001,USB Cable,Accessories,40,12.99,10
2025-01-28,S002,Laptop Pro,Electronics,3,1299.99,5
2025-01-30,S003,Monitor 27",Electronics,6,449.99,0
```

**Data quality issues to handle**:
- Row with negative quantity (return/refund -- should be flagged or removed)
- Missing `discount_pct` value (should default to 0)
- Missing `quantity` value (should be handled gracefully)

---

## Tasks

### Task 1: Set Up the Agent (10 min)

Create a Python script `analysis_agent.py` that:

1. Defines an `execute_python` tool that calls AgentCore Code Interpreter
   (refer to `code_examples/code_interpreter_agent.py` for the pattern).
2. Configures a Strands (or LangChain) agent with a system prompt instructing
   it to act as a data analyst.
3. Uses `clearContext: False` so state persists across code executions.

### Task 2: Data Upload and Cleaning (10 min)

Prompt the agent to:

1. Upload the CSV data to the Code Interpreter session (write it to
   `/tmp/sales_raw.csv`).
2. Load the CSV with pandas.
3. Report data quality issues:
   - Number of rows with missing values
   - Number of rows with negative quantities
4. Clean the data:
   - Fill missing `discount_pct` with 0
   - Remove or flag rows with negative quantities
   - Handle missing `quantity` values (drop or impute)
5. Compute a `revenue` column: `quantity * unit_price * (1 - discount_pct/100)`
6. Save the cleaned dataset to `/tmp/sales_clean.csv`.

**Verify**: The agent should print a summary showing the original row count,
rows removed/modified, and final clean row count.

### Task 3: Statistical Analysis (10 min)

Prompt the agent to compute and print:

1. **Total revenue** across all transactions
2. **Revenue by category** (Electronics vs Accessories)
3. **Top 3 products by total revenue**
4. **Revenue by store** (S001, S002, S003)
5. **Average discount percentage** across all transactions
6. **Daily revenue trend** (revenue per date)

**Verify**: All numbers should be computed by Code Interpreter, not the LLM.

### Task 4: Chart Generation (15 min)

Prompt the agent to create two charts:

1. **Bar chart**: Revenue by product, with bars colored by category. Include
   data labels on each bar. Save to `/tmp/chart_revenue_by_product.png`.

2. **Line chart**: Daily revenue trend over time. Include markers at each data
   point and a trend line. Save to `/tmp/chart_daily_trend.png`.

**Verify**: Check that the chart files exist and are valid PNG images.

### Task 5: Summary Report (10 min)

Prompt the agent to generate a plain-text summary report that includes:

1. Data cleaning summary (issues found and how they were resolved)
2. Key metrics (total revenue, top product, top store)
3. Business insight (one observation from the data, e.g., "Electronics
   accounts for X% of revenue but only Y% of transactions")
4. Save the report to `/tmp/analysis_report.txt`

**Verify**: Read the report file and confirm it contains all required sections.

---

## Deliverables

When you are done, you should have:

| File | Description |
|------|-------------|
| `analysis_agent.py` | Your agent script |
| `/tmp/sales_raw.csv` | Original data (uploaded to interpreter) |
| `/tmp/sales_clean.csv` | Cleaned data |
| `/tmp/chart_revenue_by_product.png` | Revenue by product bar chart |
| `/tmp/chart_daily_trend.png` | Daily revenue trend line chart |
| `/tmp/analysis_report.txt` | Summary report |

---

## Evaluation Criteria

| Criterion | Weight | What We Look For |
|-----------|--------|------------------|
| **Tool integration** | 30% | Code Interpreter is correctly set up and called; sessions maintain state across multiple invocations |
| **Data quality handling** | 20% | All three data issues are identified and handled appropriately |
| **Analysis accuracy** | 20% | Statistics are computed by Code Interpreter (not hallucinated by the LLM); numbers are correct |
| **Visualization quality** | 15% | Charts are readable, labeled, and saved as valid PNG files |
| **Code quality** | 15% | Clean code structure, error handling, descriptive prompts |

---

## Bonus Challenges

If you finish early, try these extensions:

1. **Multi-language execution**: Have the agent use JavaScript (instead of
   Python) for one of the analysis steps. Observe how Code Interpreter handles
   language switching.

2. **Error recovery**: Deliberately introduce a bug in one of your prompts
   (e.g., reference a nonexistent column name). Verify that the agent reads
   the stderr, diagnoses the error, and retries with corrected code.

3. **Large file handling**: Generate a synthetic dataset with 100,000 rows,
   upload it via S3 (using the S3 upload path), and run the same analysis.
   Measure execution time differences.

4. **Browser + Code Interpreter combo**: Use the Browser tool to download a
   CSV from a public data source (e.g., a government open data portal), then
   pass it to Code Interpreter for analysis.

---

## Hints

- Use `code_session(region)` as a context manager to handle session lifecycle
  automatically.
- Set `clearContext: False` in every `executeCode` call so pandas DataFrames
  and variables persist between steps.
- If the agent's generated code fails, check the `stderr` field in the
  response for error messages.
- For charts, make sure the agent imports matplotlib with the Agg backend:
  `matplotlib.use('Agg')` before `import matplotlib.pyplot as plt`.
- The system prompt matters -- be explicit that the agent must validate all
  answers through code execution and not rely on LLM reasoning for numbers.

[← Studio](../../README.md) · [Docs](../README.md) · [Short version](../overview.md)

# What Studio does


An agentic analytics platform. Ask your data anything in plain English — a crew
of named agents writes the SQL, runs it (read-only, RBAC-enforced), and renders
Power BI / Tableau-class visualizations you can pin, cross-filter, and share.
Every answer is **verified SQL** run through one governed gate, and anything
that writes (a script, a Spark job) goes through **supervised Jobs** with a
human in the loop. Python that Studio drafts (**Build Python**) is a
**deliverable Studio never executes in-process** — it can run on a **Ray**
cluster as an approved platform run. A chat workflow path builds
dependency-aware, single-source SQL DAGs for Airflow from declarative plans,
using a trusted compiler and administrator-approved publication and execution.
Around these paths sit **governance-as-code** and two deliberately separate
learning channels: **Agent Lightning** controls live recovery and can receive
supported chat/per-agent rewarded rollouts, while complete orchestration labels
enter an encrypted five-contract corpus. Separately operated trainers can use
eligible data to train **self-hosted BitNet** adapters for recurring SQL or the
whole orchestration policy. Recording a run does not
update model weights or activate an adapter; serving and a verified training
result must be configured before learned-scope routing can take over.

**Live demo:** https://studio-production-ac35.up.railway.app

Chat builds Airflow DAGs from the conversation: tick **Build an approval-gated
Airflow DAG from this prompt** in the composer, or ask for one (see below).
Chat's earlier read-only SQL pipelines, and the **Pipelines** and **Pipeline
flow** screens, were removed. A pipeline drafted that way in an old
conversation stays visible as a record of its SQL, still checked against the
reader's current permissions, but it no longer runs.

Chat answers anything, not only questions about your data. A question no
connected source has goes to a general assistant first, which hands it back to
the data agents if it turns out to be about data. Every agent can tell the time
anywhere and read a page with Studio's own reader. A **web toggle** in the
composer (Off, Auto, or a provider) lets it search the web with Bing, Google
(Gemini grounding), Brave or Claude's own search. Bing and Google answers are
shown exactly as they come back, as their terms require. Agents can also read
files from a folder on the machine Studio runs on (`STUDIO_LOCAL_FILES_DIR`).
Answers list the pages, searches and files they used; setup is in
[deploy/web-search](../../deploy/web-search/README.md).

Chat also submits runs to **Airflow, Databricks Jobs, dbt Cloud, Spark on
Kubernetes, and Ray Jobs**, asked for in plain English: **"kick off the daily sales
pipeline on Airflow"**, **"run /opt/jobs/etl.py on Spark on Kubernetes with image
my/spark:3.5 with args --day 2026-11-01"**, **"run `python etl.py` on Ray"**, **"run
Databricks job 123"**, or **"run dbt job 456"**. Supply parameters as JSON, or
open **Run on Airflow / another platform** in the composer to choose a platform
and enter its payload. Every external run requires an administrator's approval
in Jobs. **"Check job status"** follows the selected run; the chat card
also refreshes its status, logs, and quality checks. These commands address
existing DAGs/jobs or an explicit job definition with deployed code; they do
not publish a chat answer as an Airflow DAG or execute generated Python.

For a **new dependency-aware pipeline**, ask **"build an Airflow pipeline"**
and describe the input, transformations, duplicate key/winner rule, and explicit
output tables. Chat drafts supported SQL tasks and their dependencies, asks
about missing details, and offers **Submit for approval** and **Download DAG**.
For either pipeline build path, you can explicitly select one administrator-
registered GitHub repository and up to three pages from configured Confluence
spaces. Studio reads a bounded snapshot of those sources to inform planning;
it never runs repository scripts or page code. The usual SQL checks and, for
Airflow, administrator approval still decide what can execute.
Its SQL checks are static: unlike a read-only bundle, a DAG draft has **not run**.
Successful private recipes can be retrieved for the same or a similar prompt;
exact reuse is revalidated, and changed requirements need model adaptation and
fresh validation. A failed or unconfirmed adaptation is not made runnable.
See [Natural prompts → reusable Airflow SQL DAGs](agents.md#natural-prompts--reusable-airflow-sql-dags)
for the supported scope and deployment requirements. This path is implemented
and locally tested. The [portable runtime guide](../../deploy/portable/README.md)
packages the required Studio worker, Airflow 3, Agent Lightning, recovery-model,
storage, and cloud/Kubernetes contracts; its target-cloud build and live smoke
tests remain operator acceptance gates.

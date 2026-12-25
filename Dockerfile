FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MLFLOW_DISABLE_AGENT_HINT=1

WORKDIR /app

# LightGBM needs OpenMP; MLflow's GitPython dependency expects git.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 git \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 demo

COPY requirements-demo.txt ./
RUN python -m pip install --no-cache-dir -r requirements-demo.txt \
    && python -m pip check

COPY app/ ./app/
COPY src/ ./src/
COPY configs/demo.toml configs/inventory_costs.toml configs/inventory_service.toml configs/split.toml configs/subset_ids.csv ./configs/
COPY .streamlit/config.toml ./.streamlit/config.toml
COPY data/processed/subset_long.parquet ./data/processed/subset_long.parquet
COPY reports/daily_validation/f2a4b6cabb564abda5ebfee262e953cb/rates.parquet ./reports/daily_validation/f2a4b6cabb564abda5ebfee262e953cb/rates.parquet
COPY reports/quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/E5.parquet ./reports/quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/E5.parquet
COPY reports/simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/components.parquet ./reports/simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/components.parquet
COPY reports/simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/later_comparison.csv ./reports/simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/later_comparison.csv
COPY reports/demo/forecast_bundles/9c94cca2343a4e209d031079f5c34766/gru_quantile.parquet ./reports/demo/forecast_bundles/9c94cca2343a4e209d031079f5c34766/gru_quantile.parquet

USER demo

# Fail the build if pinned artifacts or the known demo cases do not work.
RUN python -m app.check_demo

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3).read()"]

CMD ["python", "-m", "streamlit", "run", "app/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]

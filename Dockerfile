# The trained model must already be in models/. The image holds code + model together,
# so one image tag always means one exact combination of the two.
FROM python:3.13-slim

RUN pip install --no-cache-dir uv
WORKDIR /app

# Dependencies first: this slow layer is reused until uv.lock changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-default-groups --no-install-project

COPY src ./src
RUN uv sync --frozen --no-default-groups
COPY models ./models

# Don't run as root: it limits the damage if the app is ever broken into.
RUN useradd --create-home app && mkdir logs && chown app logs
USER app

ARG GIT_SHA=local
ENV GIT_SHA=$GIT_SHA PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Hosting platforms choose the port through $PORT; 8000 is the default elsewhere.
CMD ["sh", "-c", "exec uvicorn house_price.api:app --host 0.0.0.0 --port ${PORT:-8000}"]

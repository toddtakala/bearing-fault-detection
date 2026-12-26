# Build from the repository root: docker build -f edge/Dockerfile --target detector -t bvib-detector .
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY edge/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 app && install -d -o app /state
COPY src/bvib/__init__.py src/bvib/geometry.py src/bvib/features.py src/bvib/stream.py bvib/

FROM base AS sender
RUN pip install --no-cache-dir "pandas==3.*"
COPY src/bvib/io.py src/bvib/io.py
COPY edge/sender.py edge/load.py edge/broker.py ./
# bvib.io looks for the data two folders above itself, so the package lives at /app/src/bvib here and data/raw is mounted at /app/data/raw
RUN mv bvib/* src/bvib/ && rmdir bvib
ENV PYTHONPATH=/app/src
USER app
ENTRYPOINT ["python", "sender.py"]

# The whole test suite and the release gate (tests that need raw recordings or torch skip themselves)
FROM python:3.12-slim AS checks
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=/repo/src:/repo/scripts
WORKDIR /repo
COPY pyproject.toml edge/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt pytest pandas pyarrow duckdb matplotlib scikit-learn statsmodels lifelines PyWavelets
COPY . .
CMD ["sh", "-c", "pytest -q -rs && python scripts/gate.py"]

FROM base AS recorder
COPY edge/recorder.py edge/inbox.py edge/broker.py ./
USER app
CMD ["python", "recorder.py"]

FROM base AS detector
COPY edge/machines.json /config/machines.json
COPY edge/detector.py edge/broker.py ./
USER app
VOLUME /state
HEALTHCHECK --interval=10s --timeout=3s CMD test $(( $(date +%s) - $(stat -c %Y /state/alive) )) -lt 15
CMD ["python", "detector.py"]

# The streaming tests inside the detector's own image, so also on ARM
FROM detector AS detector-test
USER root
RUN pip install --no-cache-dir pytest PyWavelets
COPY tests/test_stream.py /tests/
USER app
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "/tests/test_stream.py"]

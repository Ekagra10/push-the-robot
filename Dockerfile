# The demo itself needs only Python, so this image is small and builds in seconds.
FROM python:3.12-slim AS demo
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY demo.py ./
COPY web ./web
EXPOSE 8000
CMD ["python", "demo.py", "--host", "0.0.0.0", "--no-browser"]

# For the hands-on lab: docker build --target lab -t pip-lab .
FROM python:3.12-slim AS lab
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["bash"]

# Plain "docker build ." gives the demo.
FROM demo

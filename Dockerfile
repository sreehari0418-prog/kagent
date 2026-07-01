FROM python:3.12-slim

# kubectl
RUN apt-get update && apt-get install -y curl ca-certificates && \
    curl -LO "https://dl.k8s.io/release/$(curl -sL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" && \
    install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl && \
    rm kubectl && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY main.py .
COPY tools/ tools/
COPY ui/ ui/

# No external Python dependencies — stdlib only
EXPOSE 8080
CMD ["python", "main.py"]

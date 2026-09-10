FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3.12 \
        python3.12-venv \
        python3-pip \
        postgresql \
        postgresql-client \
        libpq5 \
        git \
        curl \
        sudo \
    && rm -rf /var/lib/apt/lists/*

USER ubuntu

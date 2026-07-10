# Dockerfile
#  Description: Base Python tier image for the AI Ready Workshop.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#
# Mirrors the "base" infrastructure layer of the Nectar ai-ready image;
# advanced tiers (deep learning / LLM) would extend this image with extra
# libraries and larger compute flavors.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt && rm /tmp/requirements.txt

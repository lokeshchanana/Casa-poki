#!/usr/bin/env bash
# Runs core agent-hub unit tests inside the running agent-hub container.
set -euo pipefail

sudo docker exec agent-hub python3 -m unittest \
  tests/test_dream_loop.py \
  tests/test_quorum.py \
  tests/test_skill_loader.py \
  tests/test_discovery_tools.py \
  -v

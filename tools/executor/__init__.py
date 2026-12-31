"""Trusted checks for the executor workflow (`.github/workflows/executor.yml`).

The workflow runs a coding agent on a brief the OpenClaw coordinator posts and the
maintainer approves with `/execute`. These modules hold every decision the workflow
makes about untrusted text, so they can be tested: `brief` parses and gates the
brief, and `paths` checks the agent's changes before anything is pushed. Both run
from a checkout of `main`, never from the agent's tree.
"""

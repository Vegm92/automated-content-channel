# Automated Content Channel

A fully automated short-form video creation pipeline designed to produce cinematic content for social media platforms using multi-agent swarms.

## Overview

This project was built to automate the end-to-end process of content creation. It leverages AI agents to handle scriptwriting, research, visual planning, and coordination, resulting in a system that can produce high-quality vertical videos with minimal human intervention.

## Objective

The primary objective was to demonstrate the power of **Multi-Agent Systems** in creative workflows. By breaking down the complex process of video production into specialized agent tasks, we achieved a level of consistency and speed that would be impossible for a single human or a linear automation script.

## Why we built it

- **Efficiency**: To reduce the time from "trending topic" to "shippable video" from hours to minutes.
- **Scalability**: To enable the management of multiple content channels simultaneously.
- **AI native**: To push the boundaries of what's possible with current LLMs (Claude) and automation tools (n8n).

## Technology Stack

- **n8n**: Orchestration engine for the multi-agent workflow.
- **Python**: Core logic for media processing and agent implementations.
- **Claude API (Anthropic)**: The intelligence behind the agents (Scriptwriting, Persona, Visual prompts).
- **Muapi.ai**: Integration for specialized media generation/processing.

## Project Structure

- `/agents`: Specialized Python scripts for different agent roles.
- `/n8n`: Workflow exports for the orchestration layer.
- `/lib`: Shared utilities for API integrations and file management.
- `run_pipeline.py`: Main entry point to trigger the automated flow.

## Getting Started

1.  Clone the repository.
2.  Install dependencies: `pip install -r requirements.txt`.
3.  Configure your `.env` file with Claude and Muapi.ai keys.
4.  Import the n8n workflows from the `/n8n` directory.
5.  Run the pipeline: `python run_pipeline.py`.

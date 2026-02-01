# Backboard Marketplace

A marketplace application for BoB OSS (Build on Backboard Open Source Software) built on the Backboard open source platform.

## What It Is

Backboard Marketplace is an app marketplace that enables discovery, submission, and management of applications built on the Backboard ecosystem. It provides a centralized hub for sharing and accessing Backboard-based applications.

## How It Works

The application runs locally and uses Backboard memory for state management and labeling. All application data, metadata, and labels are stored in Backboard, ensuring a consistent and persistent state without relying on local filesystem storage or in-memory data structures.

## How to Run

Simply execute the startup script:

```bash
./start.sh
```

The script will:
- Check for required dependencies (Docker, docker-compose)
- Validate your Backboard API key configuration
- Build and start the application containers
- Launch the server on `http://localhost:5001`

Make sure you have a `.env` file with your `BACKBOARD_API_KEY` configured before running.

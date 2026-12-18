# Fog Mode

A serverless train-connection monitor built for **WeMakeDevs x AWS Winter Hacks** that predicts whether a passenger will make a connecting train during winter fog delays using historical corridor transit times.

## AWS Architecture
- **AWS Amplify**: Hosts the React + Vite frontend (`frontend/`).
- **AWS Lambda (C++ `provided.al2023`)**: `backend/cpp_engine/` computes empirical catch probability and average arrival time from historical segment durations.
- **AWS Lambda (Python 3.12)**: `backend/py_orchestrator/` orchestrates DynamoDB queries, invokes the C++ engine, exposes a Function URL, and processes scheduled checks.
- **Amazon DynamoDB**: Stores `FogMode_ActiveTrips`, `FogMode_SegmentHistory`, and `FogMode_Schedules`.
- **Amazon EventBridge**: Triggers the orchestrator every 5 minutes to re-evaluate active trips.
- **Amazon SNS**: Sends alerts with backup train options when catch probability falls below 60%.

## Local Setup
1. Seed DynamoDB:
   ```bash
   python backend/seed_data.py
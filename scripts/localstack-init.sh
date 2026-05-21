#!/bin/bash
awslocal s3 mb s3://portal-raw-logs 2>/dev/null || true
awslocal s3 mb s3://portal-artifacts 2>/dev/null || true
awslocal s3 mb s3://portal-source-maps 2>/dev/null || true
awslocal s3 mb s3://portal-agent-packages 2>/dev/null || true

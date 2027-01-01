#!/bin/sh
cd "$(dirname "$0")"
PYTHONPATH=src python3 pack_entry.py

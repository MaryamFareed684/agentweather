"""Hopsworks Model Registry login (Week 3)."""

import os

import hopsworks
from dotenv import load_dotenv


def get_model_registry():
    """Log in to Hopsworks with the key from .env and return the Model Registry."""
    load_dotenv()
    api_key = os.getenv("HOPSWORKS_API_KEY")
    if not api_key:
        raise RuntimeError("HOPSWORKS_API_KEY is missing in .env")

    project = hopsworks.login(
        api_key_value=api_key,
        project=os.getenv("HOPSWORKS_PROJECT"),
    )
    return project.get_model_registry()
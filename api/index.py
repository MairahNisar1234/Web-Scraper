"""
Vercel Python serverless entry point.
Vercel's @vercel/python runtime discovers a WSGI `app` object in this file
and routes requests to it (see vercel.json for the route configuration).
"""

import os
import sys

# Ensure the project root (parent of this api/ folder) is importable,
# regardless of Vercel's working directory for the function.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.app import app  # noqa: E402, F401

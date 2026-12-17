"""
Development server: python run.py
On a Mac, port 5000 may be taken by AirPlay; use PORT=5001 python run.py
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))

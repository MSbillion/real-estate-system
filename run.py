"""
Entry point. Start the development server with:

    python run.py

then open http://127.0.0.1:5000 in the browser.
(On a Mac, port 5000 may be used by AirPlay; then run:  PORT=5001 python run.py)
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # debug=True: auto-reload on code changes + detailed error pages.
    # Never use debug mode in production.
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))

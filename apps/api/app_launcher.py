import os

import uvicorn

from app.main import app


if __name__ == "__main__":
    # Inherited by the AI tools this starts; their output needs UTF-8 on Windows.
    os.environ["PYTHONUTF8"] = "1"
    uvicorn.run(app, host="127.0.0.1", port=8000)

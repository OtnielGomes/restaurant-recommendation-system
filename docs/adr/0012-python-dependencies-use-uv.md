# Python dependencies use uv

`pyproject.toml` declares the Python package, its dependencies, and pytest. `uv.lock` is the resolution that ships. The API image installs with `uv sync --frozen`. `requirements.txt` is removed once that lock exists, so the image cannot drift from a second pin. The web app stays on npm and `package-lock.json`. pip with a requirements file was rejected because the repo would then carry two Python pins. uv does not take over the Node app.

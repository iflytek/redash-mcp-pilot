# Installation

## Option A: Docker Compose (recommended)

```bash
git clone https://github.com/iflytek/redash-mcp-pilot.git
cd redash-mcp-pilot
cp .env.example .env   # set REDASH_URL and REDASH_API_KEY
```

Development (builds from source, mounts code read-only):

```bash
docker compose --profile dev up -d redash-mcp-pilot-dev
```

Production (pulls the published image):

```bash
docker compose up -d
```

The MCP endpoint is `http://localhost:8000/mcp`.

## Option B: From source

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
REDASH_URL=http://your-redash-host:8080 REDASH_API_KEY=xxx python -m redash_mcp_pilot
```

Or install as a package:

```bash
pip install .
redash-mcp-pilot   # console script
```

## Option C: Plain Docker

```bash
docker build -t redash-mcp-pilot .
docker run -d --name redash-mcp-pilot \
  -p 8000:8000 \
  -e REDASH_URL='http://your-redash-host:8080' \
  -e REDASH_API_KEY='your_api_key' \
  redash-mcp-pilot
```

## Optional: screenshot support

Screenshots require Playwright and Chromium (not included in the default image to keep it small):

```bash
pip install playwright
playwright install chromium --with-deps
```

Then restart the server. Without Playwright, the rest of the tools work normally; screenshot tools return clear installation guidance and `redash_help(category="screenshot")` reports `available: false`.

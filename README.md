# Trade Opportunities API

**Trade Opportunities API** is a FastAPI-based backend service designed to analyze market data and provide structured, AI-generated trade opportunity insights for specific sectors in India.

The project exists to automate the aggregation of market intelligence from multiple sources (news, government portals, industry bodies) and utilize Large Language Models (LLMs) like Google Gemini to synthesize this data into actionable, easy-to-read markdown reports.

## Features

- **Comprehensive Sector Analysis:** On-the-fly markdown reports covering market landscape, export/import opportunities, key players, regulations, and risk analysis.
- **Multi-Source Data Collection:** Aggregates real-time information from web searches, news articles, and targeted government/industry portals using DuckDuckGo search integration.
- **AI-Powered Insights:** Utilizes Google Gemini API with expert prompt engineering to draft insightful, data-driven reports.
- **Hybrid Security:** Supports API Key authentication alongside guest access tracking.
- **Rate Limiting:** Protects endpoints from abuse, allowing configuration per-minute and per-hour limits.
- **Session Tracking & Caching:** In-memory caching for API responses and search data to improve latency and reduce external API costs.
- **Extensive Validation:** Robust input validation via Pydantic and explicit sector allow-listing.
- **Auto-generated Documentation:** Built-in Swagger UI and ReDoc for seamless API exploration.

## Prerequisites

- Python 3.9 or higher
- [Google AI Studio API Key](https://aistudio.google.com/) for Gemini (required for full AI functionality)

## Installation Steps

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-username/trade-opportunities-api.git
   cd trade-opportunities-api
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables:**
   ```bash
   cp .env.example .env
   ```
   Open the `.env` file and fill in your specific configurations, primarily `GEMINI_API_KEY`.

## Usage Examples

### Starting the Server

You can start the server using the provided `run.py` script:
```bash
python run.py
```

Or using `uvicorn` directly:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Testing the Endpoint

**As a Guest (Subject to stricter limits):**
```bash
curl http://localhost:8000/analyze/pharmaceuticals
```

**With an API Key:**
```bash
curl -H "X-API-Key: your_api_key_here" http://localhost:8000/analyze/technology
```

## API Documentation

Once the server is running, you can access the interactive API documentation at:
- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GEMINI_API_KEY` | Google Gemini API Key | `""` |
| `SERPAPI_KEY` | (Optional) SerpAPI Key for Google search | `""` |
| `APP_NAME` | Name of the Application | `Trade Opportunities API` |
| `DEBUG` | Enable debug mode / reload | `False` |
| `LOG_LEVEL` | Logging verbosity (e.g., INFO, DEBUG) | `INFO` |
| `HOST` | Server host | `0.0.0.0` |
| `PORT` | Server port | `8000` |
| `SECRET_KEY` | Key for hashing passwords (change in prod!) | `change-me-in-production-please` |
| `RATE_LIMIT_PER_MINUTE` | Max requests per minute per IP/User | `10` |
| `RATE_LIMIT_PER_HOUR` | Max requests per hour per IP/User | `100` |
| `SESSION_EXPIRY_MINUTES`| Idle time before a session expires | `30` |
| `GEMINI_MODEL` | Gemini Model to Use | `gemini-1.5-flash` |
| `AI_CACHE_TTL` | AI Report Cache Time-To-Live (seconds) | `3600` |
| `SEARCH_CACHE_TTL` | Scraped data Cache Time-To-Live (seconds)| `1800` |

## Rate Limits

The API uses `slowapi` to enforce rate limits based on client IP or authenticated Username.
Currently configured limits (modifiable via env vars):
- 10 requests per minute
- 100 requests per hour

Exceeding these limits will result in an `HTTP 429 Too Many Requests` response containing a `Retry-After` header.

## Authentication

The API supports a hybrid authentication approach:

1. **API Keys**: You can register an account via `POST /auth/register`. A unique API Key will be generated. Use this key by passing it in the `X-API-Key` HTTP Header.
2. **Guest Access**: Users without an API Key can still use the API, but rate-limiting runs against their IP address. This is suitable for casual testing.

**Authentication Headers:**
```http
X-API-Key: abc123xyz
```

## Error Codes

The API uses standard HTTP Status codes:

| HTTP Code | Description | Meaning |
|-----------|-------------|---------|
| `200` | OK | Request succeeded. |
| `201` | Created | Successfully registered a new user. |
| `400` | Bad Request | Invalid input (e.g., unsupported sector name). |
| `401` | Unauthorized | Invalid API Key or Failed Login. |
| `409` | Conflict | Registration failed (Username already taken). |
| `422` | Unprocessable Entity | Validation Error (e.g., missing required fields). |
| `429` | Too Many Requests | Rate limit exceeded. Back off and try again. |
| `500` | Internal Server Error | Unexpected system failure. |
| `503` | Service Unavailable | External API (Gemini/DuckDuckGo) failed. |

## Architecture Diagram

```
[ Client / Browser ]
         │
         ▼ (HTTP GET /analyze/{sector})
┌─────────────────────────┐     429 Too Many Requests
│   FastAPI Application   ├──────────────────────────┐
└────────┬────────────────┘                          │
         │ (Validate Sector, Auth, Session)          │
         ▼                                           │
┌─────────────────────────┐                          │
│    Report Generator     │                          │
└────────┬────────────┬───┘                          │
         │            │                              │
         ▼            ▼                              │
┌──────────────┐ ┌──────────────┐                    │
│Data Collector│ │  AI Analyzer │ <──> Cache Store   │
│(DuckDuckGo,  │ │(Google Gemini│                    │
│ Scraping)    │ │ Prompting)   │                    │
└──────┬───────┘ └──────┬───────┘                    │
       │                │                            │
       ▼                ▼                            │
[External Web]    [Gemini API]                       ▼
                                                [ Rate Limiter ]
```

## Testing

The project uses `pytest` and `fastapi.testclient` for testing.
Tests are located in the `tests/` directory.

To run the test suite:
```bash
pytest
```
To run tests with output:
```bash
pytest -v -s
```
*(Note: Some tests hit external endpoints and might fail if network or Gemini API isn't correctly configured. These should ideally be mocked in a larger test suite).*

## Limitations

- **In-Memory Storage:** Sessions, Users, and Rate limits are currently maintained in memory. Restarting the server clears all accounts and cache. This is intentional for simplicity in this specific build iteration.
- **DuckDuckGo Limits:** Extensive rapid calls might trigger temporary blocks from DuckDuckGo's unofficial API endpoints.
- **External Dependency:** Relies heavily on Google Gemini's availability and parsing logic.

## Future Enhancements

- **Persistent Database Integration:** Swap out the in-memory dictionaries for PostgreSQL or MongoDB for robust user, session, and cache tracking.
- **Redis Caching:** Implement a dedicated Redis server for distributed rate-limiting and response caching across server workers.
- **Background Tasks (Celery):** Offload data scraping and AI report generation to background workers and implement a webhook/polling system to return data asynchronously.
- **Advanced Scraping:** Implement Selenium or Playwright for scraping JavaScript-heavy government/market portals.
- **Dynamic PDF/Docx Export:** Add functionalities to download the markdown reports in PDF or Word formats.
# Trade-Opportunities-API

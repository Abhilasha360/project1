import time
from fastapi import FastAPI, HTTPException, Request
from prometheus_client import Counter, Histogram, make_wsgi_app
from starlette.middleware.wsgi import WSGIMiddleware
from starlette.responses import JSONResponse

# --- 1. FastAPI App Initialization ---
app = FastAPI(title="News Aggregator API")

# --- 2. Prometheus Metrics Setup ---
# Request Counter: Increments on every request
REQUEST_COUNT = Counter(
    'http_requests_total', 'Total HTTP Requests', ['method', 'endpoint']
)
# Request Latency (Histogram): Tracks request duration
REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds', 'HTTP Request Latency', ['method', 'endpoint']
)
# Error Counter: Increments on internal server errors (5xx)
ERROR_COUNT = Counter(
    'http_errors_total', 'Total HTTP Errors', ['method', 'endpoint']
)

# Function to integrate Prometheus /metrics endpoint
def metrics_app():
    return make_wsgi_app()

# Add a /metrics endpoint to the FastAPI app using WSGIMiddleware
app.mount("/metrics", metrics_app())

# --- 3. Middleware for Automatic Metric Collection ---
@app.middleware("http")
async def add_metric_middleware(request: Request, call_next):
    method = request.method
    endpoint = request.url.path
    
    # Start timer
    start_time = time.time()
    
    try:
        # Process the request
        response = await call_next(request)
    except Exception as e:
        # Increment error counter if an exception occurs
        ERROR_COUNT.labels(method=method, endpoint=endpoint).inc()
        raise e
    
    # Calculate duration and record latency
    process_time = time.time() - start_time
    REQUEST_LATENCY.labels(method=method, endpoint=endpoint).observe(process_time)
    
    # Increment total request counter
    REQUEST_COUNT.labels(method=method, endpoint=endpoint).inc()
    
    # Check for HTTP 5xx errors and increment error counter
    if 500 <= response.status_code < 600:
        ERROR_COUNT.labels(method=method, endpoint=endpoint).inc()

    return response


# --- 4. API Endpoints ---
# Mock data structure
MOCK_NEWS = {
    "top-headlines": [
        {"title": "Global Tech Summit Kicks Off", "source": "NewsAPI"},
        {"title": "Market Trends Upward", "source": "GoogleNews"}
    ],
    "sports": [
        {"title": "Local Team Wins Championship", "source": "SportsFeed"}
    ],
    "tech": [
        {"title": "New AI Chip Announced", "source": "TechDaily"}
    ],
}

@app.get("/top-headlines")
async def top_headlines():
    # Simulate API call/processing time
    time.sleep(0.1) 
    return {"status": "ok", "articles": MOCK_NEWS["top-headlines"]}

@app.get("/category")
async def get_category_news(name: str):
    time.sleep(0.05)
    category = name.lower()
    if category in MOCK_NEWS:
        return {"status": "ok", "category": category, "articles": MOCK_NEWS.get(category)}
    raise HTTPException(status_code=404, detail=f"Category '{name}' not found.")

@app.get("/search")
async def search_news(query: str):
    # Simulate an internal server error 10% of the time for error monitoring test
    if hash(query) % 10 == 0:
        raise HTTPException(status_code=500, detail="Simulated Internal Server Error")
        
    time.sleep(0.2)
    return {"status": "ok", "query": query, "articles": [
        {"title": f"Search result for {query}", "source": "Various"}
    ]}

# --- 5. Main Execution Block (for local testing) ---
if __name__ == "__main__":
    import uvicorn
    # Use 0.0.0.0 for Docker compatibility
    uvicorn.run(app, host="0.0.0.0", port=5000)
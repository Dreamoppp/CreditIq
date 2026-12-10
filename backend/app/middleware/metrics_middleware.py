import time

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


HTTP_REQUESTS_TOTAL = Counter(
    "creditiq_http_requests_total",
    "Total HTTP requests processed by CreditIQ API",
    ["method", "path", "status_code"],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "creditiq_http_request_latency_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

PREDICTION_REQUESTS_TOTAL = Counter(
    "creditiq_predictions_total",
    "Total credit risk predictions executed",
    ["risk_category", "source"],
)

PREDICTION_LATENCY_SECONDS = Histogram(
    "creditiq_prediction_latency_seconds",
    "ML inference + SHAP latency in seconds",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0),
)

MODEL_AVAILABILITY_GAUGE = Gauge(
    "creditiq_active_model_available",
    "1 if an active checksum-verified ML model is loaded, 0 otherwise",
)

DRIFT_OVERALL_PSI_GAUGE = Gauge(
    "creditiq_latest_overall_psi",
    "Most recent overall Population Stability Index across monitored features",
)

DRIFT_PREDICTION_PSI_GAUGE = Gauge(
    "creditiq_latest_prediction_psi",
    "Most recent Population Stability Index for predicted default probability",
)


class PrometheusMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        route = request.scope.get("route")
        route_path = route.path if route is not None else request.url.path
        if route_path != "/metrics":
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method,
                path=route_path,
                status_code=str(response.status_code),
            ).inc()
            HTTP_REQUEST_LATENCY_SECONDS.labels(
                method=request.method,
                path=route_path,
            ).observe(elapsed)
        return response

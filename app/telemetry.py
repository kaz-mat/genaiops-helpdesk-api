"""トレース（OpenTelemetry）の準備: span を作り、送り先（Phoenix など）へ OTLP で送る
送り先は .env の OTEL_EXPORTER_OTLP_ENDPOINT（例: http://127.0.0.1:6006）。空なら送らない（テストなど）
"""
import os

from opentelemetry import propagate, trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.google_genai import GoogleGenAiSdkInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

tracer = trace.get_tracer("helpdesk")     # 自分で span を作るときに使う


def setup_tracing(service_name: str) -> None:
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        # まとめて裏で送る（アプリの処理を待たせない）
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    GoogleGenAiSdkInstrumentor().instrument()           # Gemini の呼び出しを自動で span にする


def current_trace() -> dict:
    """いまのトレースのしるし（traceparent）を辞書にして返す（ジョブの引数に入れて渡す）"""
    carrier: dict = {}
    propagate.inject(carrier)
    return carrier


def trace_from(carrier: dict | None):
    """ジョブの引数で受け取ったしるしから、トレースの続きを作る"""
    return propagate.extract(carrier or {})

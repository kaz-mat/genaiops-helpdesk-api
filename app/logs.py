"""ログを1行1つの JSON で出す（structlog）。すべての行に、同じリクエストのしるし（trace_id）を付ける"""
import logging

import structlog
from opentelemetry import trace


def add_trace_id(logger, method_name, event_dict):
    """いま動いている span の trace_id を、ログの行に足す（Phoenix のトレースとつなぐしるし）"""
    span_context = trace.get_current_span().get_span_context()
    if span_context.is_valid:
        event_dict["trace_id"] = format(span_context.trace_id, "032x")
    return event_dict


def setup_logging(level: str = "INFO") -> None:
    shared = [
        structlog.contextvars.merge_contextvars,              # bind_contextvars で付けた値
        add_trace_id,                                         # trace_id
        structlog.processors.add_log_level,                   # レベル（info・warning・error）
        structlog.processors.TimeStamper(fmt="iso", utc=True),  # 時刻（UTC）
    ]
    structlog.configure(
        processors=shared + [structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory())
    handler = logging.StreamHandler()
    handler.setFormatter(structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,          # logging.getLogger で書いたログ（ライブラリのログ）にも同じ項目を足す
        processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    structlog.processors.format_exc_info,             # 例外は文字にする
                    structlog.processors.JSONRenderer(ensure_ascii=False)]))  # 日本語はそのまま
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    logging.getLogger("httpx").setLevel(logging.WARNING)   # 外への呼び出しの1行ずつのログは出さない

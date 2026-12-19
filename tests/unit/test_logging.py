import json
import logging

from sentinel.common.logging import JsonFormatter


def test_json_formatter_includes_correlation_ids():
    record = logging.LogRecord("sentinel", logging.INFO, "", 0, "batch stored", (), None)
    record.batch_id = "batch-123"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["message"] == "batch stored"
    assert payload["batch_id"] == "batch-123"

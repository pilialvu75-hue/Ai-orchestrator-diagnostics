from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase, main

from jsonschema import Draft202012Validator

SCHEMA = json.loads(Path("schemas/diagnostic-event-v2.schema.json").read_text())
CHECK = Draft202012Validator(SCHEMA, format_checker=Draft202012Validator.FORMAT_CHECKER)
GOOD = dict(
    schema="ai-orchestrator.diagnostics.event.v2",
    producer="ram_sentinel", producer_version="1", platform="android",
    instance="11111111-2222-4333-8444-555555555555",
    session="99999999-2222-4333-9444-555555555555",
    timestamp="2026-12-09T14:23:00Z",
    event="RAM_PRESSURE_CRITICAL", severity="critical",
    fields={"free_mb": 700, "threshold_mb": 600},
)

class TestSentinel(TestCase):
    def test_allowed_cases(self):
        Draft202012Validator.check_schema(SCHEMA)
        exit_event = dict(GOOD, event="SENTINEL_EXIT", severity="error", fields={"reason":"LOW_MEMORY"})
        for event in (GOOD, exit_event, dict(GOOD, producer="wemuldroid", severity="info",
                                            event="APP_START", fields={"uptime_sec": 12})):
            self.assertTrue(CHECK.is_valid(event))

    def test_rejects_foreign_or_unbounded_data(self):
        for updates in (
            {"instance": "Roberto-S24"}, {"session": "local-1"}, {"correlation_id": "extra"},
            {"platform": "windows"}, {"timestamp": "2026-12-09T14:23:05Z"},
            {"severity": "info"}, {"fields": {"free_mb": "700", "threshold_mb": 600}},
            {"fields": {"free_mb": 700, "threshold_mb": 600, "package": "example.app"}},
            {"fields": {"free_mb": -1, "threshold_mb": 600}},
            {"fields": {"free_mb": 700}}, {"event": "OTHER_APP_EXIT"},
            {"event": "SENTINEL_EXIT", "fields": {"reason": "arbitrary text"}},
        ):
            with self.subTest(updates=updates):
                event = deepcopy(GOOD)
                event.update(updates)
                self.assertFalse(CHECK.is_valid(event))

if __name__ == "__main__":
    main()

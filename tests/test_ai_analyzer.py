import unittest
from unittest import mock

import config
from agent import render_report_html
from services.ai_analyzer import AIAnalyzer, EmailAnalysis, EmailTriage


class AIAnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.emails = [
            {
                "id": "important-1",
                "from": "Ana <ana@cliente.com>",
                "subject": "Aprobación requerida",
                "date": "Fri, 19 Sep 2026 09:00:00 -0500",
                "body": "Por favor aprueba la propuesta antes del lunes.",
                "list_unsubscribe": "",
                "link": "https://mail.google.com/mail/u/0/#inbox/important-1",
            },
            {
                "id": "promo-1",
                "from": "Ofertas <news@tienda.com>",
                "subject": "50% de descuento",
                "date": "Fri, 19 Sep 2026 10:00:00 -0500",
                "body": "Compra hoy.",
                "list_unsubscribe": "<https://tienda.com/unsubscribe>",
                "link": "https://mail.google.com/mail/u/0/#inbox/promo-1",
            },
        ]

    def test_only_selected_messages_feed_the_report(self):
        analyzer = AIAnalyzer()
        responses = iter([
            {"important_email_ids": ["important-1"]},
            {
                "summary_overview": "Hay una aprobación pendiente.",
                "todo_list": [
                    {
                        "priority": "HIGH",
                        "task": "Aprobar propuesta",
                        "context": "Solicitud de Ana",
                        "deadline": "Lunes",
                        "email_link": "https://mail.google.com/mail/u/0/#inbox/important-1",
                    }
                ],
                "calendar_events": [],
            },
        ])
        analyzer._generate_json = lambda _prompt, schema: schema.model_validate(next(responses))

        report = analyzer.analyze_emails(self.emails)

        self.assertEqual(report["todo_list"][0]["task"], "Aprobar propuesta")
        self.assertNotIn("promo-1", str(report))

    def test_unknown_links_are_removed_from_model_output(self):
        analyzer = AIAnalyzer()
        responses = iter([
            {"important_email_ids": ["important-1"]},
            {
                "summary_overview": "Resumen.",
                "todo_list": [
                    {
                        "priority": "LOW",
                        "task": "Revisar",
                        "context": "Ana",
                        "deadline": "Sin fecha",
                        "email_link": "https://example.com/phishing",
                    }
                ],
                "calendar_events": [],
            },
        ])
        analyzer._generate_json = lambda _prompt, schema: schema.model_validate(next(responses))

        report = analyzer.analyze_emails(self.emails)

        self.assertEqual(report["todo_list"][0]["email_link"], "")

    def test_bad_items_are_dropped_not_fatal(self):
        analysis = EmailAnalysis.model_validate({
            "summary_overview": "Resumen.",
            "todo_list": [
                {"priority": "urgent", "task": "x" * 900, "context": "c"},
                {"priority": "HIGH", "task": ""},
            ],
            "calendar_events": [
                {"title": "Reunión", "date": "mañana", "time": "10:00", "duration_minutes": 60},
                {"title": "Demo", "date": "2026-12-22", "time": "09:30", "duration_minutes": 600},
            ],
        })
        self.assertEqual(len(analysis.todo_list), 1)
        self.assertEqual(analysis.todo_list[0].priority, "MEDIUM")
        self.assertEqual(len(analysis.todo_list[0].task), 500)
        self.assertEqual([e.title for e in analysis.calendar_events], ["Demo"])
        self.assertEqual(analysis.calendar_events[0].duration_minutes, 480)

    def test_cascade_skips_retired_and_overloaded_models(self):
        analyzer = AIAnalyzer()
        analyzer.api_key = "test-key"
        analyzer.model = "retired"
        calls = []

        def fake_post(url, **_kwargs):
            model = url.split("/models/")[1].split(":")[0]
            calls.append(model)
            response = mock.Mock()
            if model == "retired":
                response.status_code = 404
            elif model == config.GEMINI_MODEL_OPTIONS[0]:
                response.status_code = 503
            elif model == config.GEMINI_MODEL_OPTIONS[1]:
                response.status_code = 200
                response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "no es json"}]}}]}
            else:
                response.status_code = 200
                response.json.return_value = {"candidates": [{"content": {"parts": [{"text": '{"important_email_ids": ["a"]}'}]}}]}
            return response

        with mock.patch("services.ai_analyzer.requests.post", side_effect=fake_post), \
                mock.patch("services.ai_analyzer.time.sleep"):
            result = analyzer._generate_json("prompt", EmailTriage)

        self.assertEqual(result.important_email_ids, ["a"])
        self.assertEqual(calls.count("retired"), 1)
        self.assertEqual(calls[-1], config.GEMINI_MODEL_OPTIONS[2])

    def test_report_escapes_generated_html(self):
        html = render_report_html("<img src=x onerror=alert(1)>", [], [], "19/09/2026")
        self.assertIn("&lt;img", html)


if __name__ == "__main__":
    unittest.main()

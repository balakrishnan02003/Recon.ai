import io
import json
import os
import unittest
from unittest.mock import patch

from gst import facts, llm


@patch.dict(os.environ, {"GROQ_API_KEY": "test-key"})
class Model(unittest.TestCase):
    def test_request_goes_to_groq_with_a_strict_schema(self):
        reply = io.BytesIO(json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode())
        with patch("urllib.request.urlopen", return_value=reply) as urlopen:
            self.assertEqual(llm.ask("hi", schema=facts.SCHEMA), "{}")
        request = urlopen.call_args.args[0]
        self.assertIn("api.groq.com", request.full_url)
        self.assertTrue(json.loads(request.data)["response_format"]["json_schema"]["strict"])

    def test_keywords_take_over_when_the_model_fails(self):
        with patch.object(llm, "ask", side_effect=OSError("429")):
            self.assertEqual(facts.understand("A taxi firm bought an electric car"),
                             {"topic": "car_purchase", "use": "passenger_transport"})
            self.assertEqual(facts.understand("How do I file GSTR-1?"), {"topic": "other", "use": "unknown"})


if __name__ == "__main__":
    unittest.main()

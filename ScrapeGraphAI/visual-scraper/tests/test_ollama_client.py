import unittest
from src.client.ollama_client import OllamaClient

class TestOllamaClient(unittest.TestCase):
    def setUp(self):
        self.client = OllamaClient(model="llama3")

    def test_ask_valid_prompt(self):
        prompt = "What is the capital of France?"
        response = self.client.ask(prompt)
        self.assertIn("Paris", response)

    def test_ask_invalid_prompt(self):
        prompt = ""
        response = self.client.ask(prompt)
        self.assertEqual(response, "")  # Assuming empty response for empty prompt

    def test_ask_error_handling(self):
        # Simulate an error scenario (this will depend on how OllamaClient handles errors)
        prompt = "Trigger an error"
        response = self.client.ask(prompt)
        self.assertNotIn("Error", response)  # Assuming we don't want error messages in response

if __name__ == "__main__":
    unittest.main()
class OllamaClient:
    def __init__(self, model="llama3"):
        self.model = model

    def ask(self, prompt: str) -> str:
        """Send prompt to Ollama and return response"""
        process = subprocess.Popen(
            ["ollama", "run", self.model],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, stderr = process.communicate(input=prompt)
        if stderr:
            print("Ollama Error:", stderr)
        return stdout.strip()
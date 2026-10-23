
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("LLM_MODEL")

client = genai.Client(api_key=api_key)

print("Testing model:", model_name)

response = client.models.generate_content(
    model=model_name,
    contents="Explain what artificial intelligence is in two sentences."
)

print("\n===== GEMINI RESPONSE =====")
print(response.text)

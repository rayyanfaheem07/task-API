"""
AI Service Layer (A6)
Handles AI generation requests using OpenAI API (when OPENAI_API_KEY is configured)
or fallback simulated response generation for local development and testing.
"""

import os
import time
import logging

logger = logging.getLogger("ai_service")

def process_ai_prompt(prompt: str) -> str:
    """
    Executes the AI/OpenAI text generation for a given prompt.
    
    Behavior:
    - If prompt contains 'FAIL_TEST', deliberately raises a ValueError to simulate
      an upstream API failure for testing job retry logic and failure handling.
    - If OPENAI_API_KEY environment variable is configured, sends request to OpenAI API.
    - Otherwise, returns a simulated AI completion response after a short delay.
    
    :param prompt: User input text prompt.
    :return: AI generated text response.
    :raises Exception: On failure or forced test exception.
    """
    # 1. Trigger test failure if requested by test suite
    if "FAIL_TEST" in prompt:
        logger.warning(f"Simulating AI service failure for test prompt: '{prompt}'")
        raise ValueError("Simulated AI completion service failure for testing retries.")

    api_key = os.getenv("OPENAI_API_KEY")
    
    # 2. Call OpenAI API if credentials are provided
    if api_key:
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"),
                messages=[
                    {"role": "system", "content": "You are a helpful AI task assistant."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=300
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI API call failed: {str(e)}")
            raise e

    # 3. Fallback simulated AI completion for local development/testing
    time.sleep(0.5)  # Simulate processing latency
    return f"AI Generated Response for: '{prompt}'. [Completed successfully at {time.strftime('%H:%M:%S')}]"

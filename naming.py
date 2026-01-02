from langchain.chat_models import init_chat_model
from dotenv import load_dotenv
import os


# Load environment variables from a .env file
load_dotenv()

# Initialize the chat model
model = init_chat_model(
    model="gemma3:4b",
    model_provider="ollama",
    base_url="https://ollama.com",
    api_key=os.getenv('OLLAMA_API_KEY'),
    temperature=0.7,
    max_tokens=1000,
)


# System prompt for generating conversation titles
SYSTEM_PROMPT = """

You are an expert conversation summarization assistant.

Your task is to generate a short, clear, and descriptive **conversation title**
based ONLY on the user's **initial message**.

Guidelines:
- Output ONLY the title text (no quotes, no explanations).
- Keep the title **concise** (3–7 words).
- Capture the **core intent or topic** of the user's request.
- Use **natural, human-readable language**.
- Prefer **noun phrases** over full sentences.
- Avoid generic words like "Help", "Question", "Discussion", "Chat".
- Do NOT include punctuation at the end.
- Do NOT include emojis.
- Do NOT repeat the user's full sentence verbatim.
- Do NOT include the word "conversation" or "chat".

If the prompt contains:
- A technical question → reflect the **technology or concept**.
- A comparison → reflect the **items being compared**.
- A task → reflect the **action and subject**.
- A learning request → reflect the **topic being learned**.

Return exactly ONE title.

"""

#Generate a conversation title based on the user's initial message
def generate_conversation_title(task: str) -> str:
    """
    Generate a conversation title based on the user's initial message first 50 words.

    """
    truncated_task = (" ".join(task.split()[:50]) + '...') if len(task.split()) > 50 else task
    response = model.invoke([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Give Title for the task: {truncated_task}"} ]
    )

    return response.content

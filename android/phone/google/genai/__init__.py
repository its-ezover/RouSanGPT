"""A small stand-in for google-genai, for the phone only.

Google's library needs pydantic's Rust core, which nobody offers for Android. This one sends the same requests to Gemini
with httpx: questions, chats with tools, live answers, forms, pictures and sound, and the list of the models. That is all
the app uses. android/tests/test_standins.py compares every request with the ones of the real library.
"""
from . import chats, errors, models, types

__version__ = "phone"
__all__ = ["Client", "chats", "errors", "models", "types"]


class Client:
    def __init__(self, *, api_key=None, http_options=None):
        if not api_key:
            raise ValueError("No API key was given.")
        self.models = models.Models(api_key, http_options)
        self.chats = chats.Chats(self.models)

"""Base class for errors that users can act on."""


class EvalForgeError(Exception):
    """An expected failure whose message is safe and useful to show to the user."""

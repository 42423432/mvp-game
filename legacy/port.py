"""What a view must implement. Both tkinter and terminal views satisfy it."""

from typing import Protocol


class ViewPort(Protocol):
    def render(self, view_model) -> None:
        """Draw the view model."""

    def read_intent(self):
        """Block until one semantic intent is available (or None to stop)."""

    def show_message(self, text: str) -> None:
        """Show a transient message such as a rejected command."""

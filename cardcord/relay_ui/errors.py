# CardCord — Created by Ryuto.
class Problem(Exception):
    """An actionable error that can safely be returned to the client."""
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

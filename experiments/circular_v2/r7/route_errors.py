"""Route replay failure type and label helper."""
def _labels(raw):
    return [c["label"] for c in (raw or ())]


class RouteStepError(RuntimeError):
    def __init__(self, message, category, detail=None):
        super().__init__(message)
        self.category = category
        self.detail = detail or {}

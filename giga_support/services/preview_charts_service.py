class PreviewChart:
    """In-memory stand-in that provides the minimal interface charts_service expects."""

    def __init__(self, **kwargs):
        # Copy all provided kwargs to attributes
        for k, v in kwargs.items():
            setattr(self, k, v)


class PreviewChartFilter:
    def __init__(self, field: str, values: list):
        self.field = field
        self.values = values or []


class InMemoryFilterManager:
    def __init__(self, filters_list):
        self._filters = filters_list

    def all(self):
        return self._filters

    def __iter__(self):
        return iter(self._filters)

    def exists(self):
        return bool(self._filters)

    def order_by(self, *args, **kwargs):
        return self._filters

    def count(self):
        return len(self._filters)

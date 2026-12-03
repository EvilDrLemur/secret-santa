"""Read-only ID fields for otherwise editable roster dataclasses."""


class RosterId:
    def __set_name__(self, owner, name):
        self.storage_name = "_" + name

    def __get__(self, instance, owner=None):
        if instance is None:
            return None  # The dataclass constructor's default for legacy records.
        return getattr(instance, self.storage_name)

    def __set__(self, instance, value):
        if hasattr(instance, self.storage_name):
            raise AttributeError(f"{self.storage_name[1:]} is read-only")
        setattr(instance, self.storage_name, value)

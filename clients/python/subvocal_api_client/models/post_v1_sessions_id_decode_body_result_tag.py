from enum import StrEnum


class PostV1SessionsIdDecodeBodyResultTag(StrEnum):
    LABORATORY = "laboratory"
    PILOT = "pilot"
    PRODUCTION = "production"
    SYNTHETIC = "synthetic"

    def __str__(self) -> str:
        return str(self.value)

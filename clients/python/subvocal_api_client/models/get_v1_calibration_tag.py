from enum import StrEnum


class GetV1CalibrationTag(StrEnum):
    LABORATORY = "laboratory"
    PILOT = "pilot"
    PRODUCTION = "production"
    SYNTHETIC = "synthetic"

    def __str__(self) -> str:
        return str(self.value)

class CareerLibraryError(Exception):
    exit_code = 2

    def __init__(self, message: str, *, details=None):
        super().__init__(message)
        self.details = details


class ValidationFailure(CareerLibraryError):
    exit_code = 1


class VersionConflict(CareerLibraryError):
    exit_code = 3


class RecoveryRequired(CareerLibraryError):
    exit_code = 4

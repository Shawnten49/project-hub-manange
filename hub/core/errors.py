class HubError(Exception):
    status_code = 400


class HubValidationError(HubError):
    status_code = 422


class HubNotFoundError(HubError):
    status_code = 404


class HubConflictError(HubError):
    status_code = 409


class HubOperationError(HubError):
    status_code = 500

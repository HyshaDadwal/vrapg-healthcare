import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class BlockchainGatewayError(Exception):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


def _gateway_request(method, endpoint, payload=None):
    base_url = os.getenv("FABRIC_GATEWAY_URL", "").rstrip("/")
    token = os.getenv("FABRIC_GATEWAY_TOKEN", "")

    if not base_url or not token:
        raise BlockchainGatewayError(
            "Fabric Gateway configuration is missing"
        )

    body = None

    if payload is not None:
        body = json.dumps(payload).encode("utf-8")

    request = Request(
        f"{base_url}{endpoint}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
    )

    try:
        with urlopen(request, timeout=15) as response:
            result = response.read().decode("utf-8")
            return json.loads(result) if result else {}

    except HTTPError as error:
        try:
            response_data = json.loads(
                error.read().decode("utf-8")
            )
            message = response_data.get(
                "error", "Fabric Gateway request failed"
            )
        except (ValueError, UnicodeDecodeError):
            message = "Fabric Gateway request failed"

        raise BlockchainGatewayError(
            message,
            status_code=error.code
        ) from None

    except (URLError, TimeoutError, OSError):
        raise BlockchainGatewayError(
            "Unable to connect to Fabric Gateway"
        ) from None

    except (ValueError, UnicodeDecodeError):
        raise BlockchainGatewayError(
            "Fabric Gateway returned an invalid response"
        ) from None


def check_gateway_health():
    return _gateway_request("GET", "/health")


def register_patient(patient_id):
    return _gateway_request(
        "POST",
        "/patients/register",
        {"patientId": patient_id}
    )


def anchor_record(record_id, patient_id, record_hash, record_type):
    return _gateway_request(
        "POST",
        "/records/anchor",
        {
            "recordId": record_id,
            "patientId": patient_id,
            "recordHash": record_hash,
            "recordType": record_type
        }
    )


def get_blockchain_record(record_id):
    return _gateway_request(
        "GET",
        f"/records/{record_id}"
    )


def verify_blockchain_record(record_id, record_hash):
    return _gateway_request(
        "POST",
        "/records/verify",
        {
            "recordId": record_id,
            "recordHash": record_hash
        }
    )

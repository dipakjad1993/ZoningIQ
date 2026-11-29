from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Parcel
from app.providers.base import citation
from app.schemas import AnalysisRequest, PermitResult

CLOSED = {"closed", "finaled", "final", "completed", "complete", "approved-final"}


def build(db: Session, parcel: Parcel | None, request: AnalysisRequest) -> PermitResult:
    result = PermitResult()
    if not parcel:
        result.note = (
            "No parcel record matched; permit history cannot be retrieved without a "
            "parcel identifier. An address alone is not a parcel."
        )
        return result

    records = [p for p in parcel.permits]
    for permit in records:
        result.permits.append(
            {
                "permit_number": permit.permit_number,
                "type": permit.permit_type,
                "description": permit.description,
                "status": permit.status,
                "issued_date": permit.issued_date,
                "closed_date": permit.closed_date,
                "valuation": permit.valuation,
                "source_url": permit.source_url,
                "verification": permit.verification,
            }
        )
        result.citations.append(
            citation(
                label=f"Permit {permit.permit_number}",
                source_url=permit.source_url,
                effective_date=permit.closed_date or permit.issued_date,
                verification=permit.verification,
                quote=permit.description,
            )
        )
    result.total = len(records)
    result.closed_out = sum(
        1 for p in records if (p.status or "").lower() in CLOSED
    )
    result.open_or_unknown = result.total - result.closed_out
    result.note = (
        f"{result.closed_out} of {result.total} permit record(s) reached a closed/final "
        "status. A closed permit means the work passed inspection and was signed off; "
        "an open or unknown record is not proof of illegal work, but it must be "
        "confirmed with the building department before underwriting."
    )
    return result

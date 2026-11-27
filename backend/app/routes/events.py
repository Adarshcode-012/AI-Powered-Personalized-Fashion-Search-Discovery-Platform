from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.schemas.event import EventCreate, EventOut, WishlistResponse, UserProfileResponse
from app.services import event_service

router = APIRouter(tags=["events"])


@router.post("/events", response_model=EventOut, status_code=201)
def create_event(payload: EventCreate, session: Session = Depends(get_session)):
    try:
        event = event_service.record_event(
            session, event_type=payload.event_type, session_id=payload.session_id,
            user_id=payload.user_id, product_id=payload.product_id,
            query=payload.query, metadata=payload.metadata,
        )
    except event_service.EventValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return EventOut(
        event_id=event.event_id, event_type=event.event_type, session_id=event.session_id,
        user_id=event.user_id, product_id=event.product_id, query=event.query,
    )


@router.get("/users/{user_id}/wishlist", response_model=WishlistResponse)
def get_wishlist(user_id: str, session: Session = Depends(get_session)):
    items = event_service.get_wishlist(session, user_id)
    return WishlistResponse(user_id=user_id, items=items)


@router.get("/users/{user_id}/profile", response_model=UserProfileResponse)
def get_user_profile(user_id: str, session: Session = Depends(get_session)):
    return event_service.get_profile(session, user_id)
